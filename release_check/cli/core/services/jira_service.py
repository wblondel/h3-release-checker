"""Jira Service Class."""
import re
from functools import lru_cache
from http import HTTPStatus
from typing import Any

import click
from click import ClickException
from jira import JIRA, Issue
from jira.client import ResultList
from jira.exceptions import JIRAError
from jira.resources import Version


class JiraService:
    """Service for interacting with Jira."""

    def __init__(
            self,
            server_url: str,
            auth_token: str | None = None,
            username: str | None = None,
            password: str | None = None,
            options: dict[str, Any] | None = None,
    ) -> None:
        """Initialize Jira service with either token or username/password authentication.

        Args:
            server_url: Jira server URL
            auth_token: Personal access token for authentication
            username: Username for basic authentication
            password: Password for basic authentication
            options: Specify the server and properties this Jira client will use

        Raises:
            ValueError: If neither token nor username/password are provided.
            ClickException: For Jira authentication or connection errors.
        """
        try:
            if auth_token:
                self.client = JIRA(
                    server=server_url,
                    token_auth=auth_token,
                    options=options,
                )
            elif username and password:
                self.client = JIRA(
                    server=server_url,
                    basic_auth=(username, password),
                    options=options,
                )
            else:
                msg = "Either auth_token or username/password must be provided"
                raise ValueError(msg)

        except JIRAError as e:
            if e.status_code == HTTPStatus.UNAUTHORIZED:
                msg = "Authentication failed. Please check your credentials."
                raise click.ClickException(msg) from e

            msg = f"Failed to connect to Jira: {e!s}"
            raise click.ClickException(msg) from e

    def get_issue(self, issue_key: str) -> Issue:
        """Get issue details by key.

        Args:
            issue_key: The Jira issue key (e.g., 'PROJ-123')

        Returns:
            Issue

        Raises:
            ClickException: If the issue does not exist or fetching fails.
        """
        try:
            return self.client.issue(issue_key)
        except JIRAError as e:
            if e.status_code == HTTPStatus.NOT_FOUND:
                msg = f"Issue {issue_key} not found"
                raise click.ClickException(msg) from e

            msg = f"Error fetching issue: {e!s}"
            raise click.ClickException(msg) from e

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
        """Retrieve a list of filtered project release versions based on given criteria.

        This function fetches all release versions for the specified project and filters
        them based on whether they are archived, released, unreleased, have a release date,
        or start with a specific string.

        The resulting list of versions will match the criteria specified by the parameters.

        Args:
            project_key: The key identifying the project for which to fetch release versions.
            include_archived: If True, include archived versions in the result; otherwise, exclude them.
            include_released: If True, include released versions in the result; otherwise, exclude them.
            include_unreleased: If True, include unreleased versions in the result; otherwise, exclude them.
            must_have_release_date: If True, include only versions that have a release date; otherwise, include all.
            starts_with: A string that, if provided, filters versions to include only those whose names
                start with this value.

        Returns:
            list[Version]: A list of project release versions matching the specified filtering criteria.
        """
        all_releases = self.client.project_versions(project_key)

        filtered_results = []

        for v in all_releases:
            # Archived release
            if v.archived and not include_archived:
                continue

            # Released release
            if v.released and not include_released:
                continue

            # Unreleased release
            if not v.released and not include_unreleased:
                continue

            # Missing release date
            if must_have_release_date and not hasattr(v, "releaseDate"):
                continue

            # Name pattern mismatch
            if starts_with is not None and not _matches_format(v.name, starts_with):
                continue

            filtered_results.append(v)

        return filtered_results

    def get_next_release(
            self,
            project_key: str,
            starts_with: str | None = None,
    ) -> Version | None:
        """Retrieve the next release that matches the given criteria from a list of releases for a specific project.

        This function filters releases based on specified criteria and then selects
        the first release according to the release date.

        Args:
            project_key (str): The unique key of the project for which releases are being queried.
            starts_with (str | None): An optional string prefix to filter releases
                                         that start with the provided value.

        Returns:
            Version | None: The next release matching the specified criteria,
                                or None if no suitable release is found.
        """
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
        """Fetch all issues in a given release for a specified project.

        This method returns issues associated with a specific release in a project,
        using JQL (Jira Query Language).
        The release can be provided either as a string or a Version object.
        Issues are retrieved using the Jira client's search functionality.

        Args:
            project_key (str): The identifier for the project in Jira.
            release (str | Version): The release identifier.
                    Can be a string representing the name of the release or an instance of the Version class.
            exclude_internal (bool): If True, exclude issues with a Release Note Tags of "Internal" from the result.

        Returns:
            list: A list of issues associated with the specified release.

        Raises:
            ClickException: If the provided release is neither a string nor an instance
                of the Version class.
        """
        if isinstance(release, str):
            release_name = release
        elif isinstance(release, Version):
            release_name = release.name
        else:
            msg = f"Invalid release type: {type(release)}"
            raise ClickException(msg)

        jql_query = f'project = {project_key} AND fixVersion = "{release_name}"'

        if exclude_internal:
            # custom field number = 11 425
            # Internal: 11 528
            # Behavior Change: 11 529
            # Configuration Change: 11 530
            # Client: 11 531
            # Public: 11 571
            # Action required: 11 707

            jql_query += " AND cf[11425] not in (11528)"

        issues: ResultList[Issue] = self.client.search_issues(jql_str=jql_query, maxResults=False)

        return issues

    def get_image_url_for_project(
            self,
            project_key: str,
    ) -> str | None:
        """Retrieve the URL of a 48x48 pixel avatar image for a given project.

        This function queries the project based on the specified project key and
        attempts to extract the URL for an avatar image sized at 48x48 pixels from
        the project's avatar URLs.

        If no avatar URLs are available, it returns None.

        Args:
            project_key (str): The key identifier of the project for which the
                avatar URL is to be retrieved.

        Returns:
            str | None: The URL string of the 48x48 pixel avatar image if available,
                or None if no avatar URL exists for the specified project.
        """
        project = self.client.project(project_key)
        avatar_urls = project.avatarUrls

        if not avatar_urls:
            return None

        return getattr(avatar_urls, "48x48")

    def get_image_data_for_project(
            self,
            project_key: str,
    ) -> bytes | None:
        """Retrieve the image data for a specific project based on the provided project key.

        This method fetches the URL associated with the project key using
        `get_image_url_for_project`.
        If a valid URL is returned, it proceeds to retrieve the image data
        through an HTTP GET request.
        If no URL is retrieved, the method returns `None`.

        Args:
            project_key: A unique identifier for the project used to retrieve
                the image data.

        Returns:
            bytes: The binary image data retrieved from the specified URL if a
                valid URL is found.
            None: Returned when there is no URL associated with the given
                project key.
        """
        url = self.get_image_url_for_project(project_key)

        if url is None:
            return None

        return self.client._session.get(url).content  # noqa: SLF001


@lru_cache
def get_jira_service(
        server_url: str,
        auth_token: str | None = None,
        username: str | None = None,
        password: str | None = None,
        options: dict[str, Any] | None = None,
) -> JiraService:
    """Get or create a cached Jira service instance.

    Args:
        server_url (str): Jira server URL
        auth_token (str | None): Personal access token for authentication
        username (str | None): Username for basic authentication
        password (str | None): Password for basic authentication
        options (dict[str, Any] | None): Specify the server and properties this Jira client will use

    Returns:
        JiraService: Jira service instance
    """
    return JiraService(server_url, auth_token, username, password, options)


def _matches_format(s: str, prefix: str) -> bool:
    """Determine if a string starts with the prefix string and follows a specific pattern.

    Args:
        s (str): String to check
        prefix (str): String prefix

    Returns:
        bool: Whether the string starts with the prefix and follows the specific pattern
    """
    pattern = rf"^{prefix}-\d{{4}}\.(\d|[1-9]\d)$"

    return bool(re.match(pattern, s))
