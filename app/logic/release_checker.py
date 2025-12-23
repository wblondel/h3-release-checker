"""Release Checker Logic."""
import base64
import datetime
import sys
from typing import Protocol, Any
from time import sleep
from urllib.parse import urljoin
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter, Retry
from jira import JIRAError
from ldap3.core.exceptions import LDAPException
from lucca import LuccaCalendar
from prettytable import PrettyTable

from app.logic.config import config
from app.logic.enums.jira_custom_field import JiraCustomField
from app.logic.services.jira import get_jira_service
from app.logic.services.ldap import LdapService
from app.logic.services.psrv import PsrvService
from app.logic.services.tools import ToolsService
from app.logic.utils.path_helper import get_java_exec_path, get_psrv_jar_path


class ProgressLogger(Protocol):
    def log(self, message: str, nl: bool = True) -> None:
        ...

class ConsoleLogger:
    def log(self, message: str, nl: bool = True) -> None:
        print(message, end="\n" if nl else "", flush=True)

class ReleaseChecker:
    def __init__(
        self,
        project_key: str,
        release_prefix: str,
        release: str | None,
        stop_psrv: bool,
        start_psrv: bool,
        hard_reset_repo: bool,
        update_tools: bool,
        resync_tickets: bool,
        push_commit: bool,
        reply_to_message_id: str,
        logger: ProgressLogger | None = None,
    ):
        self.project_key = project_key
        self.release_prefix = release_prefix
        self.release = release
        self.stop_psrv = stop_psrv
        self.start_psrv = start_psrv
        self.hard_reset_repo = hard_reset_repo
        self.update_tools = update_tools
        self.resync_tickets = resync_tickets
        self.push_commit = push_commit
        self.reply_to_message_id = reply_to_message_id
        self.logger = logger or ConsoleLogger()

    def check(self):
        """Check release."""
        
        # <editor-fold desc="Update the tools">
        if self.update_tools:
            if self.start_psrv:
                # If start_psrv is false, then the PSRV is very likely already running.
                # Updating the PSRV jar while the PSRV is running will cause issues.
                ToolsService.update_psrv()
            ToolsService.update_java()
        # </editor-fold>

        # <editor-fold desc="Initialize the Jira service">
        jira = get_jira_service(
            server_url=config.services.jira.base_url,
            username=config.services.jira.email,
            password=config.services.jira.api_key,
        )
        # </editor-fold>

        # <editor-fold desc="Get PSRV config">
        psrv_config = config.services.psrv
        # </editor-fold>

        # <editor-fold desc="Get release information from Jira">
        self.logger.log(f"Jira project: {self.project_key}")
        self.logger.log("Getting release info from Jira... ", nl=False)

        if not self.release:
            try:
                next_release = jira.get_next_release(
                    project_key=self.project_key,
                    starts_with=self.release_prefix,
                )
            except JIRAError as e:
                raise Exception(f"Jira Error: {e.text}") from e
        else:
            next_release = jira.client.get_project_version_by_name(
                project=self.project_key,
                version_name=f"{self.release_prefix}-{self.release}",
            )

            if next_release is None:
                msg = f"Release {self.release} not found."
                raise Exception(msg)

        t_red = "\033[0;31;40m"  # RED
        t_green = "\033[0;32;40m"  # GREEN
        t_reset = "\033[0m"  # Reset

        next_release_date = getattr(next_release, "releaseDate", "No release date")
        next_release_status = t_green + "Released" + t_reset if next_release.released else t_red + "Unreleased" + t_reset
        next_release_name_no_prefix = next_release.name[len(self.release_prefix) + 1:]

        self.logger.log("Done!")
        self.logger.log(f"Name: {next_release.name} | {next_release_status} | Release Date: {next_release_date}")
        # </editor-fold>

        # <editor-fold desc="Get tickets from Jira">
        self.logger.log("Getting tickets from Jira... ", nl=False)

        jira_release_tickets = jira.get_issues_in_release(
            project_key=self.project_key,
            release=next_release,
            exclude_internal=False,
        )

        self.logger.log("Done!")
        self.logger.log(f"Found {len(jira_release_tickets)} tickets on Jira.")
        jira_release_tickets_ids = [issue.key for issue in jira_release_tickets]
        # </editor-fold>

        # <editor-fold desc="Start PSRV">
        psrv = None

        if self.start_psrv:
            self.logger.log("Starting the PSRV... ", nl=False)

            psrv = PsrvService(
                java_path=get_java_exec_path(),
                psrv_path=get_psrv_jar_path(),
                horizon_home_path=config.filesystem.path / "data" / "psrv",
                server_url=psrv_config.server_url,
                http_port=psrv_config.http_port,
                agent_port=psrv_config.agent_port,
                websocket_port=psrv_config.websocket_port,
                env=psrv_config.env,
                ssh_private_key=psrv_config.ssh_private_key,
                setup=psrv_config.setup,
                artifactory_host=psrv_config.artifactory_host,
                remote_repository=psrv_config.packaging_repository,
                open_browser=psrv_config.open_browser,
            )

            psrv.start()

            self.logger.log("Done!")
            self.logger.log(f"PSRV started with PID {psrv.pid}.")

            self.logger.log("Waiting for PSRV good health status... ", nl=False)
            while True:
                if psrv.is_healthy():
                    self.logger.log("PSRV is up! Waiting for another 5 seconds...", nl=False) # Wait, original logic was conditional on show_done_each_step. I'll just log.
                    sleep(5)
                    self.logger.log(" Done!")
                    break

                self.logger.log(".", nl=False)
                sleep(5)
            
        # </editor-fold>

        # <editor-fold desc="Requests to PSRV">
        with requests.Session() as psrv_session:
            # <editor-fold desc="Log into PSRV web interface">
            self.logger.log("Logging into PSRV web interface... ", nl=False)

            r_login_psrv = psrv_session.post(
                url=f"{psrv_config.server_url}/api/login",
                data={
                    "login": psrv_config.user,
                    "password": psrv_config.password,
                },
            )
            r_login_psrv.raise_for_status()

            self.logger.log("Done!")
            # </editor-fold>

            # <editor-fold desc="Hard reset local repo">
            if self.hard_reset_repo:
                self.logger.log("Hard resetting local repo... ", nl=False)

                r_reset_report_psrv = psrv_session.post(f"{psrv_config.server_url}/api/repo/reset/repo")
                r_reset_report_psrv.raise_for_status()

                self.logger.log("Done!")
            # </editor-fold>

            # <editor-fold desc="Pull changes from origin">
            if self.hard_reset_repo:
                self.logger.log("Pulling changes from origin... ", nl=False)

                r_pull_changes_psrv = psrv_session.post(f"{psrv_config.server_url}/api/repo/pull/repo")
                r_pull_changes_psrv.raise_for_status()

                self.logger.log("Done!")
            # </editor-fold>

            # <editor-fold desc="Deduct distribution name">
            match self.release_prefix:
                case "H3":
                    distribution = "HMM"
                case _:
                    self.logger.log("Distribution not found.")
                    sys.exit(1)
            # </editor-fold>

            # <editor-fold desc="Sync all tickets">
            if self.resync_tickets:
                self.logger.log("Syncing all tickets, this may take a few minutes... ", nl=False)

                r_resync_tickets_psrv = psrv_session.post(
                    url=f"{psrv_config.server_url}/api/distribution/release/{distribution}/"
                        f"{next_release_name_no_prefix}/tickets",
                    json=[],
                )
                r_resync_tickets_psrv.raise_for_status()

                self.logger.log("Done!")
            # </editor-fold>

            # <editor-fold desc="Push commit">
            if self.push_commit:
                self.logger.log("Pushing commit... ", nl=False)

                r_push_commit_psrv = psrv_session.post(
                    url=f"{psrv_config.server_url}/"
                        f"api/repo/push/repo",
                )
                r_push_commit_psrv.raise_for_status()

                self.logger.log("Done!")
            # </editor-fold>

            # <editor-fold desc="Get release info from PSRV">
            self.logger.log("Getting release info from PSRV... ", nl=False)

            r_get_release_psrv = psrv_session.get(
                url=f"{psrv_config.server_url}/"
                    f"api/distribution/release/"
                    f"{distribution}/{next_release_name_no_prefix}",
            )
            r_get_release_psrv.raise_for_status()
            psrv_release_info = r_get_release_psrv.json()

            self.logger.log("Done!")
            # </editor-fold>

            # <editor-fold desc="Create dummy CR">
            self.logger.log("Creating dummy CR... ", nl=False)

            r_create_dummy_cr_psrv = psrv_session.post(
                url=f"{psrv_config.server_url}/"
                    f"api/distribution/changeRequest/"
                    f"{distribution}/{next_release_name_no_prefix}",
                json={
                    "ticketIds": [],
                    "note": "dummy-cr",
                },
            )
            r_create_dummy_cr_psrv.raise_for_status()
            dummy_cr = r_create_dummy_cr_psrv.json()

            self.logger.log("Done!")
            # </editor-fold>

            # <editor-fold desc="Get repo information">
            self.logger.log("Getting repo information... ", nl=False)

            r_get_repo_psrv = psrv_session.get(f"{psrv_config.server_url}/api/repository")
            r_get_repo_psrv.raise_for_status()
            psrv_repo = r_get_repo_psrv.json()

            self.logger.log("Done!")
            # </editor-fold>

            # <editor-fold desc="Find outdated packages in dummy CR">
            self.logger.log("Finding outdated packages in dummy CR... ", nl=False)
            dummy_cr_package_rules: list = dummy_cr["packageRules"]
            psrv_repo_packages: list = psrv_repo["packages"]

            outdated_packages = []

            repo_lookup = {
                pkg["id"]: {
                    "latestVersion": pkg["latestVersion"],
                    "versions": pkg["versions"],
                } for pkg in psrv_repo_packages
            }

            for rule in dummy_cr_package_rules:
                package_id = rule["packageId"]

                if package_id in repo_lookup and rule["version"] != repo_lookup[package_id]["latestVersion"]:
                    versions = repo_lookup[package_id]["versions"]
                    penultimate = versions[1] if len(versions) > 1 else None

                    outdated_packages.append({
                        "packageId": package_id,
                        "version": rule["version"],
                        "latestVersion": repo_lookup[package_id]["latestVersion"],
                        "penultimateVersion": penultimate,
                    })

            self.logger.log("Done!")
            # </editor-fold>

            # <editor-fold desc="Delete dummy CR">
            if dummy_cr:
                self.logger.log("Deleting dummy CR... ", nl=False)

                r_delete_dummy_cr = psrv_session.delete(f"{psrv_config.server_url}{dummy_cr['url']}")
                r_delete_dummy_cr.raise_for_status()

                self.logger.log("Done!")
            # </editor-fold>
        # </editor-fold>

        # <editor-fold desc="Stop PSRV">
        if self.stop_psrv:
            self.logger.log("Stopping the PSRV... ", nl=False)
            PsrvService.stop(instance=psrv)
            self.logger.log("Done!")
        # </editor-fold>

        # <editor-fold desc="Extract the list of known packages from PSRV release">
        self.logger.log("Extracting the list of known packages from PSRV release... ", nl=False)

        known_packages = [package["packageId"] for package in psrv_release_info["packageRules"]]
        known_packages.extend(["ALL"])

        self.logger.log("Done!")
        # </editor-fold>

        # <editor-fold desc="Extract the list of ticket IDs from PSRV release">
        self.logger.log("Extracting the list of ticket IDs from PSRV release... ", nl=False)
        tickets_from_psrv_release = psrv_release_info["ticketIds"]
        self.logger.log("Done!")

        self.logger.log(f"Found {len(tickets_from_psrv_release)} tickets in PSRV release.")
        # </editor-fold>

        # <editor-fold desc="Extract the change requests from PSRV release">
        self.logger.log("Extracting the change requests from PSRV release... ", nl=False)

        psrv_crs = psrv_release_info["changeRequests"]
        psrv_disabled_crs = [psrv_cr for psrv_cr in psrv_crs if psrv_cr["disabled"] is True]
        psrv_disabled_crs_list = [
            {
                "ID": psrv_disabled_cr["id"],
                "Author": psrv_disabled_cr["author"],
                "Disabled": psrv_disabled_cr["disabled"],
                "Disabled reason": psrv_disabled_cr["disableReason"],
                "Ticket IDs": psrv_disabled_cr["ticketIds"],
            }
            for psrv_disabled_cr in psrv_disabled_crs
        ]

        self.logger.log("Done!")
        # </editor-fold>

        # <editor-fold desc="Determine which tickets are only in the Jira rel, and which tickets are only in the PSRV rel">
        self.logger.log(
            "Determining which tickets are only in the Jira release, and which tickets are only in the PSRV release... ",
            nl=False)

        tickets_only_in_psrv_rel = list(set(tickets_from_psrv_release) - set(jira_release_tickets_ids))
        tickets_only_in_jira_rel = list(set(jira_release_tickets_ids) - set(tickets_from_psrv_release))

        self.logger.log("Done!")
        # </editor-fold>

        # <editor-fold desc="Get from Jira the tickets that are only in the PSRV release">
        self.logger.log("Getting from Jira the tickets that are only in the PSRV release... ", nl=False)

        for ticket_only_in_psrv_rel in tickets_only_in_psrv_rel:
            jira_release_tickets.append(jira.get_issue(ticket_only_in_psrv_rel))

        self.logger.log("Done!")
        # </editor-fold>

        # <editor-fold desc="Prepare the tickets information table">
        self.logger.log("Preparing the tickets information table... ", nl=False)

        table = PrettyTable()
        table.field_names = [
            "ID",
            "Assignee",
            "Reporter",
            "Status",
            "PO",
            "QC Assignee",
            "Code Reviewer",
            "Fix versions (Jira)",
            "Fix versions (PSRV)",
            "FV status (Jira)",
            "FV status (PSRV)",
            "H3 Build",
            "H3 Pkgs (Jira)",
            "H3 Pkgs (PSRV)",
            "H3 Invalid Pkgs (PSRV)",
            "H3 Pkgs status (Jira)",
            "H3 Pkgs status (PSRV)",
            "Is on PSRV?",
            "Is on Jira?",
            "Is in both?",
            "Has disabled CR?",
            "Is OK?",
        ]

        tickets_summary = []

        for issue in jira_release_tickets:
            is_in_psrv = (issue.key in tickets_from_psrv_release)
            is_in_jira = (issue.key in jira_release_tickets_ids)
            is_in_both = (is_in_psrv and is_in_jira)

            has_disabled_cr = any(issue.key == tId for disabled_cr in psrv_disabled_crs for tId in disabled_cr["ticketIds"])

            fix_version_psrv = next(
                (item["fixVersion"] for item in psrv_release_info["tickets"] if item["id"] == issue.key), None)
            h3_packages_psrv = next((item["packages"] for item in psrv_release_info["tickets"] if item["id"] == issue.key),
                                    None)

            if is_in_psrv:
                if not h3_packages_psrv:
                    h3_packages_status_psrv = False
                    h3_invalid_packages_psrv = None
                else:
                    h3_invalid_packages_psrv = _get_invalid_packages(h3_packages_psrv, known_packages)
                    h3_packages_status_psrv = not h3_invalid_packages_psrv
            else:
                h3_packages_status_psrv = None
                h3_invalid_packages_psrv = None

            h3_packages_status_jira = (
                    bool(getattr(issue.fields, JiraCustomField.H3_PACKAGES, None)) and
                    not _get_invalid_packages(getattr(issue.fields, JiraCustomField.H3_PACKAGES), known_packages)
            )

            fix_version_status_jira = (
                    len(issue.fields.fixVersions) == 1 and
                    (issue.fields.fixVersions[0].name == next_release.name)
            )

            fix_version_status_psrv = (
                    len(fix_version_psrv) == 1 and
                    fix_version_psrv[0] == next_release.name
            ) if isinstance(fix_version_psrv, list) else None

            is_ok = (
                    is_in_both and
                    not has_disabled_cr and
                    h3_packages_status_psrv and
                    h3_packages_status_jira and
                    fix_version_status_psrv and
                    fix_version_status_jira
            )

            tickets_summary.append([
                issue.key,
                issue.fields.assignee,
                issue.fields.reporter.displayName,
                issue.fields.status,
                getattr(getattr(issue.fields, JiraCustomField.PRODUCT_OWNER, None), "displayName", None),
                getattr(getattr(issue.fields, JiraCustomField.QC_ASSIGNEE, None), "displayName", None),
                getattr(getattr(issue.fields, JiraCustomField.CODE_REVIEWER, None), "displayName", None),
                [v.name for v in issue.fields.fixVersions] if issue.fields.fixVersions else None,
                fix_version_psrv or None,
                fix_version_status_jira,
                fix_version_status_psrv,
                getattr(issue.fields, JiraCustomField.H3_BUILD, None),
                getattr(issue.fields, JiraCustomField.H3_PACKAGES, None),
                h3_packages_psrv or None,
                h3_invalid_packages_psrv,
                h3_packages_status_jira,
                h3_packages_status_psrv,
                is_in_psrv,
                is_in_jira,
                is_in_both,
                has_disabled_cr,
                is_ok,
            ])

        table.add_rows(tickets_summary)
        table.none_format = ""

        def format_optional_boolean(_f, v):
            return "Y" if v is True else "N" if v is False else "N/A"

        def format_boolean(_f, v):
            return "Y" if v else "N"

        def format_list(_f, v):
            return ", ".join(v) if v else ""

        table.custom_format = {
            "Assignee": lambda _f, v: f"{v.displayName}" if v else "Unassigned",
            "Status": lambda _f, v: f"{v.name} (OK)" if v.statusCategory.key == "done" else f"{v.name} (KO)",
            "Fix versions (Jira)": format_list,
            "Fix versions (PSRV)": format_list,
            "FV status (Jira)": format_optional_boolean,
            "FV status (PSRV)": format_optional_boolean,
            "H3 Pkgs (Jira)": format_list,
            "H3 Pkgs (PSRV)": format_list,
            "H3 Invalid Pkgs (PSRV)": format_list,
            "H3 Pkgs status (Jira)": format_optional_boolean,
            "H3 Pkgs status (PSRV)": format_optional_boolean,
            "Is on PSRV?": format_boolean,
            "Is on Jira?": format_boolean,
            "Is in both?": format_boolean,
            "Has disabled CR?": format_boolean,
            "Is OK?": format_boolean,
        }

        self.logger.log("Done!")
        # </editor-fold>

        # <editor-fold desc="Extracting unready tickets and tickets with invalid packages">
        self.logger.log("Extracting unready tickets and tickets with invalid packages... ", nl=False)

        unready_tickets = [
            t.key
            for t in jira_release_tickets
            if t.fields.status.statusCategory.key != "done"  # can be 'done', 'indeterminate', 'new'
        ]

        tickets_with_invalid_pkgs = [
            t[0]
            for t in tickets_summary
            if t[17] is True and t[14]
        ]

        self.logger.log("Done!")
        # </editor-fold>

        # <editor-fold desc="Prepare message to send on the Microsoft Teams channel">
        self.logger.log("Preparing the message to send on the Teams channel... ", nl=False)

        project_image = jira.get_image_data_for_project(self.project_key)
        base64_data = base64.b64encode(project_image).decode("utf-8")
        data_uri = f"data:image/png;base64,{base64_data}"

        outdated_packages_f = [
            f"{p['packageId']} {p['version']} (latest: {p['latestVersion']})"
            for p in outdated_packages
        ]

        invalid_fix_versions_jira = [
            t[0] for t in tickets_summary if t[9] is False
        ]

        invalid_fix_versions_psrv = [
            t[0] for t in tickets_summary if t[10] is False and t[17] is True
        ]

        card_data = {
            "title": f"Release Report {next_release.name}",
            "description": f"Release report generated at {datetime.datetime.now().strftime('%Y/%m/%d %H:%M:%S')} UTC.",
            "project": {
                "name": "ET",
                "avatar": data_uri,
            },
            "release": {
                "name": next_release.name,
                "startDateUtc": datetime.datetime.strptime(next_release.startDate, "%Y-%m-%d")
                if hasattr(next_release, "startDate") else None,
                "url": urljoin(
                    config.services.jira.base_url,
                    f"/projects/{self.project_key}/versions/{next_release.id}/tab/release-report-all-issues",
                ),
            },
            "viewUrl": "https://adaptivecards.io",
            "properties": [
                {
                    "title": "Tickets missing in PSRV",
                    "value": f"{len(tickets_only_in_jira_rel)}",
                },
                # @see https://hsoftware.atlassian.net/browse/ET-39439
                {
                    "title": "Invalid FV",
                    "value": f"{len(list(set(invalid_fix_versions_psrv + invalid_fix_versions_jira)))}",
                },
                {
                    "title": "Disabled CRs",
                    "value": f"{len(psrv_disabled_crs_list)}",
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

        tickets_by_assignee = {}
        for ticket in tickets_summary:
            ticket_id = ticket[0]
            assignee = ticket[1]
            has_disabled_cr = ticket[20]

            if assignee not in tickets_by_assignee:
                tickets_by_assignee[assignee] = {
                    "missing_psrv": [],
                    "missing_jira": [],
                    "invalid_fix_versions": [],
                    "disabled_change_requests": [],
                    "invalid_h3_packages": [],
                    "unready": [],
                }

            # si ticket_id est dans liste de tickets à problèmes...
            if ticket_id in tickets_only_in_jira_rel:
                tickets_by_assignee[assignee]["missing_psrv"].append(ticket_id)

            if ticket_id in tickets_only_in_psrv_rel:
                tickets_by_assignee[assignee]["missing_jira"].append(ticket_id)

            if ticket_id in invalid_fix_versions_jira or ticket_id in invalid_fix_versions_psrv:
                tickets_by_assignee[assignee]["invalid_fix_versions"].append(ticket_id)

            if has_disabled_cr:
                tickets_by_assignee[assignee]["disabled_change_requests"].append(ticket_id)

            if ticket_id in tickets_with_invalid_pkgs:
                tickets_by_assignee[assignee]["invalid_h3_packages"].append(ticket_id)

            if ticket_id in unready_tickets:
                tickets_by_assignee[assignee]["unready"].append(ticket_id)

        tickets_by_assignee_headers = ["User", "Missing PSRV", "Invalid FV", "Disabled CRs",
                                       "Invalid H3 Pkgs", "Unready"]
        tickets_by_assignee_rows = [{
            "type": "TableRow",
            "cells": [
                {
                    "type": "TableCell",
                    "items": [
                        {
                            "type": "TextBlock",
                            "text": t,
                            "wrap": 1,
                        },
                    ],
                    "style": "accent",
                } for t in tickets_by_assignee_headers
            ],
        }]

        entities = []
        tagged_people_text_block = ""

        # Get Lucca users. This will be useful when checking whether employees are on leave.
        with LuccaCalendar(host=config.services.lucca.host, token=config.services.lucca.api_key) as calendar:
            today_date = datetime.datetime.now(tz=datetime.UTC).date()
            absences = calendar.retrieve_between(today_date, today_date)

        # For each assignee: get its UPN from Active Directory, add a row to the "tickets by assignee" table,
        # and add it to the "entities" list.
        # See https://learn.microsoft.com/en-us/microsoftteams/platform/task-modules-and-cards/cards/cards-format
        # section "Sample Adaptive Card with a mention"
        for assignee, assignee_data in tickets_by_assignee.items():
            # Assignee is None when the ticket is unassigned
            if assignee is None:
                continue

            if all(not assignee_data[key] for key in assignee_data):
                continue

            ldap = LdapService(
                server_url=config.services.ldap.host,
                username=config.services.ldap.username,
                password=config.services.ldap.password,
                base_dn=config.services.ldap.base_dn,
                use_ssl=config.services.ldap.use_ssl,
            )

            try:
                assignee_upn = _get_upn_from_email(assignee.emailAddress, ldap)

                if not assignee_upn:
                    self.logger.log(f"No user was found on the AD for email {assignee.emailAddress}.")
            except LDAPException:
                assignee_upn = None
                self.logger.log("Unable to get Assignee UPN from AD.")

            # Add the mention to the entity list
            if assignee_upn:
                username = assignee_upn.split("@")[0]

                if username in absences:
                    self.logger.log(f"User {username} is absent today.")

                    for ticket_numbers in assignee_data.values():
                        for ticket_number in ticket_numbers:
                            t = next((t for t in jira_release_tickets if t.key == ticket_number), None)

                            if t:
                                self.logger.log(f"Ticket {t.key}:")
                                qc_assignee = getattr(t.fields, JiraCustomField.QC_ASSIGNEE, None)
                                code_reviewer = getattr(t.fields, JiraCustomField.CODE_REVIEWER, None)

                                tagged_people_text_block = _process_ticket_reviewer(
                                    qc_assignee, entities, tagged_people_text_block, ldap, self.logger
                                )

                                tagged_people_text_block = _process_ticket_reviewer(
                                    code_reviewer, entities, tagged_people_text_block, ldap, self.logger
                                )
                else:
                    entity = _create_mention_entity(assignee.displayName, assignee_upn)
                    tagged_people_text_block = _add_entity_to_tagged_people(entity, entities, tagged_people_text_block)
            else:
                tagged_people_text_block = _add_display_name_to_tagged_people(
                    assignee.displayName, tagged_people_text_block,
                )

            # Row to be added to the table
            row = _create_table_row(assignee, assignee_data)
            tickets_by_assignee_rows.append(row)

        teams_message = {
            "type": "message",
            "attachments": [
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "contentUrl": "null",
                    "content": {
                        "type": "AdaptiveCard",
                        "body": [
                            {
                                "type": "ColumnSet",
                                "columns": [
                                    {
                                        "type": "Column",
                                        "items": [
                                            {
                                                "type": "Image",
                                                "style": "Person",
                                                "url": f"{card_data['project']['avatar']}",
                                                "altText": f"{card_data['project']['name']} - "
                                                           f"{card_data['release']['name']}",
                                                "size": "Small",
                                            },
                                        ],
                                        "width": "auto",
                                    },
                                    {
                                        "type": "Column",
                                        "items": [
                                            {
                                                "type": "TextBlock",
                                                "weight": "Bolder",
                                                "text": f"{card_data['project']['name']} - {card_data['release']['name']}",
                                                "wrap": "true",
                                            },
                                            {
                                                "type": "TextBlock",
                                                "spacing": "None",
                                                "text": f"Created {card_data['release']['startDateUtc']:%Y/%m/%d}"
                                                if card_data["release"]["startDateUtc"] else "No start date",
                                                "isSubtle": "true",
                                                "wrap": "true",
                                            },
                                        ],
                                        "width": "stretch",
                                    },
                                ],
                            },
                            {
                                "type": "TextBlock",
                                "text": f"{card_data['description']}",
                                "wrap": "true",
                            },
                            {
                                "type": "FactSet",
                                "facts": card_data["properties"],
                            },
                        {
                            "type": "TextBlock",
                            "text": tagged_people_text_block,
                            "wrap": "true",
                        },
                    ],
                    "actions": [
                        {
                            "type": "Action.OpenUrl",
                            "title": "View Jira release",
                            "url": card_data["release"]["url"],
                        },
                        {
                            "type": "Action.OpenUrl",
                            "title": "Open dashboard",
                            "url": config.services.dashboard.url,
                        },
                        {
                            "type": "Action.OpenUrl",
                            "title": "Help",
                            "url": config.services.dashboard.help_url,
                        },
                    ],
                    "msteams": {
                        "width": "Full",
                        "entities": entities,
                    },
                    "$schema": "https://adaptivecards.io/schemas/adaptive-card.json",
                    "version": "1.5",
                    },
                },
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "contentUrl": "null",
                    "content": {
                        "type": "AdaptiveCard",
                        "body": [
                            {
                                "type": "TextBlock",
                                "text": f"{card_data['project']['name']} - {card_data['release']['name']}",
                                "wrap": "true",
                            },
                            {
                                "type": "Table",
                                "columns": [
                                    {
                                        "width": 1,
                                    } for _ in tickets_by_assignee_headers
                                ],
                                "rows": tickets_by_assignee_rows,
                            },
                        ],
                        "msteams": {
                            "width": "Full",
                        },
                        "$schema": "https://adaptivecards.io/schemas/adaptive-card.json",
                        "version": "1.5",
                    },
                },
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "contentUrl": "null",
                    "content": {
                        "type": "AdaptiveCard",
                        "body": [
                            {
                                "type": "TextBlock",
                                "text": f"{ self.reply_to_message_id }",
                                "wrap": "true",
                            },
                        ],
                        "$schema": "https://adaptivecards.io/schemas/adaptive-card.json",
                        "version": "1.5",
                    },
                },
            ],
        }
        self.logger.log("Done!")
        # </editor-fold>

        # <editor-fold desc="Send the message on the Teams channel">
        self.logger.log("Sending the message on the Teams channel... ", nl=False)

        with requests.Session() as s:
            retries = Retry(
                total=5,
                backoff_factor=0.1,
                allowed_methods={"GET", "POST"},
                status_forcelist=[408, 429, 500, 502, 503, 504],
            )

            s.mount("https://", HTTPAdapter(max_retries=retries))

            r = s.post(
                url=f"{config.services.teams.workflow.host}/"
                    f"powerautomate/automations/direct/workflows/"
                    f"{config.services.teams.workflow.id}/"
                    f"triggers/manual/paths/invoke",
                json=teams_message,
                params={
                    "api-version": config.services.teams.workflow.api_version,
                    "sp": "/triggers/manual/run",
                    "sv": "1.0",
                    "sig": config.services.teams.workflow.signature,
                },
            )

            r.raise_for_status()

        self.logger.log("Done!")
        # </editor-fold>
        return table


