"""Mock Services for Demo Mode."""

import asyncio
import time
from typing import Any

from jira import Issue
from jira.resources import Version


class MockObj:
    """Generic object for mocking Jira responses that use dot notation."""

    def __init__(self, **kwargs) -> None:
        for k, v in kwargs.items():
            setattr(self, k, v)


class MockUser:
    """Mock Jira User used in assignees/reporters for Demo Mode."""

    def __init__(self, display_name: str, email_address: str) -> None:
        self.displayName = display_name
        self.emailAddress = email_address
        self.key = email_address.split("@", maxsplit=1)[0] if email_address else None

    def __hash__(self):
        return hash(self.emailAddress)

    def __eq__(self, other):
        return getattr(other, "emailAddress", None) == self.emailAddress


class MockLdapService:
    """Mock LDAP service for mapping standard emails without network hit."""

    def __init__(self, *args, **kwargs) -> None:
        pass

    def get_users_by_email(self, email_to_search: str) -> list[dict[str, Any]]:
        if "@" in email_to_search:
            username = email_to_search.split("@", maxsplit=1)[0]
            # Fake a successful LDAP response yielding a pseudo UPN
            return [
                {
                    "userPrincipalName": f"{username}@demo.local",
                    "mail": email_to_search,
                    "proxyAddresses": [],
                },
            ]
        return []


class MockLuccaCalendar:
    """Mock Lucca Calendar to bypass API calls."""

    def __init__(self, *args, **kwargs) -> None:
        pass

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        pass

    def retrieve_between(self, *args, **kwargs):
        # Simulate nobody being absent during the demo
        return []


class MockJiraService:
    """Mock Jira Service providing dummy Version and Issues."""

    def __init__(self, *args, **kwargs) -> None:
        # To avoid actual jira imports for the constructor, we use late imports if needed.
        pass

    def get_next_release(self, project_key: str, starts_with: str | None = None):
        # We pass dummy options/session for init
        v = Version(None, None)
        v.name = f"{starts_with}-2026.1"
        v.released = False
        v.releaseDate = "2026-03-30"
        v.id = "12345"
        v.startDate = "2026-03-20"
        return v

    def get_issues_in_release(self, project_key: str, release, *, exclude_internal: bool = False):
        class MockUser:
            def __init__(self, display_name: str, email_address: str) -> None:
                self.displayName = display_name
                self.emailAddress = email_address
                self.key = email_address.split("@", maxsplit=1)[0] if email_address else None

            def __hash__(self):
                return hash(self.emailAddress)

            def __eq__(self, other):
                return getattr(other, "emailAddress", None) == self.emailAddress

        def create_mock_issue(
            key: str,
            summary: str,
            status_name: str,
            status_key: str,
            assignee_name: str,
            assignee_email: str,
        ):
            issue = Issue(None, None)
            issue.key = key

            fields = MockObj(
                summary=summary,
                status=MockObj(
                    name=status_name,
                    statusCategory=MockObj(key=status_key),
                ),
                assignee=MockUser(assignee_name, assignee_email) if assignee_name else None,
                reporter=MockUser("System", ""),
                fixVersions=[MockObj(name=release.name)],
            )
            issue.fields = fields
            return issue

        # We return a mix of Done and In Progress (unready) to show warnings
        return [
            create_mock_issue(
                "ET-1001",
                "Update database auth",
                "Done",
                "done",
                "John Doe",
                "jdoe@hsoftware.com",
            ),
            create_mock_issue(
                "ET-1002",
                "Fix UI Bug",
                "In Progress",
                "indeterminate",
                "Jane Smith",
                "jsmith@hsoftware.com",
            ),
            create_mock_issue(
                "ET-1003",
                "Security Patch",
                "Done",
                "done",
                "John Doe",
                "jdoe@hsoftware.com",
            ),
            create_mock_issue(
                "ET-1004",
                "Refactor Backend",
                "Done",
                "done",
                "Jane Smith",
                "jsmith@hsoftware.com",
            ),
        ]

    def get_issue(self, issue_key: str):
        issue = Issue(None, None)
        issue.key = issue_key
        issue.fields = MockObj(
            summary="Mock Issue added for Discrepancy",
            status=MockObj(
                name="Done",
                statusCategory=MockObj(key="done"),
            ),
            assignee=MockUser("Demo User", "demo@hsoftware.com"),
            reporter=MockUser("System", ""),
            fixVersions=[],
        )
        return issue

    def get_image_data_for_project(self, project_key: str) -> bytes | None:
        # Return an empty GIF avatar base64
        return (
            b"GIF89a\x01\x00\x01\x00\x00\x00\x00!\xf9\x04\x01\x00\x00\x00"
            b"\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"
        )


class MockPsrvService:
    """Mock PSRV service that mimics network delays."""

    @classmethod
    def from_config(cls):
        return cls()

    def start(self) -> None:
        time.sleep(0.5)

    async def wait_for_health(self, logger=None, *args, **kwargs) -> bool:
        await asyncio.sleep(0.5)
        return True

    async def is_healthy(self) -> bool:
        return True

    @classmethod
    def stop(cls, instance=None) -> None:
        pass

    async def login(self):
        class MockSession:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                pass

        return MockSession()

    async def reset_repo(self, session) -> None:
        await asyncio.sleep(0.4)

    async def pull_repo(self, session) -> None:
        await asyncio.sleep(0.4)

    async def push_repo(self, session) -> None:
        await asyncio.sleep(0.4)

    async def sync_tickets(self, session, distribution, release_name) -> None:
        await asyncio.sleep(1)

    async def get_release_info(self, session, distribution, release_name):
        await asyncio.sleep(0.3)
        return {
            # ET-1001, 1003 are common. ET-1009 is only in PSRV (will show missing Jira warning).
            # Missing ET-1002 and ET-1004 (will show missing PSRV warning).
            "ticketIds": ["ET-1001", "ET-1003", "ET-1009"],
            "tickets": [
                {"id": "ET-1001", "fixVersion": [release_name], "packages": ["com.hsoftware.demo.pkg1"]},
                {"id": "ET-1003", "fixVersion": [release_name], "packages": []},
                {"id": "ET-1009", "fixVersion": [release_name], "packages": []},
            ],
            "packageRules": [{"packageId": "com.hsoftware.demo.pkg1", "version": "1.0.0"}],
            "changeRequests": [
                {"disabled": True, "note": "Old dummy CR", "ticketIds": ["ET-1001"]},
            ],
        }

    async def create_dummy_cr(self, session, distribution, release_name):
        await asyncio.sleep(0.3)
        return {"url": "/mocked/cr", "packageRules": [{"packageId": "com.hsoftware.demo.pkg1", "version": "1.0.0"}]}

    async def get_repo_info(self, session):
        await asyncio.sleep(0.3)
        return {
            "packages": [
                {
                    "id": "com.hsoftware.demo.pkg1",
                    "latestVersion": "1.0.5",
                    "versions": ["1.0.5", "1.0.4", "1.0.0"],
                },
            ],
        }

    def find_outdated_packages(self, dummy_cr, psrv_repo):
        # find_outdated_packages is staticmethod and sync in psrv.py !
        return [
            {
                "packageId": "com.hsoftware.demo.pkg1",
                "version": "1.0.0",
                "latestVersion": "1.0.5",
                "penultimateVersion": "1.0.4",
            },
        ]

    async def delete_cr(self, session, cr_url) -> None:
        await asyncio.sleep(0.3)

    @property
    def pid(self) -> int:
        return 99999
