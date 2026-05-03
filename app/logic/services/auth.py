"""Authentication service using Microsoft Entra ID (Azure AD) via MSAL."""

from typing import Any

import msal

from app.logic.config import config


def _get_msal_app() -> msal.ConfidentialClientApplication:
    """Create and return an MSAL confidential client application.

    Returns:
        An MSAL ConfidentialClientApplication instance.
    """
    entra = config.services.entra
    authority = f"https://login.microsoftonline.com/{entra.tenant_id}"

    return msal.ConfidentialClientApplication(
        client_id=entra.client_id,
        client_credential=entra.client_secret,
        authority=authority,
    )


def get_auth_url(redirect_uri: str) -> str:
    """Generate the Entra ID authorization URL for the login flow.

    Args:
        redirect_uri: The callback URL to redirect to after authentication.

    Returns:
        The authorization URL to redirect the user to.
    """
    app = _get_msal_app()
    return app.get_authorization_request_url(
        scopes=["User.Read"],
        redirect_uri=redirect_uri,
    )


def get_logout_url(post_logout_redirect_uri: str) -> str:
    """Generate the Entra ID logout URL.

    Args:
        post_logout_redirect_uri: The URL to redirect to after logout.

    Returns:
        The logout URL.
    """
    entra = config.services.entra
    return (
        f"https://login.microsoftonline.com/{entra.tenant_id}/oauth2/v2.0/logout"
        f"?post_logout_redirect_uri={post_logout_redirect_uri}"
    )


def exchange_code(code: str, redirect_uri: str) -> dict[str, Any] | None:
    """Exchange an authorization code for tokens and extract user info.

    Args:
        code: The authorization code from the Entra ID callback.
        redirect_uri: The callback URL (must match the one used for login).

    Returns:
        Dictionary with user info (name, email, groups, role) or None on failure.
    """
    app = _get_msal_app()
    result = app.acquire_token_by_authorization_code(
        code=code,
        scopes=["User.Read"],
        redirect_uri=redirect_uri,
    )

    if "error" in result:
        return None

    # Extract user info from the ID token claims
    claims = result.get("id_token_claims", {})
    groups = claims.get("groups", [])

    role = extract_role(groups)

    return {
        "name": claims.get("name", "Unknown"),
        "email": claims.get("preferred_username", ""),
        "groups": groups,
        "role": role,
    }


def extract_role(groups: list[str]) -> str | None:
    """Map Entra ID group IDs to an application role.

    ReadWrite takes precedence over Read if the user is in both groups.

    Args:
        groups: List of group Object IDs from the ID token.

    Returns:
        'readwrite', 'read', or None if the user has no matching group.
    """
    entra = config.services.entra

    if entra.readwrite_group_id in groups:
        return "readwrite"
    if entra.read_group_id in groups:
        return "read"
    return None
