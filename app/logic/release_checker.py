"""Release Checker Logic."""

import asyncio
import base64
import datetime
import time
import traceback
import uuid
from dataclasses import asdict, dataclass
from typing import Any
from urllib.parse import urljoin

from jira import JIRAError
from ldap3.core.exceptions import LDAPException
from lucca import LuccaCalendar

from app.logic.config import config
from app.logic.enums.jira_custom_field import JiraCustomField
from app.logic.models.teams_card import TableCell, TableRow, TextBlock
from app.logic.services.history import HistoryService
from app.logic.services.java import JavaService
from app.logic.services.jira import get_jira_service
from app.logic.services.ldap import LdapService
from app.logic.services.mock_services import (
    MockJiraService,
    MockLdapService,
    MockLuccaCalendar,
    MockPsrvService,
)
from app.logic.services.psrv import PsrvService
from app.logic.services.release_report import ReleaseReportGenerator, ReportContext
from app.logic.services.teams import TeamsMessageContext, TeamsService
from app.logic.utils.logger import ConsoleLogger, ProgressLogger


@dataclass
class ReleaseCheckerConfig:
    """Configuration for ReleaseChecker."""

    project_key: str
    release_prefix: str
    release: str | None
    stop_psrv: bool
    start_psrv: bool
    hard_reset_repo: bool
    update_tools: bool
    resync_tickets: bool
    push_commit: bool
    reply_to_message_id: str
    logger: ProgressLogger | None = None


