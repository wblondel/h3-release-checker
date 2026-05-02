"""History tab definition for the web UI."""

import json
from collections.abc import Callable
from datetime import datetime

from nicegui import ui

from app.logic.config import config
from app.logic.services.history import HistoryService


def _format_timestamp(iso_str: str) -> str:
    """Format an ISO timestamp into a human-readable string.

    Args:
        iso_str: ISO 8601 timestamp string.

    Returns:
        Formatted timestamp like 'Apr 6, 2026 14:18'.
    """
    try:
        dt = datetime.fromisoformat(iso_str)
        return dt.strftime("%b %d, %Y %H:%M")
    except (ValueError, TypeError):
        return iso_str


def _jira_ticket_url(ticket_id: str) -> str:
    """Build a Jira browse URL for a ticket.

    Args:
        ticket_id: The Jira ticket key (e.g. ET-1234).

    Returns:
        The full Jira URL.
    """
    base = config.services.jira.base_url.rstrip("/")
    return f"{base}/browse/{ticket_id}"


def _format_duration(seconds: float | None) -> str:
    """Format duration in seconds to a human-readable string.

    Args:
        seconds: Duration in seconds, or None.

    Returns:
        Formatted string like '2m 35s' or '—' if None.
    """
    if seconds is None:
        return "—"
    minutes, secs = divmod(int(seconds), 60)
    if minutes > 0:
        return f"{minutes}m {secs}s"
    return f"{secs}s"


def history_tab(
    execution_id: str | None = None,
    on_navigate: Callable[[str | None], None] | None = None,
    role: str = "readwrite",
) -> None:
    """Render the history tab.

    Args:
        execution_id: Optional ID to auto-load.
        on_navigate: Callback to update the browser URL on navigation.
        role: The user's role ('readwrite' or 'read').
    """
    service = HistoryService()

    # Use a mutable dict for state within the closure
    state = {"selected_id": execution_id}

    @ui.refreshable
    def render_content() -> None:
        with ui.column().classes("w-full max-w-7xl mx-auto items-stretch"):
            if state["selected_id"]:
                _render_detail_view(service, state, show_list, role=role)
            else:
                _render_list_view(service, show_detail, render_content, role=role)

    def show_list() -> None:
        state["selected_id"] = None
        if on_navigate:
            on_navigate(None)
        render_content.refresh()

    def show_detail(id_val: str) -> None:
        state["selected_id"] = id_val
        if on_navigate:
            on_navigate(id_val)
        render_content.refresh()

    # Efficient auto-refresh mechanism
    last_count = [service.count_executions()]

    def check_refresh() -> None:
        # Only refresh if we're not currently looking at a specific detail view
        if not state["selected_id"]:
            current_count = service.count_executions()
            if current_count != last_count[0]:
                last_count[0] = current_count
                render_content.refresh()

    ui.timer(2.0, check_refresh)

    render_content()


