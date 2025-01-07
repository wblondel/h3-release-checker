import platform

import click
import re

from click import ClickException
from jira import JIRAError
from ...core.config import config
import subprocess
import textwrap
from prettytable import PrettyTable
from ...core.services.jira_service import get_jira_service


@click.command()
@click.option('--project-key', '-p', prompt=True, default='ET', help="Project key")
@click.option('--release-prefix', '-r', prompt=True, default='H3', help="Release prefix")
@click.option('--release', prompt=True, default='', help="Release to check. If none is provided, the latest will be determined automatically.")
def check(project_key, release_prefix, release):
    """Check release."""
    jira = get_jira_service(
        server_url=config.services.jira.base_url,
        username=config.services.jira.email,
        password=config.services.jira.api_key,
    )

    click.echo(f"\n[PROJECT] {project_key}")

    if not release:
        try:
            next_release = jira.get_next_release(
                project_key=project_key,
                starts_with=release_prefix,
            )
        except JIRAError as e:
            raise ClickException(e.text)
    else:
        next_release = jira.client.get_project_version_by_name(
            project=project_key,
            version_name=f"{release_prefix}-{release}"
        )

    red = "\033[0;31;40m"  # RED
    green = "\033[0;32;40m"  # GREEN
    reset = "\033[0m"  # Reset

    release_date = getattr(next_release, 'releaseDate', 'No release date')
    release_status = green + "Released" + reset if next_release.released else red + "Unreleased" + reset

    click.echo(f"[VERSION] Name: {next_release.name} | {release_status} | Release Date: {release_date}")

    # Search for issues in the specified version
    issues = jira.get_issues_in_release(
        project_key=project_key,
        release=next_release,
    )

    click.echo(f"[TICKETS] [JIRA] Found {len(issues)} tickets on Jira.")
    tickets_from_jira = [issue.key for issue in issues]
    click.echo(f"[TICKETS] [JIRA] " + ', '.join(tickets_from_jira))

    match release_prefix:
        case "H3":
            distribution = "HMM"
        case _:
            print("Distribution not found.")
            exit(1)

    # Get tickets for given release from PSRV
    system = platform.system().lower()
    if system == "windows":
        java_exec = "java.exe"
    else:
        java_exec = "java"

    java_path = config.filesystem.path / 'bin' / 'zulu' / 'bin' / java_exec
    psrv_cli_path = config.filesystem.path / 'bin' / 'psrv' / 'psrv-cli.jar'

    result = subprocess.run(
        [
            java_path,
            "-jar",
            psrv_cli_path,
            "distribution",
            "listTickets",
            distribution,
            next_release.name[len(release_prefix)+1:]
        ],
        capture_output=True,
        text=True,
    )
    try:
        result.check_returncode()
    except subprocess.CalledProcessError as r:
        click.echo(r, err=True)
        #raise ClickException(f"{r.stderr}")

    clean_output = result.stdout.strip()

    if clean_output:
        tickets_from_psrv = clean_output.split(' ')
        click.echo(f"[TICKETS] [PSRV] {', '.join(tickets_from_psrv)}\n")
    else:
        tickets_from_psrv = []
        click.echo("[TICKETS] [PSRV] Did not return any tickets.\n")

    tickets_in_psrv_not_in_jira = list(set(tickets_from_psrv) - set(tickets_from_jira))
    click.echo(f"[TICKETS] [ONLY IN PSRV] {', '.join(tickets_in_psrv_not_in_jira)}")
    tickets_in_jira_not_in_psrv = list(set(tickets_from_jira) - set(tickets_from_psrv))
    click.echo(f"[TICKETS] [ONLY IN JIRA] {', '.join(tickets_in_jira_not_in_psrv)}\n")

    table = PrettyTable()
    table.field_names = [
        "ID",
        "Title",
        "Assignee",
        "Reporter",
        "Status",
        "PO",
        "QC Assignee",
        "Code Reviewer",
        "Fix versions",
        "H3 Build",
        'H3 Package(s)',
        'Is on PSRV?'
    ]

    for issue in issues:
        # Track not yet done tickets
        # Ready for delivery = 10113
        # Delivered = 10114
        # Officially released = 10701
        if issue.fields.status.id not in ["10113", "10114", "10701"]:
            status = red + issue.fields.status.name + reset
        else:
            status = green + issue.fields.status.name + reset

        if issue.key in tickets_from_psrv:
            is_in_psrv = green + "YES" + reset
        else:
            is_in_psrv = red + "NO" + reset

        table.add_row([
            issue.key,
            textwrap.shorten(issue.fields.summary, width=35),
            issue.fields.assignee.displayName.split(' ')[-1],
            issue.fields.reporter.displayName.split(' ')[-1],
            status,
            issue.fields.customfield_10800.displayName.split(' ')[-1] if issue.fields.customfield_10800 else '',
            issue.fields.customfield_10306.displayName.split(' ')[-1] if issue.fields.customfield_10306 else '',
            issue.fields.customfield_10903.displayName.split(' ')[-1] if issue.fields.customfield_10903 else '',
            ', '.join([v.name for v in issue.fields.fixVersions]),
            issue.fields.customfield_11439 if issue.fields.customfield_11439 else '',
            ', '.join(issue.fields.customfield_11303) if issue.fields.customfield_11303 else '',
            is_in_psrv,
        ])

    click.echo(table.get_string(sortby="Status"))