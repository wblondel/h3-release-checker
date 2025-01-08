import json
import platform
from pprint import pprint

import click

from click import ClickException
from jira import JIRAError
from ...core.config import config
import subprocess
from prettytable import PrettyTable
from ...core.services.jira_service import get_jira_service
import os

def _configure_psrv_cli_profile():
    system = platform.system().lower()
    if system == "windows":
        java_exec = "java.exe"
    else:
        java_exec = "java"

    java_path = config.filesystem.path / 'bin' / 'zulu' / 'bin' / java_exec
    psrv_cli_path = config.filesystem.path / 'bin' / 'psrv' / 'psrv-cli.jar'

    env = os.environ.copy()
    horizon_home = config.filesystem.path / 'data' / 'psrv'
    horizon_home.mkdir(parents=True, exist_ok=True)
    env['HORIZON_HOME'] = str(horizon_home.resolve())

    r1 = subprocess.run(
        [
            java_path,
            "-jar", psrv_cli_path,
            "-profile", "H3-Releases-Auto-Follow-Up",
            "config", "host",
            "localhost"
        ],
        capture_output=True,
        text=True,
        env=env,
    )

    r1.check_returncode()

    r2 = subprocess.run(
        [
            java_path,
            "-jar", psrv_cli_path,
            "-profile", "H3-Releases-Auto-Follow-Up",
            "config", "port",
            "39085"
        ],
        capture_output=True,
        text=True,
        env=env,
    )

    r2.check_returncode()

    r3 = subprocess.run(
        [
            java_path,
            "-jar", psrv_cli_path,
            "-profile", "H3-Releases-Auto-Follow-Up",
            "login", "admin", "admin"
        ],
        capture_output=True,
        text=True,
        env=env,
    )

    r3.check_returncode()


