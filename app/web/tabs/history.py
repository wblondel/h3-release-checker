"""History tab definition for the web UI."""

from collections.abc import Callable

from nicegui import ui

from app.logic.services.history import HistoryService


def history_tab(  # noqa: C901, PLR0915
    execution_id: str | None = None,
    on_navigate: Callable[[str | None], None] | None = None,
) -> None:
    """Render the history tab.

    Args:
        execution_id: Optional ID to auto-load.
        on_navigate: Callback to update the browser URL on navigation.
    """
    service = HistoryService()

    # Use a mutable dict for state within the closure
    state = {"selected_id": execution_id}

    @ui.refreshable
    def render_content() -> None:  # noqa: C901, PLR0912, PLR0914, PLR0915
        with ui.column().classes("w-full max-w-7xl mx-auto items-stretch"):
            if state["selected_id"]:
                # Detail View
                execution = service.get_execution(state["selected_id"])
                if not execution:
                    ui.label("Execution not found.").classes("text-red")
                    ui.button("Back", on_click=show_list)
                    return

                with ui.row().classes("w-full items-center justify-between"):
                    ui.button("Back", on_click=show_list, icon="arrow_back")

                    report_name_label = f"Report: {execution['release_name']} ({execution['project_key']})"
                    ui.label(report_name_label).classes("text-xl font-bold")

                    status = execution["status"]
                    status_colors = {"error": "text-red", "partial": "text-orange", "success": "text-green"}
                    status_color = status_colors.get(status, "text-grey")
                    ui.label(f"Status: {status}").classes(f"font-semibold {status_color}")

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

                # --- By Assignee Table (Teams View) ---
                tickets_by_assignee = summary.get("tickets_by_assignee", {})
                tickets = summary.get("tickets_summary", [])

                # Convert dictionary format to list of rows for table
                final_assignee_rows = []
                if tickets_by_assignee:
                    for assignee_name, data in tickets_by_assignee.items():
                        missing_jira_invalid_fv = data.get("missing_jira", []) + data.get("invalid_fix_versions", [])

                        formatted_row = {
                            "assignee": assignee_name,
                            "missing_psrv": ", ".join(data.get("missing_psrv", [])),
                            "missing_jira_invalid_fv": ", ".join(missing_jira_invalid_fv),
                            "disabled_crs": ", ".join(data.get("disabled_change_requests", [])),
                            "invalid_h3_pkgs": ", ".join(data.get("invalid_h3_packages", [])),
                            "unready": ", ".join(data.get("unready", [])),
                        }

                        # Filter out empty rows if needed, OR just show all. Teams shows all usually?
                        # Let's filter to show only actionable like before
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
                    # Note: Column fields need to match the persisted keys structure slightly differently
                    # The persisted structure is the raw lists from analyze_tickets_by_assignee
                    assignee_columns = [
                        {
                            "name": "assignee",
                            "label": "Assignee",
                            "field": "assignee",
                            "sortable": True,
                        },
                        {
                            "name": "missing_psrv",
                            "label": "Missing PSRV",
                            "field": "missing_psrv",
                        },
                        {
                            "name": "missing_jira_invalid_fv",
                            "label": "Missing Jira / Invalid FV",
                            "field": "missing_jira_invalid_fv",
                        },
                        {
                            "name": "disabled_crs",
                            "label": "Disabled CRs",
                            "field": "disabled_crs",
                        },
                        {
                            "name": "invalid_h3_pkgs",
                            "label": "Invalid H3 Pkgs",
                            "field": "invalid_h3_pkgs",
                        },
                        {
                            "name": "unready",
                            "label": "Unready",
                            "field": "unready",
                        },
                    ]
                    ui.table(columns=assignee_columns, rows=final_assignee_rows, pagination=10).classes("w-full mb-8")

                ui.separator()
                # Ticket Table (simplified view)
                if tickets:
                    # Flatten data for table to avoid lambda serialization issues
                    rows = []
                    for t in tickets:
                        row = t.copy()
                        row["assignee_name"] = t["assignee"]["displayName"] if t.get("assignee") else "Unassigned"
                        row["status_name"] = t["status"]["name"] if t.get("status") else ""

                        # Calculate display fields for issues
                        is_on_jira = t.get("is_on_jira", False)
                        is_on_psrv = t.get("is_on_psrv", False)

                        # Missing PSRV
                        row["missing_psrv_str"] = "Y" if (is_on_jira and not is_on_psrv) else ""

                        # Invalid FV
                        fv_invalid = (t.get("fix_version_status_jira") is False) or (
                            is_on_psrv and t.get("fix_version_status_psrv") is False
                        )
                        row["invalid_fv_str"] = "Y" if fv_invalid else ""

                        # Disabled CR
                        row["disabled_cr_str"] = "Y" if t.get("has_disabled_cr") else ""

                        # Invalid H3 Pkgs
                        invalid_pkgs = t.get("h3_invalid_packages_psrv")
                        row["invalid_h3_pkgs_str"] = ", ".join(invalid_pkgs) if invalid_pkgs else ""

                        rows.append(row)

                    columns = [
                        {
                            "name": "ticket_id",
                            "label": "ID",
                            "field": "ticket_id",
                            "sortable": True,
                        },
                        {
                            "name": "assignee",
                            "label": "Assignee",
                            "field": "assignee_name",
                            "sortable": True,
                        },
                        {
                            "name": "status",
                            "label": "Status",
                            "field": "status_name",
                            "sortable": True,
                        },
                        {
                            "name": "missing_psrv",
                            "label": "Missing PSRV",
                            "field": "missing_psrv_str",
                            "sortable": True,
                        },
                        {
                            "name": "invalid_fv",
                            "label": "Invalid FV",
                            "field": "invalid_fv_str",
                            "sortable": True,
                        },
                        {
                            "name": "disabled_cr",
                            "label": "Disabled CR",
                            "field": "disabled_cr_str",
                            "sortable": True,
                        },
                        {
                            "name": "invalid_h3_pkgs",
                            "label": "Invalid H3 Pkgs",
                            "field": "invalid_h3_pkgs_str",
                            "sortable": True,
                        },
                        {
                            "name": "is_ok",
                            "label": "OK?",
                            "field": "is_ok",
                            "sortable": True,
                        },
                    ]
                    ui.table(columns=columns, rows=rows, pagination=10).classes("w-full")
                else:
                    ui.label("No ticket data available.")

                ui.separator()
                with ui.expansion("Execution Logs").classes("w-full"):
                    log = ui.log().classes("w-full h-64")
                    for line in execution.get("logs", []):
                        log.push(line)

            else:
                # List View
                executions = service.list_executions()

                with ui.row().classes("w-full justify-between items-center mb-4"):
                    ui.label("Execution History").classes("text-xl font-bold")
                    ui.button("Refresh", on_click=render_content.refresh, icon="refresh").props("flat color=primary")

                if not executions:
                    ui.label("No history available.")
                    return

                columns = [
                    {"name": "timestamp", "label": "Time", "field": "timestamp", "sortable": True},
                    {"name": "release", "label": "Release", "field": "release_name", "sortable": True},
                    {"name": "project", "label": "Project", "field": "project_key", "sortable": True},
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
                                @click="$parent.$emit('view', props.row)"
                            />
                        </q-td>
                        """,
                    )

                    table.on("view", lambda e: show_detail(e.args["id"]))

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
    last_file_count = [len(list(service.storage_dir.glob("*.json")))]

    def check_refresh() -> None:
        # Only refresh if we're not currently looking at a specific detail view
        if not state["selected_id"]:
            current_count = len(list(service.storage_dir.glob("*.json")))
            if current_count != last_file_count[0]:
                last_file_count[0] = current_count
                render_content.refresh()

    ui.timer(2.0, check_refresh)

    render_content()