def _render_list_view(
    service: HistoryService,
    show_detail: Callable[[str], None],
    render_content: ui.refreshable,
    *,
    role: str = "readwrite",
) -> None:
    """Render the execution history list view.

    Args:
        service: The history service instance.
        show_detail: Callback to navigate to a detail view.
        render_content: The refreshable to trigger on changes.
        role: The user's role ('readwrite' or 'read').
    """
    executions = service.list_executions()

    # Format timestamps and duration for display
    for ex in executions:
        ex["display_time"] = _format_timestamp(ex["timestamp"])
        ex["display_duration"] = _format_duration(ex.get("duration_seconds"))

    # Collect unique values for filters
    all_statuses = sorted({ex["status"] for ex in executions})
    all_releases = sorted({ex["release_name"] for ex in executions})

    with ui.row().classes("w-full justify-between items-center mb-4"):
        ui.label("Execution History").classes("text-xl font-bold")

        with ui.row().classes("gap-2"):
            ui.button("Refresh", on_click=render_content.refresh, icon="refresh").props("flat color=primary")

            if executions and role == "readwrite":

                def confirm_clear() -> None:
                    count = service.delete_all_executions()
                    ui.notify(f"Deleted {count} record(s).", type="warning")
                    render_content.refresh()

                ui.button("Clear All", on_click=confirm_clear, icon="delete_sweep").props("flat color=negative")

    if not executions:
        ui.label("No history available.")
        return

    # Filters
    with ui.row().classes("w-full gap-4 mb-2 items-end"):
        status_filter = ui.select(
            ["All", *all_statuses],
            value="All",
            label="Status",
        ).classes("w-36")

        release_filter = ui.select(
            ["All", *all_releases],
            value="All",
            label="Release",
        ).classes("w-48")

    columns = [
        {"name": "timestamp", "label": "Time", "field": "display_time", "sortable": True},
        {"name": "release", "label": "Release", "field": "release_name", "sortable": True},
        {"name": "project", "label": "Project", "field": "project_key", "sortable": True},
        {"name": "duration", "label": "Duration", "field": "display_duration", "sortable": True},
        {"name": "status", "label": "Status", "field": "status", "sortable": True},
        {"name": "actions", "label": "Actions", "field": "actions"},
    ]

    with ui.table(
        columns=columns,
        rows=executions,
        pagination=10,
    ).classes("w-full") as table:
        table.add_slot(
            "body-cell-status",
            """
            <q-td :props="props">
                <q-badge
                    :color="props.value === 'error' ? 'red' : props.value === 'partial' ? 'orange' : 'green'"
                    :label="props.value"
                />
            </q-td>
            """,
        )

        table.add_slot(
            "body-cell-actions",
            """
            <q-td :props="props">
                <q-btn
                    size="sm"
                    color="primary"
                    icon="visibility"
                    flat
                    round
                    @click="$parent.$emit('view', props.row)"
                >
                    <q-tooltip>View report</q-tooltip>
                </q-btn>"""
            + (
                """
                <q-btn
                    size="sm"
                    color="negative"
                    icon="delete"
                    flat
                    round
                    @click="$parent.$emit('delete', props.row)"
                >
                    <q-tooltip>Delete</q-tooltip>
                </q-btn>"""
                if role == "readwrite"
                else ""
            )
            + """
            </q-td>
            """,
        )

        table.on("view", lambda e: show_detail(e.args["id"]))

        def delete_row(e: object) -> None:
            service.delete_execution(e.args["id"])
            ui.notify("Record deleted.", type="warning")
            render_content.refresh()

        table.on("delete", delete_row)

    # Wire filters to table
    def apply_filters() -> None:
        filtered = executions
        if status_filter.value != "All":
            filtered = [ex for ex in filtered if ex["status"] == status_filter.value]
        if release_filter.value != "All":
            filtered = [ex for ex in filtered if ex["release_name"] == release_filter.value]
        table.rows = filtered
        table.update()

    status_filter.on_value_change(lambda _: apply_filters())
    release_filter.on_value_change(lambda _: apply_filters())