class ReleaseChecker:
    """Core logic for checking the release status."""

    def __init__(self, checker_config: ReleaseCheckerConfig) -> None:
        """Initialize the release checker."""
        self.project_key = checker_config.project_key
        self.release_prefix = checker_config.release_prefix
        self.release = checker_config.release
        self.stop_psrv = checker_config.stop_psrv
        self.start_psrv = checker_config.start_psrv
        self.hard_reset_repo = checker_config.hard_reset_repo
        self.update_tools = checker_config.update_tools
        self.resync_tickets = checker_config.resync_tickets
        self.push_commit = checker_config.push_commit
        self.reply_to_message_id = checker_config.reply_to_message_id
        self.logger = checker_config.logger

        if self.logger is None:
            self.logger = ConsoleLogger()

        self.report_generator = ReleaseReportGenerator(self.release_prefix)

        # Initialize LDAP service for TeamsService
        if config.services.demo_mode:
            self.ldap_service = MockLdapService()
        else:
            self.ldap_service = LdapService(
                server_url=config.services.ldap.host,
                username=config.services.ldap.username,
                password=config.services.ldap.password,
                base_dn=config.services.ldap.base_dn,
                use_ssl=config.services.ldap.use_ssl,
            )
        self.teams_service = TeamsService(self.ldap_service, self.logger)
        self.history_service = HistoryService()
        self.execution_logs = []

        # Monkey patch logger to capture logs
        original_log = self.logger.log

        def log_wrapper(message: str, *, nl: bool = True) -> None:
            original_log(message, nl=nl)
            self.execution_logs.append(message)

        self.logger.log = log_wrapper

    async def check_async(self) -> Any:
        """Check release asynchronously with concurrent Jira/PSRV initialization.

        Returns:
            The generated pretty table.
        """
        start_time = time.monotonic()

        # Tools update happens sequentially before network bounds
        await asyncio.to_thread(self._update_tools)

        jira = self._get_jira_client()

        # Generate Execution ID early
        execution_id = str(uuid.uuid4())

        try:
            table = await self._run_check(jira, execution_id, start_time)
        except Exception:
            # Persist the failure so it appears in history
            tb_str = traceback.format_exc()
            self.logger.log(f"[ERROR] {tb_str}")
            elapsed = time.monotonic() - start_time
            await self._save_failure_record(execution_id, error_traceback=tb_str, duration_seconds=elapsed)
            raise

        return table

    async def _run_check(  # noqa: PLR0914, PLR0915
        self,
        jira: Any,
        execution_id: str,
        start_time: float,
    ) -> Any:
        """Execute the core release check workflow.

        Args:
            jira: The Jira client instance.
            execution_id: Unique identifier for this execution.
            start_time: Monotonic start time for duration tracking.

        Returns:
            The generated pretty table.
        """
        # Concurrently fetch Jira context and start the PSRV process
        tasks = await asyncio.gather(
            asyncio.to_thread(self._get_jira_context, jira),
            self._start_psrv_service(),
        )

        jira_context, psrv_service = tasks
        next_release, jira_release_tickets, jira_release_tickets_ids = jira_context

        try:
            # Await _interact_with_psrv so that it executes properly
            self.logger.log("Starting interactions with PSRV...")
            psrv_release_info, outdated_packages = await self._interact_with_psrv(next_release)
        finally:
            if self.stop_psrv:
                self.logger.log("Stopping the PSRV... ", nl=False)
                PsrvService.stop(instance=psrv_service)
                self.logger.log("Done!")

        # Process Data
        self.logger.log("Extracting known packages and tickets from PSRV release... ", nl=False)
        known_packages = [pkg["packageId"] for pkg in psrv_release_info["packageRules"]] + ["ALL"]
        tickets_from_psrv = psrv_release_info["ticketIds"]
        self.logger.log("Done!")
        self.logger.log(f"Found {len(tickets_from_psrv)} tickets in PSRV release.")

        # Extract CRs
        psrv_disabled_crs = [cr for cr in psrv_release_info["changeRequests"] if cr["disabled"]]

        # Determine differences
        self.logger.log("Determining ticket discrepancies... ", nl=False)
        tickets_only_in_psrv = list(set(tickets_from_psrv) - set(jira_release_tickets_ids))
        tickets_only_in_jira = list(set(jira_release_tickets_ids) - set(tickets_from_psrv))
        self.logger.log("Done!")

        # Fetch extra tickets from Jira
        self.logger.log("Fetching additional tickets from Jira... ", nl=False)
        for tid in tickets_only_in_psrv:
            jira_release_tickets.append(jira.get_issue(tid))
        self.logger.log("Done!")

        # Generate Table
        self.logger.log("Preparing ticket information table... ", nl=False)
        table, tickets_summary = self.report_generator.generate_tickets_summary(
            ReportContext(
                jira_release_tickets=jira_release_tickets,
                tickets_from_psrv_release=tickets_from_psrv,
                jira_release_tickets_ids=jira_release_tickets_ids,
                psrv_release_info=psrv_release_info,
                psrv_disabled_crs=psrv_disabled_crs,
                known_packages=known_packages,
                next_release_name=next_release.name,
            )
        )
        self.logger.log("Done!")

        # Extract Unready & Invalid
        unready_tickets = [t.key for t in jira_release_tickets if t.fields.status.statusCategory.key != "done"]
        tickets_with_invalid_pkgs = [
            t.ticket_id for t in tickets_summary if t.is_on_psrv is True and t.h3_invalid_packages_psrv
        ]

        # Save History BEFORE attempting Teams notification to preserve report data
        self.logger.log("Saving history... ", nl=False)

        # Re-calculate tickets_by_assignee to persist it
        # (it's calculated inside _send_teams_notification but not returned)
        # We need to call it here to get the data structure for history
        # TODO(<wblondel>): Refactor this to avoid recalculating  # noqa: FIX002, TD003
        tickets_by_assignee = self.report_generator.analyze_tickets_by_assignee(
            tickets_summary,
            tickets_only_in_jira,
            tickets_only_in_psrv,
            unready_tickets,
        )

        # Serialize tickets_by_assignee keys (Jira Users) for JSON
        serialized_tickets_by_assignee = {}
        for assignee, data in tickets_by_assignee.items():
            key = assignee.displayName if assignee else "Unassigned"
            serialized_tickets_by_assignee[key] = data

        report_summary = {
            "tickets_count": len(tickets_summary),
            "unready_tickets_count": len(unready_tickets),
            "invalid_h3_pkgs_count": len(tickets_with_invalid_pkgs),
            "missing_psrv_count": len(tickets_only_in_jira),
            "missing_jira_count": len(tickets_only_in_psrv),
            "tickets_summary": [
                {
                    **asdict(t),
                    "assignee": {
                        "displayName": t.assignee.displayName,
                        "emailAddress": getattr(t.assignee, "emailAddress", ""),
                        "key": getattr(t.assignee, "key", ""),
                    }
                    if t.assignee
                    else None,
                    "status": {
                        "name": t.status.name,
                        "statusCategory": {"key": t.status.statusCategory.key},
                    }
                    if t.status
                    else None,
                }
                for t in tickets_summary
            ],
            "tickets_by_assignee": serialized_tickets_by_assignee,
        }

        elapsed = time.monotonic() - start_time

        await asyncio.to_thread(
            self.history_service.save_execution,
            project_key=self.project_key,
            release_name=next_release.name,
            status="success",
            report_summary=report_summary,
            logs=self.execution_logs,
            execution_id=execution_id,
            duration_seconds=round(elapsed, 1),
        )
        self.logger.log("Done!")

        # Send Teams Notification (after history is safely persisted)
        if getattr(config.services, "teams", None) and config.services.teams.send_notifications:
            try:
                await self._send_teams_notification(
                    jira,
                    next_release,
                    tickets_only_in_jira,
                    psrv_disabled_crs,
                    outdated_packages,
                    tickets_with_invalid_pkgs,
                    unready_tickets,
                    tickets_summary,
                    tickets_only_in_psrv,
                    jira_release_tickets,
                    execution_id,
                )
            except Exception:  # noqa: BLE001
                tb_str = traceback.format_exc()
                self.logger.log(f"[WARNING] Teams notification failed:\n{tb_str}")
                self.logger.log("Report was saved successfully. Updating status to 'partial'...")
                try:
                    await asyncio.to_thread(
                        self.history_service.save_execution,
                        project_key=self.project_key,
                        release_name=next_release.name,
                        status="partial",
                        report_summary={
                            **report_summary,
                            "teams_error": tb_str,
                        },
                        logs=self.execution_logs,
                        execution_id=execution_id,
                    )
                except Exception:  # noqa: BLE001
                    self.logger.log("[WARNING] Failed to update history record with partial status.")

        return table

    async def _save_failure_record(
        self, execution_id: str, *, error_traceback: str, duration_seconds: float | None = None
    ) -> None:
        """Persist a failed execution record to history.

        Args:
            execution_id: The execution identifier.
            error_traceback: The formatted traceback string.
            duration_seconds: Optional execution duration in seconds.
        """
        try:
            await asyncio.to_thread(
                self.history_service.save_execution,
                project_key=self.project_key,
                release_name=self.release or "unknown",
                status="error",
                report_summary={"error": error_traceback},
                logs=self.execution_logs,
                execution_id=execution_id,
                duration_seconds=round(duration_seconds, 1) if duration_seconds else None,
            )
        except Exception:  # noqa: BLE001
            # If saving itself fails, log it but don't mask the original error
            self.logger.log("[WARNING] Failed to save error record to history.")

    def _update_tools(self) -> None:
        """Update the tools."""
        if config.services.demo_mode:
            self.logger.log("Demo mode enabled: skipping internal tools downloads.")
            return

        if self.update_tools:
            if self.start_psrv:
                PsrvService.update_psrv()
            JavaService.update_java()

    def _get_jira_client(self) -> Any:  # noqa: PLR6301
        """Initialize the Jira service.

        Returns:
            The Jira client instance.
        """
        if config.services.demo_mode:
            return MockJiraService()

        return get_jira_service(
            server_url=config.services.jira.base_url,
            username=config.services.jira.email,
            password=config.services.jira.api_key,
        )

    def _get_jira_context(self, jira: Any) -> tuple[Any, list[Any], list[str]]:
        """Get release information and tickets from Jira.

        Returns:
            Tuple containing the next release object, list of issues, and list of issue IDs.

        Raises:
            RuntimeError: If release is not found.
        """
        self.logger.log(f"Jira project: {self.project_key}")
        self.logger.log("Getting release info from Jira... ", nl=False)

        if not self.release:
            try:
                next_release = jira.get_next_release(
                    project_key=self.project_key,
                    starts_with=self.release_prefix,
                )
            except JIRAError as e:
                msg = f"Jira Error: {e.text}"
                raise RuntimeError(msg) from e
        else:
            next_release = jira.client.get_project_version_by_name(
                project=self.project_key,
                version_name=f"{self.release_prefix}-{self.release}",
            )

            if next_release is None:
                msg = f"Release {self.release} not found."
                raise RuntimeError(msg)

        t_red = "\033[0;31;40m"
        t_green = "\033[0;32;40m"
        t_reset = "\033[0m"
        next_release_date = getattr(next_release, "releaseDate", "No release date")
        status = t_green + "Released" + t_reset if next_release.released else t_red + "Unreleased" + t_reset

        self.logger.log("Done!")
        self.logger.log(f"Name: {next_release.name} | {status} | Release Date: {next_release_date}")

        self.logger.log("Getting tickets from Jira... ", nl=False)
        tickets = jira.get_issues_in_release(
            project_key=self.project_key,
            release=next_release,
            exclude_internal=False,
        )
        self.logger.log("Done!")
        self.logger.log(f"Found {len(tickets)} tickets on Jira.")

        return next_release, tickets, [t.key for t in tickets]

    async def _start_psrv_service(self) -> Any:
        """Start the PSRV service if requested.

        Returns:
            The PSRV service instance if started, None otherwise.

        Raises:
            RuntimeError: If PSRV service fails to start.
        """
        if not self.start_psrv:
            return None

        self.logger.log("Starting the PSRV... ", nl=False)
        psrv = MockPsrvService.from_config() if config.services.demo_mode else PsrvService.from_config()
        psrv.start()
        self.logger.log("Done!")
        self.logger.log(f"PSRV started with PID {psrv.pid}.")

        self.logger.log("Waiting for PSRV good health status... ", nl=False)
        if await psrv.wait_for_health(logger=lambda msg: self.logger.log(msg, nl=False)):
            self.logger.log(" Done!")
        else:
            self.logger.log(" Failed!")
            msg = "PSRV failed to start."
            raise RuntimeError(msg)

        return psrv

    async def _interact_with_psrv(self, next_release: Any) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        """Perform all interactions with the PSRV API asynchronously.

        Returns:
            Tuple of PSRV release info and list of outdated packages.

        Raises:
            RuntimeError: If the release prefix is unsupported.
        """
        next_release_name_no_prefix = next_release.name[len(self.release_prefix) + 1 :]

        # Try to use mock if demo mode
        psrv = MockPsrvService.from_config() if config.services.demo_mode else PsrvService.from_config()

        async with await psrv.login() as session:
            self.logger.log("Logging into PSRV web interface... Done!")

            if self.hard_reset_repo:
                self.logger.log("Hard resetting local repo... ", nl=False)
                await psrv.reset_repo(session)
                self.logger.log("Done!")

                self.logger.log("Pulling changes from origin... ", nl=False)
                await psrv.pull_repo(session)
                self.logger.log("Done!")

            if self.release_prefix == "H3":
                distribution = "HMM"
            else:
                msg = f"Unsupported release prefix: '{self.release_prefix}'. Only 'H3' is supported."
                raise RuntimeError(msg)

            if self.resync_tickets:
                self.logger.log("Syncing all tickets, this may take a few minutes... ", nl=False)
                await psrv.sync_tickets(session, distribution, next_release_name_no_prefix)
                self.logger.log("Done!")

            if self.push_commit:
                self.logger.log("Pushing commit... ", nl=False)
                await psrv.push_repo(session)
                self.logger.log("Done!")

            self.logger.log("Getting release info from PSRV... ", nl=False)
            psrv_release_info = await psrv.get_release_info(session, distribution, next_release_name_no_prefix)
            self.logger.log("Done!")

            self.logger.log("Creating dummy CR... ", nl=False)
            dummy_cr = await psrv.create_dummy_cr(session, distribution, next_release_name_no_prefix)
            self.logger.log("Done!")

            self.logger.log("Getting repo information... ", nl=False)
            psrv_repo = await psrv.get_repo_info(session)
            self.logger.log("Done!")

            self.logger.log("Finding outdated packages in dummy CR... ", nl=False)
            outdated_packages = psrv.find_outdated_packages(dummy_cr, psrv_repo)
            self.logger.log("Done!")

            if dummy_cr:
                self.logger.log("Deleting dummy CR... ", nl=False)
                await psrv.delete_cr(session, dummy_cr["url"])
                self.logger.log("Done!")

            return psrv_release_info, outdated_packages

    async def _send_teams_notification(  # noqa: PLR0913, PLR0914, PLR0915, PLR0917
        self,
        jira: Any,
        next_release: Any,
        tickets_only_in_jira: list[str],
        psrv_disabled_crs: list[dict[str, Any]],
        outdated_packages: list[dict[str, Any]],
        tickets_with_invalid_pkgs: list[str],
        unready_tickets: list[str],
        tickets_summary: list[Any],
        tickets_only_in_psrv: list[str],
        jira_release_tickets: list[Any],
        execution_id: str,
    ) -> None:
        """Prepare and send the Teams notification asynchronously."""
        self.logger.log("Preparing the message to send on the Teams channel... ", nl=False)

        project_image = jira.get_image_data_for_project(self.project_key)
        base64_data = base64.b64encode(project_image).decode("utf-8")
        data_uri = f"data:image/png;base64,{base64_data}"

        outdated_packages_f = [
            f"{p['packageId']} {p['version']} (latest: {p['latestVersion']})" for p in outdated_packages
        ]

        # Determine invalid fix versions for stats
        invalid_fix_versions_jira = [t.ticket_id for t in tickets_summary if t.fix_version_status_jira is False]

        invalid_fix_versions_psrv = [
            t.ticket_id for t in tickets_summary if t.fix_version_status_psrv is False and t.is_on_psrv is True
        ]

        # @see https://hsoftware.atlassian.net/browse/ET-39439
        unique_invalid_fv = list(set(invalid_fix_versions_psrv + invalid_fix_versions_jira))

        dt_now_formated = datetime.datetime.now(datetime.UTC).strftime("%Y/%m/%d %H:%M:%S")
        start_date_formated = datetime.datetime.strptime(next_release.startDate, "%Y-%m-%d")
        release_url = urljoin(
            config.services.jira.base_url,
            f"/projects/{self.project_key}/versions/{next_release.id}/tab/release-report-all-issues",
        )

        card_data = {
            "title": f"Release Report {next_release.name}",
            "description": f"Release report generated at {dt_now_formated} UTC.",
            "project": {"name": "ET", "avatar": data_uri},
            "release": {
                "name": next_release.name,
                "startDateUtc": start_date_formated if hasattr(next_release, "startDate") else None,
                "url": release_url,
            },
            "viewUrl": "https://adaptivecards.io",
            "properties": [
                {
                    "title": "Tickets missing in PSRV",
                    "value": f"{len(tickets_only_in_jira)}",
                },
                {
                    "title": "Invalid FV",
                    "value": f"{len(unique_invalid_fv)}",
                },
                {
                    "title": "Disabled CRs",
                    "value": f"{len(psrv_disabled_crs)}",
                },
                {
                    "title": "Outdated pkgs",
                    "value": f"{', '.join(outdated_packages_f) if outdated_packages_f else 'None'}",
                },
                {
                    "title": "Invalid H3 pkgs",
                    "value": f"{len(tickets_with_invalid_pkgs)}",
                },
                {
                    "title": "Unready tickets",
                    "value": f"{len(unready_tickets)}",
                },
            ],
        }

        tickets_by_assignee = self.report_generator.analyze_tickets_by_assignee(
            tickets_summary,
            tickets_only_in_jira,
            tickets_only_in_psrv,
            unready_tickets,
        )

        tickets_by_assignee_headers = [
            "Assignee",
            "Missing PSRV",
            "Invalid FV",
            "Disabled CRs",
            "Invalid H3 Pkgs",
            "Unready",
        ]

        tickets_by_assignee_rows = [
            TableRow(
                cells=[
                    TableCell(
                        items=[TextBlock(text=str(t), wrap="true")],
                        style="accent",
                    )
                    for t in tickets_by_assignee_headers
                ],
            )
        ]
        entities = []
        tagged_people_text_block = ""

        # Get Lucca users
        lucca_class = MockLuccaCalendar if config.services.demo_mode else LuccaCalendar

        with lucca_class(host=config.services.lucca.host, token=config.services.lucca.api_key) as calendar:
            today_date = datetime.datetime.now(tz=datetime.UTC).date()
            absences = calendar.retrieve_between(today_date, today_date)

        # Iterate over assignees (this logic is moved from check(), but could be further extracted)
        for assignee, assignee_data in tickets_by_assignee.items():  # noqa: PLR1702
            if assignee is None or all(not assignee_data[key] for key in assignee_data):
                continue

            try:
                assignee_upn = self.teams_service.get_upn_from_email(assignee.emailAddress)
            except LDAPException:
                assignee_upn = None
                self.logger.log("Unable to get Assignee UPN from AD.")

            if assignee_upn:
                username = assignee_upn.split("@")[0]
                if username in absences:
                    self.logger.log(f"User {username} is absent today.")

                    # Find substitute reviewers from the tickets assigned to this absent user
                    # We rely on ticket IDs in assignee_data to find the corresponding TicketSummary objects
                    user_ticket_ids = set()
                    for category_tickets in assignee_data.values():
                        user_ticket_ids.update(category_tickets)

                    for ticket_summary in tickets_summary:
                        if ticket_summary.ticket_id in user_ticket_ids:
                            self.logger.log(f"Ticket {ticket_summary.ticket_id}:")

                            # We need to access the original Jira ticket object to get the email address
                            # for looking up the UPN of the substitute.
                            t = next((t for t in jira_release_tickets if t.key == ticket_summary.ticket_id), None)
                            if t:
                                qc_assignee_user = getattr(t.fields, JiraCustomField.QC_ASSIGNEE, None)
                                code_reviewer_user = getattr(t.fields, JiraCustomField.CODE_REVIEWER, None)

                                tagged_people_text_block = await self.teams_service.process_ticket_reviewer(
                                    qc_assignee_user,
                                    entities,
                                    tagged_people_text_block,
                                )
                                tagged_people_text_block = await self.teams_service.process_ticket_reviewer(
                                    code_reviewer_user,
                                    entities,
                                    tagged_people_text_block,
                                )
                else:
                    entity = self.teams_service.create_mention_entity(assignee.displayName, assignee_upn)
                    tagged_people_text_block = self.teams_service.add_entity_to_tagged_people(
                        entity,
                        entities,
                        tagged_people_text_block,
                    )
            else:
                tagged_people_text_block = self.teams_service.add_display_name_to_tagged_people(
                    assignee.displayName,
                    tagged_people_text_block,
                )

            row = self.teams_service.create_table_row(assignee, assignee_data)
            tickets_by_assignee_rows.append(row)

        teams_message = self.teams_service.create_message(
            TeamsMessageContext(
                card_data=card_data,
                tickets_by_assignee_rows=tickets_by_assignee_rows,
                entities=entities,
                tagged_people_text_block=tagged_people_text_block,
                reply_to_message_id=self.reply_to_message_id,
                execution_id=execution_id,
            )
        )
        self.logger.log("Done!")

        await self.teams_service.send_message(teams_message)
