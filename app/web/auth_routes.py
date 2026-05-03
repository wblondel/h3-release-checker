"""Authentication routes for the Entra ID OAuth2 flow."""

from starlette.requests import Request
from starlette.responses import RedirectResponse

from app.logic.services import auth as auth_service


def _build_redirect_uri(request: Request) -> str:
    """Build the OAuth2 redirect URI from the incoming request.

    Args:
        request: The incoming HTTP request.

    Returns:
        The full callback URL (e.g. http://localhost:8080/auth/callback).
    """
    return f"{request.base_url}auth/callback".rstrip("/")


def login(request: Request) -> RedirectResponse:
    """Redirect the user to the Entra ID login page.

    Args:
        request: The incoming HTTP request.

    Returns:
        A redirect response to the Entra ID authorization URL.
    """
    redirect_uri = _build_redirect_uri(request)
    auth_url = auth_service.get_auth_url(redirect_uri)
    return RedirectResponse(auth_url)