def _render_detail_view(  # noqa: PLR0915
    service: HistoryService,
    state: dict,
    show_list: Callable[[], None],
    *,
    role: str = "readwrite",  # noqa: ARG001
) -> None:
    """Render the execution detail view.

    Args:
        service: The history service instance.
        state: Mutable state dict with selected_id.
        show_list: Callback to return to list view.
        role: The user's role ('readwrite' or 'read').
    """
    execution = service.get_execution(state["selected_id"])
    if not execution:
        ui.label("Execution not found.").classes("text-red")
        ui.button("Back", on_click=show_list)
        return

    with ui.row().classes("w-full items-center justify-between"):
        ui.button("Back", on_click=show_list, icon="arrow_back")

        report_name_label = f"Report: {execution['release_name']} ({execution['project_key']})"
        ui.label(report_name_label).classes("text-xl font-bold")

        with ui.row().classes("items-center gap-4"):
            status = execution["status"]
            status_colors = {"error": "text-red", "partial": "text-orange", "success": "text-green"}
            status_color = status_colors.get(status, "text-grey")
            ui.label(f"Status: {status}").classes(f"font-semibold {status_color}")

            def download_json() -> None:
                content = json.dumps(execution, indent=2, default=str)
                ui.download(content.encode(), f"report_{state['selected_id']}.json")

            ui.button("Export JSON", on_click=download_json, icon="download").props("flat color=primary dense")

    # Show formatted timestamp and duration
    duration = _format_duration(execution.get("duration_seconds"))
    meta_text = f"Executed: {_format_timestamp(execution['timestamp'])}  ·  Duration: {duration}"
    ui.label(meta_text).classes("text-sm text-grey")

    ui.separator()

    # If the execution failed, show the error and logs, then return early
    summary = execution["report_summary"]
    if execution["status"] == "error":
        ui.label("This execution failed before completing.").classes("text-lg font-bold text-red mt-2")
        error_msg = summary.get("error", "Unknown error")
        with ui.expansion("Error Details", icon="error").classes("w-full mt-2").props("default-opened"):
            ui.code(error_msg).classes("w-full")

        with ui.expansion("Execution Logs").classes("w-full mt-2"):
            log = ui.log().classes("w-full h-64")
            for line in execution.get("logs", []):
                log.push(line)
        return

    # If the execution is partial (report OK, Teams failed), show a warning banner
    if execution["status"] == "partial":
        teams_error = summary.get("teams_error", "Unknown error")
        with ui.card().classes("w-full bg-orange-50 border-l-4 border-orange-400 p-4 mt-2"):
            ui.label("⚠ Teams notification failed").classes("font-bold text-orange")
            ui.label("The report was generated successfully but could not be sent to Teams.")
            with ui.expansion("Teams Error Details").classes("w-full mt-2"):
                ui.code(teams_error).classes("w-full")
        ui.separator()

    # Report Summary Stats
    with ui.grid(columns=4).classes("w-full gap-4"):
        with ui.card().classes("p-4"):
            ui.label(f"Tickets: {summary.get('tickets_count', 0)}")
        with ui.card().classes("p-4"):
            ui.label(f"Missing PSRV: {summary.get('missing_psrv_count', 0)}")
        with ui.card().classes("p-4"):
            ui.label(f"Invalid Pkgs: {summary.get('invalid_h3_pkgs_count', 0)}")
        with ui.card().classes("p-4"):
            ui.label(f"Unready: {summary.get('unready_tickets_count', 0)}")

    ui.separator()

    # --- By Assignee Table ---
    _render_assignee_table(summary)

    ui.separator()

    # --- Ticket Table ---
    _render_tickets_table(summary)

    ui.separator()
    with ui.expansion("Execution Logs").classes("w-full"):
        log = ui.log().classes("w-full h-64")
        for line in execution.get("logs", []):
            log.push(line)


def _render_assignee_table(summary: dict) -> None:
    """Render the actionable items by assignee table.

    Args:
        summary: The report summary dict.
    """
    tickets_by_assignee = summary.get("tickets_by_assignee", {})

    # Convert dictionary format to list of rows for table
    final_assignee_rows = []
    if tickets_by_assignee:
        for assignee_name, data in tickets_by_assignee.items():
            missing_jira_invalid_fv = data.get("missing_jira", []) + data.get("invalid_fix_versions", [])

            formatted_row = {
                "assignee": assignee_name,
                "missing_psrv": ", ".join(data.get("missing_psrv", [])),
                "missing_jira_invalid_fv": ", ".join(set(missing_jira_invalid_fv)),
                "disabled_crs": ", ".join(data.get("disabled_change_requests", [])),
                "invalid_h3_pkgs": ", ".join(data.get("invalid_h3_packages", [])),
                "unready": ", ".join(data.get("unready", [])),
            }

            has_issues = any([
                data.get("missing_psrv"),
                data.get("missing_jira"),
                data.get("invalid_fix_versions"),
                data.get("disabled_change_requests"),
                data.get("invalid_h3_packages"),
                data.get("unready"),
            ])

            if has_issues:
                final_assignee_rows.append(formatted_row)

    if final_assignee_rows:
        ui.label("Actionable Items by Assignee").classes("text-lg font-bold mt-4")
        assignee_columns = [
            {"name": "assignee", "label": "Assignee", "field": "assignee", "sortable": True},
            {"name": "missing_psrv", "label": "Missing PSRV", "field": "missing_psrv"},
            {
                "name": "missing_jira_invalid_fv",
                "label": "Missing Jira / Invalid FV",
                "field": "missing_jira_invalid_fv",
            },
            {"name": "disabled_crs", "label": "Disabled CRs", "field": "disabled_crs"},
            {"name": "invalid_h3_pkgs", "label": "Invalid H3 Pkgs", "field": "invalid_h3_pkgs"},
            {"name": "unready", "label": "Unready", "field": "unready"},
        ]
        ui.table(columns=assignee_columns, rows=final_assignee_rows, pagination=10).classes("w-full mb-8")


