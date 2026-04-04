"""Release report generator service."""

from dataclasses import dataclass
from typing import Any

from prettytable import PrettyTable

from app.logic.enums.jira_custom_field import JiraCustomField


@dataclass
class TicketSummary:
    """Summary of a ticket for the release report."""

    ticket_id: str
    assignee: Any  # Jira User object or None
    reporter: str
    status: Any  # Jira Status object
    product_owner: str | None
    qc_assignee: str | None
    code_reviewer: str | None
    fix_versions_jira: list[str] | None
    fix_versions_psrv: list[str] | None
    fix_version_status_jira: bool | None
    fix_version_status_psrv: bool | None
    h3_build: str | None
    h3_packages_jira: list[str] | None
    h3_packages_psrv: list[str] | None
    h3_invalid_packages_psrv: list[str] | None
    h3_packages_status_jira: bool | None
    h3_packages_status_psrv: bool | None
    is_on_psrv: bool
    is_on_jira: bool
    is_in_both: bool
    has_disabled_cr: bool
    is_ok: bool


class ReleaseReportGenerator:
    """Service to generate tables and summarize ticket statuses."""

    def __init__(self, release_prefix: str) -> None:
        """Initialize the generator.

        Args:
            release_prefix: The prefix for this release.
        """
        self.release_prefix = release_prefix

    def _get_invalid_packages(self, ticket_packages: Any, release_package_rules: Any) -> list[str]:  # noqa: PLR6301
        """Get invalid packages based on rules.

        Returns:
            List of invalid packages.
        """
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

    def generate_tickets_summary(
        self,
        jira_release_tickets: list[Any],
        tickets_from_psrv_release: list[str],
        jira_release_tickets_ids: list[str],
        psrv_release_info: dict[str, Any],
        psrv_disabled_crs: list[dict[str, Any]],
        known_packages: list[str],
        next_release_name: str,
    ) -> tuple[PrettyTable, list[TicketSummary]]:
        """Generate summary report table and list of TicketSummary.

        Args:
            jira_release_tickets: Jira ticket issues.
            tickets_from_psrv_release: IDs from PSRV release.
            jira_release_tickets_ids: IDs from Jira release.
            psrv_release_info: Info dict from PSRV.
            psrv_disabled_crs: Disabled CRs from PSRV.
            known_packages: Known H3 packages.
            next_release_name: Expected next release name.

        Returns:
            A tuple of (PrettyTable, list of TicketSummary objects).
        """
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

        tickets_summary: list[TicketSummary] = []

        for issue in jira_release_tickets:
            is_in_psrv = issue.key in tickets_from_psrv_release
            is_in_jira = issue.key in jira_release_tickets_ids
            is_in_both = is_in_psrv and is_in_jira

            has_disabled_cr = any(
                issue.key == tId for disabled_cr in psrv_disabled_crs for tId in disabled_cr["ticketIds"]
            )

            fix_version_psrv = next(
                (item["fixVersion"] for item in psrv_release_info["tickets"] if item["id"] == issue.key),
                None,
            )

            h3_packages_psrv = next(
                (item["packages"] for item in psrv_release_info["tickets"] if item["id"] == issue.key),
                None,
            )

            if is_in_psrv:
                if not h3_packages_psrv:
                    h3_packages_status_psrv = False
                    h3_invalid_packages_psrv = None
                else:
                    h3_invalid_packages_psrv = self._get_invalid_packages(h3_packages_psrv, known_packages)
                    h3_packages_status_psrv = not h3_invalid_packages_psrv
            else:
                h3_packages_status_psrv = None
                h3_invalid_packages_psrv = None

            h3_packages_status_jira = bool(
                getattr(issue.fields, JiraCustomField.H3_PACKAGES, None),
            ) and not self._get_invalid_packages(getattr(issue.fields, JiraCustomField.H3_PACKAGES), known_packages)

            fix_version_status_jira = len(issue.fields.fixVersions) == 1 and (
                issue.fields.fixVersions[0].name == next_release_name
            )

            fix_version_status_psrv = (
                (len(fix_version_psrv) == 1 and fix_version_psrv[0] == next_release_name)
                if isinstance(fix_version_psrv, list)
                else None
            )

            is_ok = (
                is_in_both
                and not has_disabled_cr
                and h3_packages_status_psrv
                and h3_packages_status_jira
                and fix_version_status_psrv
                and fix_version_status_jira
            )

            summary = TicketSummary(
                ticket_id=issue.key,
                assignee=issue.fields.assignee,
                reporter=issue.fields.reporter.displayName,
                status=issue.fields.status,
                product_owner=getattr(getattr(issue.fields, JiraCustomField.PRODUCT_OWNER, None), "displayName", None),
                qc_assignee=getattr(getattr(issue.fields, JiraCustomField.QC_ASSIGNEE, None), "displayName", None),
                code_reviewer=getattr(getattr(issue.fields, JiraCustomField.CODE_REVIEWER, None), "displayName", None),
                fix_versions_jira=[v.name for v in issue.fields.fixVersions] if issue.fields.fixVersions else None,
                fix_versions_psrv=fix_version_psrv or None,
                fix_version_status_jira=fix_version_status_jira,
                fix_version_status_psrv=fix_version_status_psrv,
                h3_build=getattr(issue.fields, JiraCustomField.H3_BUILD, None),
                h3_packages_jira=getattr(issue.fields, JiraCustomField.H3_PACKAGES, None),
                h3_packages_psrv=h3_packages_psrv or None,
                h3_invalid_packages_psrv=h3_invalid_packages_psrv,
                h3_packages_status_jira=h3_packages_status_jira,
                h3_packages_status_psrv=h3_packages_status_psrv,
                is_on_psrv=is_in_psrv,
                is_on_jira=is_in_jira,
                is_in_both=is_in_both,
                has_disabled_cr=has_disabled_cr,
                is_ok=is_ok,
            )

            tickets_summary.append(summary)

            table.add_row([
                summary.ticket_id,
                summary.assignee,
                summary.reporter,
                summary.status,
                summary.product_owner,
                summary.qc_assignee,
                summary.code_reviewer,
                summary.fix_versions_jira,
                summary.fix_versions_psrv,
                summary.fix_version_status_jira,
                summary.fix_version_status_psrv,
                summary.h3_build,
                summary.h3_packages_jira,
                summary.h3_packages_psrv,
                summary.h3_invalid_packages_psrv,
                summary.h3_packages_status_jira,
                summary.h3_packages_status_psrv,
                summary.is_on_psrv,
                summary.is_on_jira,
                summary.is_in_both,
                summary.has_disabled_cr,
                summary.is_ok,
            ])

        table.none_format = ""

        def format_optional_boolean(_f: Any, v: Any) -> str:
            return "Y" if v is True else "N" if v is False else "N/A"

        def format_boolean(_f: Any, v: Any) -> str:
            return "Y" if v else "N"

        def format_list(_f: Any, v: Any) -> str:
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

        return table, tickets_summary

    def analyze_tickets_by_assignee(  # noqa: PLR6301
        self,
        tickets_summary: list[TicketSummary],
        tickets_only_in_jira_rel: list[str],
        tickets_only_in_psrv_rel: list[str],
        unready_tickets: list[str],
    ) -> dict[Any, dict[str, list[str]]]:
        """Group and analyze tickets by assignee.

        Args:
            tickets_summary: The generated ticket summaries.
            tickets_only_in_jira_rel: Missing in PSRV.
            tickets_only_in_psrv_rel: Missing in Jira.
            unready_tickets: Tickets not ready for release.

        Returns:
            Dictionary mapped by assignee containing analyzed flags.
        """
        tickets_by_assignee = {}

        invalid_fix_versions_jira = [t.ticket_id for t in tickets_summary if t.fix_version_status_jira is False]

        invalid_fix_versions_psrv = [
            t.ticket_id for t in tickets_summary if t.fix_version_status_psrv is False and t.is_on_psrv is True
        ]

        tickets_with_invalid_pkgs = [
            t.ticket_id for t in tickets_summary if t.is_on_psrv is True and t.h3_invalid_packages_psrv
        ]

        for ticket in tickets_summary:
            ticket_id = ticket.ticket_id
            assignee = ticket.assignee
            has_disabled_cr = ticket.has_disabled_cr

            if assignee not in tickets_by_assignee:
                tickets_by_assignee[assignee] = {
                    "missing_psrv": [],
                    "missing_jira": [],
                    "invalid_fix_versions": [],
                    "disabled_change_requests": [],
                    "invalid_h3_packages": [],
                    "unready": [],
                }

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

        return tickets_by_assignee
