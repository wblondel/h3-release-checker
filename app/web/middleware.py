"""Authentication middleware for the NiceGUI web application."""

from nicegui import app
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import RedirectResponse, Response

# Paths that don't require authentication
PUBLIC_PATHS = {"/login", "/auth/callback", "/logout", "/logged-out", "/access-denied"}

# Prefixes that don't require authentication (NiceGUI internal routes)
PUBLIC_PREFIXES = ("/_nicegui/", "/static/")


class EntraAuthMiddleware(BaseHTTPMiddleware):
    """Middleware that enforces Entra ID authentication on all pages.

    Checks for auth data in the NiceGUI user session. If not found,
    redirects to the login page. Public paths (login, callback, static assets)
    are always allowed through.
    """

    async def dispatch(self, request: Request, call_next: object) -> Response:  # noqa: PLR6301
        """Process an incoming request through the auth check.

        Args:
            request: The incoming HTTP request.
            call_next: The next middleware/handler in the chain.

        Returns:
            The response from the next handler, or a redirect to /login.
        """
        path = request.url.path

        # Allow public paths through without auth
        if path in PUBLIC_PATHS or any(path.startswith(p) for p in PUBLIC_PREFIXES):
            return await call_next(request)

        # Check for auth in the NiceGUI user storage
        auth = app.storage.user.get("auth")
        if not auth:
            return RedirectResponse("/login")

        return await call_next(request)
