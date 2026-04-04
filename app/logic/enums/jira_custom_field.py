"""Jira custom field enumeration module."""

from enum import StrEnum


class JiraCustomField(StrEnum):
    """Enumeration of Jira custom field IDs."""

    QC_ASSIGNEE = "customfield_10306"
    PRODUCT_OWNER = "customfield_10800"
    CODE_REVIEWER = "customfield_10903"
    H3_PACKAGES = "customfield_11303"
    H3_BUILD = "customfield_11439"
    RELEASE_NOTE_TAGS = "customfield_11425"
