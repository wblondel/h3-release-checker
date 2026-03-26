from enum import Enum


class JiraCustomField(str, Enum):
    QC_ASSIGNEE = 'customfield_10306'
    PRODUCT_OWNER = 'customfield_10800'
    CODE_REVIEWER = 'customfield_10903'
    H3_PACKAGES = 'customfield_11303'
    H3_BUILD = 'customfield_11439'
