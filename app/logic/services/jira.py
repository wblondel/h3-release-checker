"""Jira Service Class."""
import re
from functools import lru_cache
from typing import Any

from jira import Issue
from jira.client import ResultList
from jira.resources import Version

from app.logic.clients.jira_client import JiraClient
from app.logic.config import config
from app.logic.enums.jira_custom_field import JiraCustomField
from app.logic.exceptions import JiraServiceError


class JiraService:
    """Service for interacting with Jira."""

    def __init__(
            self,
            server_url: str,
            auth_token: str | None = None,
            username: str | None = None,
            password: str | None = None,
            options: dict[str, Any] | None = None,
    ):
        """Initialize Jira service."""
        self.client = JiraClient(server_url, auth_token, username, password, options)

    def get_issue(self, issue_key: str) -> Issue:
        """Get issue details by key."""
        return self.client.get_issue(issue_key)

    def get_releases(
            self,
            project_key: str,
            starts_with: str | None = None,
            *,
            include_archived: bool = True,
            include_released: bool = True,
            include_unreleased: bool = True,
            must_have_release_date: bool = True,

    ) -> list[Version]:
        """Retrieve a list of filtered project release versions."""
        all_releases = self.client.get_project_versions(project_key)

        filtered_results = []

        for v in all_releases:
            if v.archived and not include_archived:
                continue
            if v.released and not include_released:
                continue
            if not v.released and not include_unreleased:
                continue
            if must_have_release_date and not hasattr(v, "releaseDate"):
                continue
            if starts_with is not None and not _matches_format(v.name, starts_with):
                continue
            filtered_results.append(v)

        return filtered_results

    def get_next_release(
            self,
            project_key: str,
            starts_with: str | None = None,
    ) -> Version | None:
        """Retrieve the next release that matches the given criteria."""
        releases = self.get_releases(
            project_key=project_key,
            starts_with=starts_with,
            include_archived=False,
            include_released=False,
            include_unreleased=True,
            must_have_release_date=True,
        )

        if len(releases) == 0:
            return None

        sorted_releases = sorted(releases, key=lambda v: getattr(v, "releaseDate", ""))
        return sorted_releases[0]

    def get_issues_in_release(
            self,
            project_key: str,
            release: str | Version,
            *,
            exclude_internal: bool = False,
    ) -> ResultList[Issue]:
        """Fetch all issues in a given release for a specified project."""
        if isinstance(release, str):
            release_name = release
        elif isinstance(release, Version):
            release_name = release.name
        else:
            msg = f"Invalid release type: {type(release)}"
            raise JiraServiceError(msg)

        jql_query = f'project = {project_key} AND fixVersion = "{release_name}"'

        if exclude_internal:
            # Internal: 11 528
            jql_query += f" AND cf[{JiraCustomField.RELEASE_NOTE_TAGS.split('_')[1]}] not in (11528)"

        return self.client.search_issues(jql=jql_query)

    def get_image_data_for_project(
            self,
            project_key: str,
    ) -> bytes | None:
        """Retrieve the image data for a specific project."""
        return self.client.get_project_avatar(project_key)


@lru_cache
def get_jira_service(
        server_url: str,
        auth_token: str | None = None,
        username: str | None = None,
        password: str | None = None,
        options: dict[str, Any] | None = None,
) -> JiraService:
    """Get or create a cached Jira service instance."""
    if getattr(config.services, "demo_mode", False):
        from app.logic.services.mock_services import MockJiraService
        return MockJiraService()
    return JiraService(server_url, auth_token, username, password, options)


def _matches_format(s: str, prefix: str) -> bool:
    """Determine if a string starts with the prefix string and follows a specific pattern."""
    pattern = rf"^{prefix}-\d{{4}}\.(\d|[1-9]\d)$"
    return bool(re.match(pattern, s))