@click.command()
@click.option('--project-key', '-p', prompt=True, default='ET', help="Project key")
@click.option('--release-prefix', '-r', prompt=True, default='H3', help="Release prefix")
@click.option('--release', prompt=True, default='', help="Release to check. If none is provided, the latest will be determined automatically.")
def check(project_key, release_prefix, release):
    """Check release."""

    # Step 1: Initialize the Jira service
    jira = get_jira_service(
        server_url=config.services.jira.base_url,
        username=config.services.jira.email,
        password=config.services.jira.api_key,
    )

    # Step 2: Get the release information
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

    # Step 3: Get tickets from Jira
    issues = jira.get_issues_in_release(
        project_key=project_key,
        release=next_release,
    )

    click.echo(f"[TICKETS] [JIRA] Found {len(issues)} tickets on Jira.")
    tickets_from_jira_release = [issue.key for issue in issues]
    click.echo(f"[TICKETS] [JIRA] " + ', '.join(tickets_from_jira_release))

    # Step 4: Get tickets from PSRV
    match release_prefix:
        case "H3":
            distribution = "HMM"
        case _:
            print("Distribution not found.")
            exit(1)

    system = platform.system().lower()
    if system == "windows":
        java_exec = "java.exe"
    else:
        java_exec = "java"

    java_path = config.filesystem.path / 'bin' / 'zulu' / 'bin' / java_exec
    psrv_cli_path = config.filesystem.path / 'bin' / 'psrv' / 'psrv-cli.jar'

    _configure_psrv_cli_profile()

    command = [
        java_path,
        "-jar", psrv_cli_path,
        "-profile", "H3-Releases-Auto-Follow-Up",
        "distribution", "listTickets",
        distribution, next_release.name[len(release_prefix) + 1:]
    ]

    result = subprocess.run(
        command,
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
        tickets_from_psrv_release = clean_output.split(' ')
        click.echo(f"[TICKETS] [PSRV] {', '.join(tickets_from_psrv_release)}\n")
    else:
        tickets_from_psrv_release = []
        click.echo("[TICKETS] [PSRV] Did not return any tickets.\n")

    # Step 5: Determine which tickets are only in the Jira release, and which tickets are only in the PSRV release
    tickets_only_in_psrv_rel = list(set(tickets_from_psrv_release) - set(tickets_from_jira_release))
    click.echo(f"[TICKETS] [ONLY IN PSRV] {', '.join(tickets_only_in_psrv_rel)}")
    tickets_only_in_jira_rel = list(set(tickets_from_jira_release) - set(tickets_from_psrv_release))
    click.echo(f"[TICKETS] [ONLY IN JIRA] {', '.join(tickets_only_in_jira_rel)}\n")

    # Step 6: Get from Jira the tickets that are only in the PSRV release
    for ticket_only_in_psrv_rel in tickets_only_in_psrv_rel:
        issues.append(jira.get_issue(ticket_only_in_psrv_rel))

    # Step 7: Get the change requests from PSRV for the release
    result_7 = subprocess.run(
        [
            java_path,
            "-jar", psrv_cli_path,
            "-profile", "H3-Releases-Auto-Follow-Up",
            "distribution", "listChangeRequests",
            distribution, next_release.name[len(release_prefix) + 1:],
            '-includeDisabled',
            '-json'
        ],
        capture_output=True,
        text=True,
    )

    try:
        result_7.check_returncode()
    except subprocess.CalledProcessError as r:
        click.echo(r, err=True)
        raise ClickException(f"{r.stderr}")

    clean_output_7 = result_7.stdout.strip()

    disabled_change_requests_psrv = []
    if clean_output_7:
        change_requests_psrv = json.loads(clean_output_7)
        disabled_change_requests_psrv = [d for d in change_requests_psrv if d['disabled'] == True]
    else:
        click.echo("Could not get change requests from PSRV.")

    # Step 8: Show the change requests as a table
    table_disabled_change_requests = PrettyTable()
    table_disabled_change_requests.field_names = [
        "Author",
        "Disabled",
        "Disabled reason",
        "Ticket IDs",
    ]

    for disabled_change_request in disabled_change_requests_psrv:
        table_disabled_change_requests.add_row([
            disabled_change_request['author'],
            disabled_change_request['disabled'],
            disabled_change_request['disableReason'],
            ', '.join(disabled_change_request['ticketIds']) if disabled_change_request['disabled'] else '',
        ])
    click.echo(table_disabled_change_requests.get_string())

    # Step 9: Show the tickets as a table
    table = PrettyTable()
    table.field_names = [
        "ID",
        #"Title",
        "Assignee",
        "Reporter",
        "Status",
        "PO",
        "QC Assignee",
        "Code Reviewer",
        "Fix versions (Jira)",
        'FV status',
        "H3 Build",
        'H3 Package(s)',
        'Is on PSRV?',
        'Is on Jira?',
        'Is in both?',
        'Has CR?',
    ]

    for issue in issues:
        # Track not yet done tickets
        # Ready for delivery = 10113
        # Delivered = 10114
        # Officially released = 10701
        if issue.fields.status.id not in ["10113", "10114", "10701"]:
            status = f"{issue.fields.status.name} {red}#{reset}"
        else:
            status = f"{issue.fields.status.name} {green}#{reset}"

        is_in_psrv = (issue.key in tickets_from_psrv_release)
        is_in_jira = (issue.key in tickets_from_jira_release)
        is_in_both = (is_in_psrv and is_in_jira)

        tmp = []
        for d in disabled_change_requests_psrv:
            for tId in d['ticketIds']:
                tmp.append(tId)

        has_cr = (issue.key in tmp)

        table.add_row([
            issue.key,
            #textwrap.shorten(issue.fields.summary, width=35),
            issue.fields.assignee.displayName.split(' ')[-1],
            issue.fields.reporter.displayName.split(' ')[-1],
            status,
            issue.fields.customfield_10800.displayName.split(' ')[-1] if issue.fields.customfield_10800 else '',
            issue.fields.customfield_10306.displayName.split(' ')[-1] if issue.fields.customfield_10306 else '',
            issue.fields.customfield_10903.displayName.split(' ')[-1] if issue.fields.customfield_10903 else '',
            ', '.join([v.name for v in issue.fields.fixVersions]),
            len(issue.fields.fixVersions) == 1 and (issue.fields.fixVersions[0].name == next_release.name),
            issue.fields.customfield_11439 if issue.fields.customfield_11439 else '',
            ', '.join(issue.fields.customfield_11303) if issue.fields.customfield_11303 else '',
            is_in_psrv,
            is_in_jira,
            is_in_both,
            has_cr,
        ])

    click.echo(table.get_string(sortby="Status"))
