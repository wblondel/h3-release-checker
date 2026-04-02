"""Jira Client Wrapper."""
from http import HTTPStatus
from typing import Any

import requests
from app.logic.exceptions import JiraServiceError
from jira import JIRA, Issue
from jira.client import ResultList
from jira.exceptions import JIRAError
from jira.resources import Version


class JiraClient:
    """Generic wrapper for the Jira Python library."""

    def __init__(
        self,
        server_url: str,
        auth_token: str | None = None,
        username: str | None = None,
        password: str | None = None,
        options: dict[str, Any] | None = None,
        timeout: int = 10,
        max_retries: int = 2,
    ):
        """Initialize Jira client.

        Args:
            server_url: Jira server URL
            auth_token: Personal access token
            username: Basic auth username
            password: Basic auth password
            options: Jira client options
            timeout: Request timeout in seconds
            max_retries: Number of automatic retries on connection failures
        """
        try:
            if auth_token:
                self.client = JIRA(
                    server=server_url,
                    token_auth=auth_token,
                    timeout=timeout,
                    max_retries=max_retries,
                )
            elif username and password:
                self.client = JIRA(
                    server=server_url,
                    basic_auth=(username, password),
                    timeout=timeout,
                    max_retries=max_retries,
                )
            else:
                msg = "Either auth_token or username/password must be provided"
                raise ValueError(msg)

        except JIRAError as e:
            if e.status_code == HTTPStatus.UNAUTHORIZED:
                msg = "Authentication failed. Please check your credentials."
                raise JiraServiceError(msg) from e

            msg = f"Failed to connect to Jira: {e!s}"
            raise JiraServiceError(msg) from e
        except requests.exceptions.RequestException as e:
            msg = f"Network error connecting to Jira: {e!s}"
            raise JiraServiceError(msg) from e

    def get_issue(self, issue_key: str) -> Issue:
        """Get issue by key."""
        try:
            return self.client.issue(issue_key)
        except JIRAError as e:
            if e.status_code == HTTPStatus.NOT_FOUND:
                msg = f"Issue {issue_key} not found"
                raise JiraServiceError(msg) from e

            msg = f"Error fetching issue: {e!s}"
            raise JiraServiceError(msg) from e

    def search_issues(self, jql: str, max_results: int | bool = False) -> ResultList[Issue]:
        """Search issues using JQL."""
        return self.client.search_issues(jql_str=jql, maxResults=max_results)

    def get_project_versions(self, project_key: str) -> list[Version]:
        """Get all versions for a project."""
        return self.client.project_versions(project_key)

    def get_project_version_by_name(self, project_key: str, version_name: str) -> Version | None:
        """Get a specific project version by name."""
        return self.client.get_project_version_by_name(project=project_key, version_name=version_name)

    def get_project_avatar(self, project_key: str) -> bytes | None:
        """Get 48x48 project avatar data."""
        project = self.client.project(project_key)
        avatar_urls = project.avatarUrls

        if not avatar_urls:
            return None

        url = getattr(avatar_urls, "48x48")
        if not url:
            return None
            
        return self.client._session.get(url).content