def _get_invalid_packages(ticket_packages, release_package_rules):
    if not release_package_rules:
        return ticket_packages

    return [
        ticket_package
        for ticket_package in ticket_packages
        if (
            ticket_package not in release_package_rules
            and ticket_package.replace("-", "_") not in release_package_rules
        )
    ]


def _tickets_list_to_formatted_string(ticket_ids, *, with_link=False):
    return ", ".join(
        [
            f"[{ticket_id}]({urljoin(config.services.jira.base_url, f'browse/{ticket_id}')})" if with_link
            else f"{ticket_id}"
            for ticket_id in ticket_ids
        ],
    ) if ticket_ids else ""


def _entity_already_exists(entities, new_entity):
    """Check if an entity with the same mentioned ID already exists in the list."""
    return any(
        entity.get("mentioned", {}).get("id") == new_entity.get("mentioned", {}).get("id")
        for entity in entities
    )


def _create_mention_entity(display_name: str, upn: str) -> dict:
    """Create a mention entity for Teams messaging."""
    return {
        "type": "mention",
        "text": f"<at>{display_name}</at>",
        "mentioned": {
            "id": upn,
            "name": display_name,
        },
    }


def _add_entity_to_tagged_people(entity: dict, entities: list, tagged_people_text_block: str) -> str:
    """Add entity to the tagged people list if it doesn't already exist."""
    if not _entity_already_exists(entities, entity):
        if tagged_people_text_block:
            tagged_people_text_block += ", "

        entities.append(entity)
        tagged_people_text_block += f"{entity['text']}"

    return tagged_people_text_block


