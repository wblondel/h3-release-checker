from pprint import pprint
from time import sleep

import click
import requests
from click import ClickException
from jira import JIRAError
from prettytable import PrettyTable

from ...core.config import config
from ...core.services.jira_service import get_jira_service
from ...core.services.psrv_service import PsrvService
from ...core.services.tools_service import ToolsService
from ...core.utils.path_helper import get_java_exec_path, get_psrv_jar_path


@click.command()
@click.option('--project-key', '-p', prompt=True, default='ET', help="Project key")
@click.option('--release-prefix', '-r', prompt=True, default='H3', help="Release prefix")
@click.option('--release', prompt=True, default='', help="Release to check. If none is provided, the latest will be determined automatically.")
@click.option('--stop-psrv/--no-stop-psrv', default=True, help="Stop the PSRV after checks are done.")
@click.option('--start-psrv/--no-start-psrv', default=True, help="Start the PSRV before doing the checks.")
@click.option("--hard-reset-repo/--no-hard-reset-repo", default=True, help="Hard reset the repo before doing the checks.")
@click.option("--update-tools/--no-update-tools", default=True, help="Update the tools before doing the checks.")
@click.option("--resync-tickets/--no-resync-tickets", default=True, help="Resync all tickets before doing the checks.")
def check(
        project_key: str,
        release_prefix: str,
        release: str,
        stop_psrv: bool,
        start_psrv: bool,
        hard_reset_repo: bool,
        update_tools: bool,
        resync_tickets: bool
):
    """Check release."""
    #<editor-fold desc="Update the tools">
    if update_tools:
        if start_psrv:
            # If start_psrv is false, then the PSRV is very likely already running.
            # Updating the PSRV jar while the PSRV is running will cause issues.
            ToolsService.update_psrv()
        ToolsService.update_java()
    #</editor-fold>

    #<editor-fold desc="Initialize the Jira service">
    jira = get_jira_service(
        server_url=config.services.jira.base_url,
        username=config.services.jira.email,
        password=config.services.jira.api_key,
    )
    #</editor-fold>

    #<editor-fold desc="Get PSRV config">
    psrv_config = config.services.psrv
    #</editor-fold>

    #<editor-fold desc="Get release information from Jira">
    click.echo(f"\nJira project: {project_key}")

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

        if next_release is None:
            raise ClickException(f"Release {release} not found.")

    red = "\033[0;31;40m"  # RED
    green = "\033[0;32;40m"  # GREEN
    reset = "\033[0m"  # Reset

    release_date = getattr(next_release, 'releaseDate', 'No release date')
    release_status = green + "Released" + reset if next_release.released else red + "Unreleased" + reset

    click.echo(f"Name: {next_release.name} | {release_status} | Release Date: {release_date}")
    # </editor-fold>

    #<editor-fold desc="Get tickets from Jira">
    issues = jira.get_issues_in_release(
        project_key=project_key,
        release=next_release,
    )

    click.echo(f"Found {len(issues)} tickets on Jira.")
    tickets_from_jira_release = [issue.key for issue in issues]
    click.echo(f"Jira tickets: " + ', '.join(tickets_from_jira_release))
    #</editor-fold>

    #<editor-fold desc="Start PSRV">
    psrv = None

    if start_psrv:
        click.echo("Starting the PSRV...")

        psrv = PsrvService(
            java_path=get_java_exec_path(),
            psrv_path=get_psrv_jar_path(),
            horizon_home_path=config.filesystem.path / 'data' / 'psrv',
            server_url=psrv_config.server_url,
            http_port=psrv_config.http_port,
            agent_port=psrv_config.agent_port,
            websocket_port=psrv_config.websocket_port,
            env=psrv_config.env,
            ssh_private_key=psrv_config.ssh_private_key,
            setup=psrv_config.setup,
            artifactory_host=psrv_config.artifactory_host,
            remote_repository=psrv_config.packaging_repository,
        )

        psrv.start()

        click.echo(f"PSRV started with PID {psrv.pid}.")

        click.echo("Waiting for PSRV good health status...")
        while True:
            if psrv.is_healthy():
                break
            else:
                click.echo("PSRV is down. Waiting for 5 seconds...")
                sleep(5)
        click.echo("PSRV health is good!")
    #</editor-fold>

    with requests.Session() as psrv_session:
        # <editor-fold desc="Log into PSRV web interface">
        click.echo("Logging into PSRV web interface... ", nl=False)

        payload = {
            "login": "admin",
            "password": "admin",
        }
        r1 = psrv_session.post(f"{psrv_config.server_url}/api/login", data=payload)
        r1.raise_for_status()

        click.echo("Done!")
        # </editor-fold>

        #<editor-fold desc="Hard reset repo">
        if hard_reset_repo:
            click.echo("Hard resetting repo... ", nl=False)

            r2 = psrv_session.post(f"{psrv_config.server_url}/api/repo/reset/repo")
            r2.raise_for_status()

            click.echo("Done!")
        #</editor-fold>

        # <editor-fold desc="Deduct distribution name">
        match release_prefix:
            case "H3":
                distribution = "HMM"
            case _:
                print("Distribution not found.")
                exit(1)
        # </editor-fold>

        # <editor-fold desc="Resync all tickets">
        if resync_tickets:
            click.echo("Resyncing all tickets... ", nl=False)

            r3 = psrv_session.post(
                url=f"{psrv_config.server_url}/api/distribution/release/{distribution}/{next_release.name[len(release_prefix) + 1:]}/tickets",
                json=[]
            )
            r3.raise_for_status()

            click.echo("Done!")
        # </editor-fold>

        #<editor-fold desc="Get release info from PSRV">
        click.echo("Getting release info from PSRV... ", nl=False)

        r4 = psrv_session.get(f"{psrv_config.server_url}/api/distribution/release/{distribution}/{next_release.name[len(release_prefix) + 1:]}")
        r4.raise_for_status()
        release_info = r4.json()

        click.echo("Done!")
        # </editor-fold>

        #<editor-fold desc="Create dummy CR">
        click.echo("Creating dummy CR... ", nl=False)

        r5 = psrv_session.post(
            url=f"{psrv_config.server_url}/api/distribution/changeRequest/{distribution}/{next_release.name[len(release_prefix) + 1:]}",
            json={"ticketIds":[],"note":"dummy-cr"}
        )
        r5.raise_for_status()
        dummy_cr = r5.json()

        click.echo("Done!")

        pprint(dummy_cr)

    #<editor-fold desc="Stop PSRV">
    if stop_psrv:
        click.echo("Stopping the PSRV... ", nl=False)
        PsrvService.stop(instance=psrv)
        click.echo("Done!")
    # </editor-fold>

    #<editor-fold desc="Extract the list of known packages from PSRV release">
    click.echo("Extracting the list of known packages from PSRV release...", nl=False)

    known_packages = [package['packageId'] for package in release_info["packageRules"]]

    click.echo("Done!")
    # </editor-fold>

    #<editor-fold desc="Extract the list of ticket IDs from PSRV release">
    click.echo("Extracting the list of ticket IDs from PSRV release...", nl=False)

    tickets_from_psrv_release = release_info["ticketIds"]

    click.echo("Done!")
    # </editor-fold>

    #<editor-fold desc="Extract the change requests from PSRV release">
    click.echo("Extracting the change requests from PSRV release...", nl=False)

    change_requests_psrv = release_info["changeRequests"]
    disabled_change_requests_psrv = [d for d in change_requests_psrv if d['disabled'] == True]

    click.echo("Done!")
    # </editor-fold>

    #<editor-fold desc="Determine which tickets are only in the Jira release, and which tickets are only in the PSRV release">
    click.echo("Determining which tickets are only in the Jira release, and which tickets are only in the PSRV release...")

    tickets_only_in_psrv_rel = list(set(tickets_from_psrv_release) - set(tickets_from_jira_release))
    click.echo(f"Only in PSRV: {', '.join(tickets_only_in_psrv_rel)}")
    tickets_only_in_jira_rel = list(set(tickets_from_jira_release) - set(tickets_from_psrv_release))
    click.echo(f"Only in Jira: {', '.join(tickets_only_in_jira_rel)}\n")

    click.echo("Done!")
    # </editor-fold>

    #<editor-fold desc="Get from Jira the tickets that are only in the PSRV release">
    click.echo("Getting from Jira the tickets that are only in the PSRV release...")

    for ticket_only_in_psrv_rel in tickets_only_in_psrv_rel:
        issues.append(jira.get_issue(ticket_only_in_psrv_rel))

    click.echo("Done!")
    # </editor-fold>

    #<editor-fold desc="Show the change requests as a table">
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
    # </editor-fold>

    #<editor-fold desc="Show the tickets information as a table">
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
        "Fix versions (PSRV)",
        'FV status (Jira)',
        'FV status (PSRV)',
        "H3 Build",
        'H3 Package(s) (Jira)',
        'H3 Package(s) (PSRV)',
        'H3 Packages status (Jira)',
        'H3 Packages status (PSRV)',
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

        fix_version_psrv = next((item["fixVersion"] for item in release_info["tickets"] if item["id"] == issue.key), None)
        h3_packages_psrv = next((item["packages"] for item in release_info["tickets"] if item["id"] == issue.key), None)

        if not h3_packages_psrv:
            h3_packages_status_psrv = False
        else:
            h3_packages_status_psrv = True
            for package in h3_packages_psrv:
                if package not in known_packages and package.replace('-', '_') not in known_packages:
                    h3_packages_status_psrv = False
                    break

        if not issue.fields.customfield_11303:
            h3_packages_status_jira = False
        else:
            h3_packages_status_jira = True
            for package in issue.fields.customfield_11303:
                if package not in known_packages and package.replace('-', '_') not in known_packages:
                    h3_packages_status_jira = False
                    break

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
            ', '.join(fix_version_psrv) if isinstance(fix_version_psrv, list) else '',
            len(issue.fields.fixVersions) == 1 and (issue.fields.fixVersions[0].name == next_release.name),
            (len(fix_version_psrv) == 1 and fix_version_psrv[0] == next_release.name) if isinstance(fix_version_psrv, list) else False,
            issue.fields.customfield_11439 if issue.fields.customfield_11439 else '',
            ', '.join(issue.fields.customfield_11303) if issue.fields.customfield_11303 else '',
            ', '.join(h3_packages_psrv) if isinstance(h3_packages_psrv, list) else '',
            h3_packages_status_jira,
            h3_packages_status_psrv,
            is_in_psrv,
            is_in_jira,
            is_in_both,
            has_cr,
        ])

    click.echo(table.get_string(sortby="ID"))
    # </editor-fold>

    # <editor-fold desc="Print status checks summary">
    if disabled_change_requests_psrv:
        click.echo("\nThere are pending change requests for this release.")


    # </editor-fold>
