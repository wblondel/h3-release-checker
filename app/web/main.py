"""NiceGUI Web Application with Entra ID authentication."""

from nicegui import app, ui

from app.logic.config import config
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


def _get_user_role() -> str:
    """Get the current user's role from the session.

    Returns:
        'readwrite' if auth is disabled or user has readwrite role,
        'read' for read-only users.
    """
    if not config.services.entra.enabled:
        return "readwrite"

    auth = app.storage.user.get("auth", {})
    return auth.get("role", "read")


def _get_user_name() -> str:
    """Get the current user's display name.

    Returns:
        The user's name, or 'Developer' if auth is disabled.
    """
    if not config.services.entra.enabled:
        return "Developer"

    auth = app.storage.user.get("auth", {})
    return auth.get("name", "Unknown")


def _update_url_for_tab(tab_name: str) -> None:
    """Push the browser URL to reflect the active tab (no page reload)."""
    slug = TAB_NAME_TO_SLUG.get(tab_name, "release-check")
    ui.run_javascript(f"""
        const newUrl = '/?tab={slug}';
        window.history.replaceState(null, '', newUrl);
    """)


def _get_available_tabs(role: str) -> list[str]:
    """Return the list of tabs available for the given role.

    Args:
        role: The user's role ('readwrite' or 'read').

    Returns:
        List of tab display names.
    """
    if role == "readwrite":
        return ["Release Check", "Get Latest Release", "Tools Management", "History"]
    return ["History"]


def _setup_auth() -> None:
    """Register Entra ID auth routes, middleware, and special pages."""
    from app.logic.services import auth as auth_service  # noqa: PLC0415
    from app.web.auth_routes import login  # noqa: PLC0415
    from app.web.middleware import EntraAuthMiddleware  # noqa: PLC0415

    # /login is a plain Starlette route (just redirects to Azure, no session needed)
    app.add_route("/login", login, methods=["GET"])
    app.add_middleware(EntraAuthMiddleware)

    @ui.page("/auth/callback")
    def auth_callback_page(code: str | None = None) -> None:
        """Exchange the auth code for tokens and store user info."""
        if not code:
            ui.run_javascript("window.location.href = '/login'")
            return

        # Build redirect_uri from the current page URL to match login route
        client = ui.context.client
        base_url = str(client.request.base_url)
        redirect_uri = f"{base_url}auth/callback".rstrip("/")

        user_info = auth_service.exchange_code(code, redirect_uri)

        if user_info is None:
            ui.label("Authentication failed. Redirecting...")
            ui.run_javascript("window.location.href = '/login'")
            return

        if user_info["role"] is None:
            app.storage.user["auth"] = user_info  # Store for context, even if denied
            ui.run_javascript("window.location.href = '/access-denied'")
            return

        app.storage.user["auth"] = user_info
        ui.run_javascript("window.location.href = '/'")

    @ui.page("/logout")
    def logout_page() -> None:
        """Clear the user session and redirect to Entra ID logout."""
        app.storage.user.pop("auth", None)
        ui.label("Logging out...")

        # Redirect to Azure AD logout, then back to our /logged-out page
        client = ui.context.client
        base_url = str(client.request.base_url)
        post_logout_uri = f"{base_url}logged-out".rstrip("/")
        logout_url = auth_service.get_logout_url(post_logout_uri)
        ui.run_javascript(f"window.location.href = '{logout_url}'")

    @ui.page("/logged-out")
    def logged_out_page() -> None:
        """Display a confirmation that the user is logged out."""
        with ui.column().classes("w-full h-screen items-center justify-center"):
            ui.icon("check_circle", size="xl", color="green")
            ui.label("Logged Out").classes("text-3xl font-bold mt-4")
            ui.label("You have been successfully logged out of the application.").classes("text-lg text-grey mt-2")
            ui.label("Your session with Entra ID has been ended.").classes("text-sm text-grey")
            ui.button(
                "Log in again", on_click=lambda: ui.run_javascript("window.location.href = '/login'"), icon="login"
            ).classes("mt-4")

    @ui.page("/access-denied")
    def access_denied_page() -> None:
        with ui.column().classes("w-full h-screen items-center justify-center"):
            ui.icon("block", size="xl", color="red")
            ui.label("Access Denied").classes("text-3xl font-bold text-red mt-4")
            ui.label("Your account is not authorized to use this application.").classes("text-lg text-grey mt-2")
            ui.label("Contact your administrator to be added to an authorized group.").classes("text-sm text-grey")
            ui.button(
                "Try again",
                on_click=lambda: ui.run_javascript("window.location.href = '/logout'"),
                icon="refresh",
            ).classes("mt-4")


def _render_header(user_name: str, role: str) -> None:
    """Render the page header with user info.

    Args:
        user_name: The display name of the current user.
        role: The user's role.
    """
    with ui.row().classes("w-full items-center justify-between px-4"):
        ui.markdown("## Release Check Audit").classes("text-center flex-grow")

        with ui.row().classes("items-center gap-2"):
            ui.icon("person", size="sm")
            ui.label(user_name).classes("text-sm")
            if role == "read":
                ui.badge("Read Only", color="orange").classes("text-xs")
            if config.services.entra.enabled:
                ui.button(
                    icon="logout",
                    on_click=lambda: ui.run_javascript("window.location.href = '/logout'"),
                ).props("flat round size=sm").tooltip("Logout")


def _resolve_initial_tab(tab: str | None, available_tabs: list[str]) -> str:
    """Determine which tab to show initially.

    Args:
        tab: The tab slug from the URL, if any.
        available_tabs: The list of available tab names for this user.

    Returns:
        The tab name to display.
    """
    if tab and tab in SLUG_TO_TAB_NAME and SLUG_TO_TAB_NAME[tab] in available_tabs:
        return SLUG_TO_TAB_NAME[tab]
    if "active_tab" in app.storage.user and app.storage.user["active_tab"] in available_tabs:
        return app.storage.user["active_tab"]
    return available_tabs[0]


def run_web() -> None:
    """Run the web application server."""
    if config.services.entra.enabled:
        _setup_auth()

    @ui.page("/")
    def main_page(tab: str | None = None, id: str | None = None) -> None:  # noqa: A002
        role = _get_user_role()
        user_name = _get_user_name()
        available_tabs = _get_available_tabs(role)

        _render_header(user_name, role)

        initial_tab = _resolve_initial_tab(tab, available_tabs)
        app.storage.user["active_tab"] = initial_tab

        with ui.tabs().classes("w-full justify-center").bind_value(app.storage.user, "active_tab") as tabs:
            for tab_name in available_tabs:
                ui.tab(tab_name)

        tabs.on_value_change(lambda e: _update_url_for_tab(e.value))
        _update_url_for_tab(initial_tab)

        with ui.tab_panels(tabs, value=initial_tab).classes("w-full"):
            if "Release Check" in available_tabs:
                with ui.tab_panel("Release Check"):
                    release_check_tab()

            if "Get Latest Release" in available_tabs:
                with ui.tab_panel("Get Latest Release"):
                    get_latest_release_tab()

            if "Tools Management" in available_tabs:
                with ui.tab_panel("Tools Management"):
                    tools_management_tab()

            with ui.tab_panel("History"):
                history_tab(
                    execution_id=id if tab == "history" else None,
                    on_navigate=_history_navigate,
                    role=role,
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