def _add_display_name_to_tagged_people(display_name: str, tagged_people_text_block: str) -> str:
    """Add display name to tagged people text block if not already present."""
    if display_name not in tagged_people_text_block:
        if tagged_people_text_block:
            tagged_people_text_block += ", "
        tagged_people_text_block += display_name
    return tagged_people_text_block


def _process_ticket_reviewer(reviewer, entities: list, tagged_people_text_block: str, ldap, logger: ProgressLogger) -> str:
    """Process QC assignee or code reviewer for a ticket."""
    if not reviewer:
        return tagged_people_text_block

    try:
        reviewer_upn = _get_upn_from_email(reviewer.emailAddress, ldap)
        if reviewer_upn:
            entity = _create_mention_entity(reviewer.displayName, reviewer_upn)
            tagged_people_text_block = _add_entity_to_tagged_people(entity, entities, tagged_people_text_block)
        else:
            logger.log(f"No user was found on the AD for email {reviewer.emailAddress}.")
            tagged_people_text_block = _add_display_name_to_tagged_people(
                reviewer.displayName, tagged_people_text_block,
            )
    except LDAPException:
        logger.log("Unable to get UPN from AD.")

    return tagged_people_text_block


def _create_table_row(assignee, assignee_data) -> dict:
    """Create a table row for the assignee data."""
    return {
        "type": "TableRow",
        "cells": [
            {
                "type": "TableCell",
                "items": [{
                    "type": "TextBlock",
                    "text": assignee.displayName, "wrap": "true",
                }],
                "style": "accent",
            },
            {
                "type": "TableCell",
                "items": [{
                    "type": "TextBlock",
                    "text": _tickets_list_to_formatted_string(assignee_data["missing_psrv"]),
                    "wrap": "true",
                }],
                "style": "accent",
            },
            {
                "type": "TableCell",
                "items": [{
                    "type": "TextBlock",
                    "text": _tickets_list_to_formatted_string(list(set(
                        assignee_data["missing_jira"] + assignee_data["invalid_fix_versions"],
                    ))),
                    "wrap": "true",
                }],
                "style": "accent",
            },
            {
                "type": "TableCell",
                "items": [{
                    "type": "TextBlock",
                    "text": _tickets_list_to_formatted_string(assignee_data["disabled_change_requests"]),
                    "wrap": "true",
                }],
                "style": "accent",
            },
            {
                "type": "TableCell",
                "items": [{
                    "type": "TextBlock",
                    "text": _tickets_list_to_formatted_string(assignee_data["invalid_h3_packages"]),
                    "wrap": "true",
                }],
                "style": "accent",
            },
            {
                "type": "TableCell",
                "items": [{
                    "type": "TextBlock",
                    "text": _tickets_list_to_formatted_string(assignee_data["unready"]),
                    "wrap": "true",
                }],
                "style": "accent",
            },
        ],
    }


def _get_upn_from_email(email_address, ldap_service):
    upn = None

    search_result = ldap_service.get_users_by_email(email_address)
    first_user = search_result[0] if search_result else None

    if first_user:
        upn = first_user["userPrincipalName"]

    return upn
