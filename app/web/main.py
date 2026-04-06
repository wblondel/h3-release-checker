"""NiceGUI Web Application."""

from nicegui import app, ui

from app.web.tabs.history import history_tab
from app.web.tabs.latest_release import get_latest_release_tab
from app.web.tabs.release_check import release_check_tab
from app.web.tabs.tools_management import tools_management_tab

# Mapping from display tab name to URL-safe slug
TAB_NAME_TO_SLUG: dict[str, str] = {
    "Release Check": "release-check",
    "Get Latest Release": "latest-release",
    "Tools Management": "tools-management",
    "History": "history",
}

SLUG_TO_TAB_NAME: dict[str, str] = {v: k for k, v in TAB_NAME_TO_SLUG.items()}


def _update_url_for_tab(tab_name: str) -> None:
    """Push the browser URL to reflect the active tab (no page reload)."""
    slug = TAB_NAME_TO_SLUG.get(tab_name, "release-check")
    ui.run_javascript(f"""
        const newUrl = '/?tab={slug}';
        window.history.replaceState(null, '', newUrl);
    """)


def run_web() -> None:
    """Run the web application server."""

    @ui.page("/")
    def main_page(tab: str | None = None, id: str | None = None) -> None:  # noqa: A002
        ui.markdown("## Release Check Audit").classes("w-full text-center")

        # Resolve initial tab from URL query params
        if tab and tab in SLUG_TO_TAB_NAME:
            initial_tab = SLUG_TO_TAB_NAME[tab]
        elif "active_tab" in app.storage.user:
            initial_tab = app.storage.user["active_tab"]
        else:
            initial_tab = "Release Check"

        app.storage.user["active_tab"] = initial_tab

        with ui.tabs().classes("w-full justify-center").bind_value(app.storage.user, "active_tab") as tabs:
            ui.tab("Release Check")
            ui.tab("Get Latest Release")
            ui.tab("Tools Management")
            ui.tab("History")

        # Sync URL when the user switches tabs
        tabs.on_value_change(lambda e: _update_url_for_tab(e.value))

        # Set initial URL to match the resolved tab (without adding a history entry)
        _update_url_for_tab(initial_tab)

        with ui.tab_panels(tabs, value=initial_tab).classes("w-full"):
            with ui.tab_panel("Release Check"):
                release_check_tab()

            with ui.tab_panel("Get Latest Release"):
                get_latest_release_tab()

            with ui.tab_panel("Tools Management"):
                tools_management_tab()

            with ui.tab_panel("History"):
                history_tab(
                    execution_id=id if tab == "history" else None,
                    on_navigate=_history_navigate,
                )

    ui.run(title="Release Check", port=8080, reload=False, storage_secret="secret-key")  # noqa: S106


def _history_navigate(execution_id: str | None) -> None:
    """Update the browser URL when navigating within the history tab."""
    if execution_id:
        ui.run_javascript(f"""
            const newUrl = '/?tab=history&id={execution_id}';
            window.history.pushState(null, '', newUrl);
        """)
    else:
        ui.run_javascript("""
            const newUrl = '/?tab=history';
            window.history.replaceState(null, '', newUrl);
        """)


if __name__ in {"__main__", "__mp_main__"}:
    run_web()