def _render_tickets_table(summary: dict) -> None:
    """Render the ticket summary table with Jira links and visual indicators.

    Args:
        summary: The report summary dict.
    """
    tickets = summary.get("tickets_summary", [])

    if not tickets:
        ui.label("No ticket data available.")
        return

    # Flatten data for table
    rows = []
    for t in tickets:
        row = t.copy()
        row["assignee_name"] = t["assignee"]["displayName"] if t.get("assignee") else "Unassigned"
        row["status_name"] = t["status"]["name"] if t.get("status") else ""

        # Calculate display fields for issues
        is_on_jira = t.get("is_on_jira", False)
        is_on_psrv = t.get("is_on_psrv", False)

        row["missing_psrv_flag"] = is_on_jira and not is_on_psrv

        fv_invalid = (t.get("fix_version_status_jira") is False) or (
            is_on_psrv and t.get("fix_version_status_psrv") is False
        )
        row["invalid_fv_flag"] = fv_invalid
        row["disabled_cr_flag"] = bool(t.get("has_disabled_cr"))

        invalid_pkgs = t.get("h3_invalid_packages_psrv")
        row["invalid_h3_pkgs_str"] = ", ".join(invalid_pkgs) if invalid_pkgs else ""

        # Build Jira link
        row["jira_url"] = _jira_ticket_url(t["ticket_id"])

        rows.append(row)

    columns = [
        {"name": "ticket_id", "label": "ID", "field": "ticket_id", "sortable": True},
        {"name": "assignee", "label": "Assignee", "field": "assignee_name", "sortable": True},
        {"name": "status", "label": "Status", "field": "status_name", "sortable": True},
        {"name": "missing_psrv", "label": "Missing PSRV", "field": "missing_psrv_flag", "sortable": True},
        {"name": "invalid_fv", "label": "Invalid FV", "field": "invalid_fv_flag", "sortable": True},
        {"name": "disabled_cr", "label": "Disabled CR", "field": "disabled_cr_flag", "sortable": True},
        {"name": "invalid_h3_pkgs", "label": "Invalid H3 Pkgs", "field": "invalid_h3_pkgs_str", "sortable": True},
        {"name": "is_ok", "label": "OK?", "field": "is_ok", "sortable": True},
    ]

    with ui.table(columns=columns, rows=rows, pagination=10).classes("w-full") as table:
        # Ticket ID as clickable Jira link
        table.add_slot(
            "body-cell-ticket_id",
            """
            <q-td :props="props">
                <a
                    :href="props.row.jira_url"
                    target="_blank"
                    class="text-primary"
                    style="text-decoration: none; font-weight: 500;"
                >
                    {{ props.value }}
                    <q-icon name="open_in_new" size="xs" class="q-ml-xs" />
                </a>
            </q-td>
            """,
        )

        # Visual indicators for boolean flags
        bool_flag_template = """
            <q-td :props="props">
                <q-icon
                    v-if="props.value"
                    name="warning"
                    color="red"
                    size="sm"
                >
                    <q-tooltip>Issue detected</q-tooltip>
                </q-icon>
                <q-icon
                    v-else
                    name="check_circle"
                    color="green"
                    size="sm"
                >
                    <q-tooltip>OK</q-tooltip>
                </q-icon>
            </q-td>
        """
        for col_name in ("missing_psrv", "invalid_fv", "disabled_cr"):
            table.add_slot(f"body-cell-{col_name}", bool_flag_template)

        # OK column with visual indicator
        table.add_slot(
            "body-cell-is_ok",
            """
            <q-td :props="props">
                <q-badge
                    :color="props.value ? 'green' : 'red'"
                    :label="props.value ? '✓ OK' : '✗ Issues'"
                />
            </q-td>
            """,
        )
