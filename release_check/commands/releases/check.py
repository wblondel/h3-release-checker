import datetime
from time import sleep
from typing import Optional

import base64
import click
import requests
from click import ClickException
from jira import JIRAError
from prettytable import PrettyTable
from requests.adapters import HTTPAdapter, Retry

from ...core.config import config
from ...core.services.jira_service import get_jira_service
from ...core.services.psrv_service import PsrvService
from ...core.services.tools_service import ToolsService
from ...core.utils.path_helper import get_java_exec_path, get_psrv_jar_path
from urllib.parse import urljoin

def _create_table_from_list_of_dicts(
        list_of_dicts: list[dict],
        headers: Optional[list] = None
) -> PrettyTable:
    table = PrettyTable()

    if not headers and not list_of_dicts:
        return table

    table.field_names = headers if headers else list_of_dicts[0].keys()

    for item in list_of_dicts:
        table.add_row(list(item.values()))

    return table


@click.command()
@click.option('--project-key', '-p', prompt=True, show_default=True, default='ET', help="Project key")
@click.option('--release-prefix', '-r', prompt=True, show_default=True, default='H3', help="Release prefix")
@click.option('--release', help="Release to check. If none is provided, the latest will be determined automatically.")
@click.option('--stop-psrv/--no-stop-psrv', show_default=True, default=True, help="Stop the PSRV after checks are done.")
@click.option('--start-psrv/--no-start-psrv', show_default=True, default=True, help="Start the PSRV before doing the checks.")
@click.option("--hard-reset-repo/--no-hard-reset-repo", show_default=True, default=True, help="Hard reset the repo before doing the checks.")
@click.option("--update-tools/--no-update-tools", show_default=True, default=True, help="Update the tools before doing the checks.")
@click.option("--resync-tickets/--no-resync-tickets", show_default=True, default=True, help="Resync all tickets before doing the checks.")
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
    click.echo(f"Jira project: {project_key}")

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

    t_red = "\033[0;31;40m"  # RED
    t_green = "\033[0;32;40m"  # GREEN
    t_reset = "\033[0m"  # Reset

    next_release_date = getattr(next_release, 'releaseDate', 'No release date')
    next_release_status = t_green + "Released" + t_reset if next_release.released else t_red + "Unreleased" + t_reset
    next_release_name_no_prefix = next_release.name[len(release_prefix) + 1:]
    click.echo(f"Name: {next_release.name} | {next_release_status} | Release Date: {next_release_date}")
    # </editor-fold>

    #<editor-fold desc="Get tickets from Jira">
    jira_release_tickets = jira.get_issues_in_release(
        project_key=project_key,
        release=next_release,
    )

    click.echo(f"Found {len(jira_release_tickets)} tickets on Jira.")
    jira_release_tickets_ids = [issue.key for issue in jira_release_tickets]
    #click.echo(f"Jira tickets: " + ', '.join(jira_release_tickets_ids))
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
                click.echo("PSRV is up! Waiting for another 5 seconds...")
                sleep(5)
                break
            else:
                click.echo("PSRV is down. Waiting for 5 seconds...")
                sleep(5)
    #</editor-fold>

    # <editor-fold desc="Requests to PSRV">
    with requests.Session() as psrv_session:
        # <editor-fold desc="Log into PSRV web interface">
        click.echo("Logging into PSRV web interface... ", nl=False)

        r_login_psrv = psrv_session.post(
            url=f"{psrv_config.server_url}/api/login",
            data={
                "login": "admin",
                "password": "admin",
            }
        )
        r_login_psrv.raise_for_status()

        click.echo("Done!")
        # </editor-fold>

        #<editor-fold desc="Pull changes from repo">
        if hard_reset_repo:
            click.echo("Pulling changes from repo... ", nl=False)

            r_pull_changes_psrv = psrv_session.post(f"{psrv_config.server_url}/api/repo/pull/repo")
            r_pull_changes_psrv.raise_for_status()

            click.echo("Done!")
        #</editor-fold>

        #<editor-fold desc="Hard reset repo">
        if hard_reset_repo:
            click.echo("Hard resetting repo... ", nl=False)

            r_reset_report_psrv = psrv_session.post(f"{psrv_config.server_url}/api/repo/reset/repo")
            r_reset_report_psrv.raise_for_status()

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

        # <editor-fold desc="Sync all tickets">
        if resync_tickets:
            click.echo("Syncing all tickets, this may take a few minutes... ", nl=False)

            r_resync_tickets_psrv = psrv_session.post(
                url=f"{psrv_config.server_url}/api/distribution/release/{distribution}/{next_release_name_no_prefix}/tickets",
                json=[]
            )
            r_resync_tickets_psrv.raise_for_status()

            click.echo("Done!")
        # </editor-fold>

        #<editor-fold desc="Get release info from PSRV">
        click.echo("Getting release info from PSRV... ", nl=False)

        r_get_release_psrv = psrv_session.get(
            url=f"{psrv_config.server_url}/api/distribution/release/{distribution}/{next_release_name_no_prefix}"
        )
        r_get_release_psrv.raise_for_status()
        psrv_release_info = r_get_release_psrv.json()

        click.echo("Done!")
        # </editor-fold>

        #<editor-fold desc="Create dummy CR">
        click.echo("Creating dummy CR... ", nl=False)

        r_create_dummy_cr_psrv = psrv_session.post(
            url=f"{psrv_config.server_url}/api/distribution/changeRequest/{distribution}/{next_release_name_no_prefix}",
            json={
                "ticketIds":[],
                "note":"dummy-cr"
            }
        )
        r_create_dummy_cr_psrv.raise_for_status()
        dummy_cr = r_create_dummy_cr_psrv.json()

        click.echo("Done!")
        #</editor-fold>

        #<editor-fold desc="Get repo information">
        click.echo("Getting repo information... ", nl=False)

        r_get_repo_psrv = psrv_session.get(f"{psrv_config.server_url}/api/repository")
        r_get_repo_psrv.raise_for_status()
        psrv_repo = r_get_repo_psrv.json()

        click.echo("Done!")
        #</editor-fold>

        #<editor-fold desc="Find outdated packages in dummy CR">
        click.echo("Finding outdated packages in dummy CR... ", nl=False)
        dummy_cr_package_rules: list = dummy_cr["packageRules"]
        psrv_repo_packages: list = psrv_repo["packages"]

        outdated_packages = []

        repo_lookup = {
            pkg['id']: {
                'latestVersion': pkg['latestVersion'],
                'versions': pkg['versions']
            } for pkg in psrv_repo_packages
        }

        for rule in dummy_cr_package_rules:
            package_id = rule['packageId']

            if package_id in repo_lookup and rule['version'] != repo_lookup[package_id]['latestVersion']:
                versions = repo_lookup[package_id]['versions']
                penultimate = versions[1] if len(versions) > 1 else None

                outdated_packages.append({
                    "packageId": package_id,
                    "version": rule['version'],
                    "latestVersion": repo_lookup[package_id]['latestVersion'],
                    "penultimateVersion":  penultimate,
                })

        click.echo(" Done!")
        # </editor-fold>

        #<editor-fold desc="Delete dummy CR">
        if dummy_cr:
            click.echo("Deleting dummy CR...", nl=False)

            r_delete_dummy_cr = psrv_session.delete(f"{psrv_config.server_url}{dummy_cr["url"]}")
            r_delete_dummy_cr.raise_for_status()

            click.echo(" Done!")
        #</editor-fold>
    # </editor-fold>

    #<editor-fold desc="Stop PSRV">
    if stop_psrv:
        click.echo("Stopping the PSRV... ", nl=False)
        PsrvService.stop(instance=psrv)
        click.echo("Done!")
    # </editor-fold>

    #<editor-fold desc="Extract the list of known packages from PSRV release">
    click.echo("Extracting the list of known packages from PSRV release... ", nl=False)

    known_packages = [package['packageId'] for package in psrv_release_info["packageRules"]]

    click.echo("Done!")
    # </editor-fold>

    #<editor-fold desc="Extract the list of ticket IDs from PSRV release">
    click.echo("Extracting the list of ticket IDs from PSRV release... ", nl=False)
    tickets_from_psrv_release = psrv_release_info["ticketIds"]
    click.echo("Done!")

    click.echo(f"Found {len(tickets_from_psrv_release)} tickets in PSRV release.")
    # </editor-fold>

    #<editor-fold desc="Extract the change requests from PSRV release">
    click.echo("Extracting the change requests from PSRV release... ", nl=False)

    psrv_crs = psrv_release_info["changeRequests"]
    psrv_disabled_crs = [psrv_cr for psrv_cr in psrv_crs if psrv_cr['disabled'] == True]
    psrv_disabled_crs_list = [
        {
            "ID": psrv_disabled_cr['id'],
            "Author": psrv_disabled_cr['author'],
            "Disabled": psrv_disabled_cr['disabled'],
            "Disabled reason": psrv_disabled_cr['disableReason'],
            "Ticket IDs": psrv_disabled_cr['ticketIds']
        }
        for psrv_disabled_cr in psrv_disabled_crs
    ]

    click.echo("Done!")
    # </editor-fold>

    #<editor-fold desc="Determine which tickets are only in the Jira release, and which tickets are only in the PSRV release">
    click.echo("Determining which tickets are only in the Jira release, and which tickets are only in the PSRV release... ", nl=False)

    tickets_only_in_psrv_rel = list(set(tickets_from_psrv_release) - set(jira_release_tickets_ids))
    tickets_only_in_jira_rel = list(set(jira_release_tickets_ids) - set(tickets_from_psrv_release))

    click.echo("Done!")
    # </editor-fold>

    #<editor-fold desc="Get from Jira the tickets that are only in the PSRV release">
    click.echo("Getting from Jira the tickets that are only in the PSRV release... ", nl=False)

    for ticket_only_in_psrv_rel in tickets_only_in_psrv_rel:
        jira_release_tickets.append(jira.get_issue(ticket_only_in_psrv_rel))

    click.echo("Done!")
    # </editor-fold>

    #<editor-fold desc="Show the change requests as a table">
    click.echo()
    tbl1_headers = ["ID", "Author", "Disabled", "Disabled reason", "Ticket IDs"]
    tbl1 = _create_table_from_list_of_dicts(psrv_disabled_crs_list, tbl1_headers)
    click.echo(tbl1)
    # </editor-fold>

    # <editor-fold desc="Show the outdated packages as a table">
    click.echo()
    tbl2_headers = ["Package ID", "Version", "Latest Version", "Penultimate Version"]
    tbl2 = _create_table_from_list_of_dicts(outdated_packages, tbl2_headers)
    click.echo(tbl2)
    # </editor-fold>

    #<editor-fold desc="Show the tickets information as a table">
    click.echo()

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
        'H3 Pkgs (Jira)',
        'H3 Pkgs (PSRV)',
        'H3 Pkgs status (Jira)',
        'H3 Pkgs status (PSRV)',
        'Is on PSRV?',
        'Is on Jira?',
        'Is in both?',
        'Has CR?',
    ]

    tickets_summary = []

    for issue in jira_release_tickets:
        is_in_psrv = (issue.key in tickets_from_psrv_release)
        is_in_jira = (issue.key in jira_release_tickets_ids)
        is_in_both = (is_in_psrv and is_in_jira)

        tmp = []
        for d in psrv_disabled_crs:
            for tId in d['ticketIds']:
                tmp.append(tId)

        has_cr = (issue.key in tmp)

        fix_version_psrv = next((item["fixVersion"] for item in psrv_release_info["tickets"] if item["id"] == issue.key), None)
        h3_packages_psrv = next((item["packages"] for item in psrv_release_info["tickets"] if item["id"] == issue.key), None)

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

        tickets_summary.append([
            issue.key,
            #textwrap.shorten(issue.fields.summary, width=35),
            issue.fields.assignee.displayName,
            issue.fields.reporter.displayName,
            issue.fields.status,
            issue.fields.customfield_10800.displayName if issue.fields.customfield_10800 else None,
            issue.fields.customfield_10306.displayName if issue.fields.customfield_10306 else None,
            issue.fields.customfield_10903.displayName if issue.fields.customfield_10903 else None,
            [v.name for v in issue.fields.fixVersions] if issue.fields.fixVersions else None,
            fix_version_psrv if fix_version_psrv else None,
            len(issue.fields.fixVersions) == 1 and (issue.fields.fixVersions[0].name == next_release.name),
            (len(fix_version_psrv) == 1 and fix_version_psrv[0] == next_release.name) if isinstance(fix_version_psrv, list) else False,
            issue.fields.customfield_11439 if issue.fields.customfield_11439 else None,
            issue.fields.customfield_11303 if issue.fields.customfield_11303 else None,
            h3_packages_psrv if h3_packages_psrv else None,
            h3_packages_status_jira,
            h3_packages_status_psrv,
            is_in_psrv,
            is_in_jira,
            is_in_both,
            has_cr,
        ])

    table.add_rows(tickets_summary)
    table.none_format = ""
    table.custom_format = {
        # Ready for delivery = 10113
        # Delivered = 10114
        # Officially released = 10701
        "Status": lambda f, v: f"{v.name} (OK)" if v.id in ["10113", "10114", "10701"] else f"{v.name} (KO)",
        "Fix versions (Jira)": lambda f, v: ', '.join(v) if v else '',
        "Fix versions (PSRV)": lambda f, v: ', '.join(v) if v else '',
        "H3 Pkgs (Jira)": lambda f, v: ', '.join(v) if v else '',
        "H3 Pkgs (PSRV)": lambda f, v: ', '.join(v) if v else '',
        "H3 Pkgs status (Jira)": lambda f, v: 'Y' if v else 'N',
        "H3 Pkgs status (PSRV)": lambda f, v: 'Y' if v else 'N',
        "Is on PSRV?": lambda f, v: 'Y' if v else 'N',
        "Is on Jira?": lambda f, v: 'Y' if v else 'N',
        "Is in both?": lambda f, v: 'Y' if v else 'N',
        "Has CR?": lambda f, v: 'Y' if v else 'N',
    }

    click.echo(table.get_string(sortby="ID"))
    # </editor-fold>

    # <editor-fold desc="Print status checks summary">
    click.echo()

    if psrv_disabled_crs_list:
        click.echo("/!\\ There are pending change requests.")
    if outdated_packages:
        click.echo("/!\\ There are outdated packages in the dummy CR.")
    if tickets_only_in_psrv_rel:
        click.echo(f"/!\\ Some tickets are in the PSRV release but not in the Jira release: {', '.join(tickets_only_in_psrv_rel)}")
    if tickets_only_in_jira_rel:
        click.echo(f"/!\\ Some tickets are in the Jira release but not in the PSRV release: {', '.join(tickets_only_in_jira_rel)}")

    # </editor-fold>

    project_image = jira.get_image_data_for_project(project_key)
    base64_data = base64.b64encode(project_image).decode('utf-8')
    data_uri = f'data:image/png;base64,{base64_data}'

    # <editor-fold desc="Send message on Teams channel">
    tickets_only_in_jira_rel_f = [
        f"[{ticket}]({urljoin(config.services.jira.base_url, f"browse/{ticket}")})"
        for ticket in tickets_only_in_jira_rel
    ]

    tickets_only_in_psrv_rel_f = [
        f"[{ticket}]({urljoin(config.services.jira.base_url, f"browse/{ticket}")})"
        for ticket in tickets_only_in_psrv_rel
    ]

    unready_tickets_f = [
        f"[{t[0]}]({urljoin(config.services.jira.base_url, f"browse/{t[0]}")})"
        for t
        in tickets_summary
        if t[3].id not in ["10113", "10114", "10701"]
    ]

    adaptive_card_data = {
        "title": f"Release Report {next_release.name}",
        "description": f"Release report generated by <at>William BLONDEL</at> at {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}.",
        "project": {
            "name": "ET",
            "avatar":data_uri,
        },
        "release": {
            "name": next_release.name,
            "startDateUtc": datetime.datetime.strptime(next_release.startDate, "%Y-%m-%d"),
            "url": urljoin(config.services.jira.base_url, "/projects/ET/versions/26940/tab/release-report-all-issues"),
        },
        "viewUrl": "https://adaptivecards.io",
        "properties": [
            {
                "title": "Tickets missing in PSRV",
                "value": f"{'❌' + ', '.join(tickets_only_in_jira_rel_f) if tickets_only_in_jira_rel_f else '✅ None'}",
            },
            {
                "title": "Tickets missing in Jira",
                "value": f"{'❌' + ', '.join(tickets_only_in_psrv_rel_f) if tickets_only_in_psrv_rel_f else '✅ None'}"
            },
            {
                "title": "Disabled change requests",
                "value": f"{'❌ ' + ', '.join([cr['Author'] for cr in psrv_disabled_crs_list]) if psrv_disabled_crs_list else '✅ None'}"
            },
            {
                "title": "Outdated packages",
                "value": f"{'❌' + ', '.join([f"{p['packageId']} {p['version']} (latest: {p['latestVersion']})" for p in outdated_packages]) if outdated_packages else '✅ None'}"
            },
            {
                "title": "Unready tickets",
                "value": f"{'❌' + ', '.join(unready_tickets_f) if unready_tickets_f else '✅ None'}"
            }
        ],
        "mention": {
            "name": "William BLONDEL",
            "email": "wblondel@horizontrading.io"
        }
    }

    teams_message = {
        "type": "message",
        #"summary": adaptive_card_data["title"],
        #"subject": adaptive_card_data["title"],
        "attachments": [
            {
                "contentType": "application/vnd.microsoft.card.adaptive",
                "contentUrl": "null",
                "content": {
                    "type": "AdaptiveCard",
                    "body": [
                        {
                            "type": "ColumnSet",
                            "columns": [
                                {
                                    "type": "Column",
                                    "items": [
                                        {
                                            "type": "Image",
                                            "style": "Person",
                                            "url": f"{adaptive_card_data['project']['avatar']}",
                                            "altText": f"{adaptive_card_data['project']['name']} - {adaptive_card_data['release']['name']}",
                                            "size": "Small"
                                        }
                                    ],
                                    "width": "auto"
                                },
                                {
                                    "type": "Column",
                                    "items": [
                                        {
                                            "type": "TextBlock",
                                            "weight": "Bolder",
                                            "text": f"{adaptive_card_data['project']['name']} - {adaptive_card_data['release']['name']}",
                                            "wrap": "true"
                                        },
                                        {
                                            "type": "TextBlock",
                                            "spacing": "None",
                                            "text": f"Created {adaptive_card_data['release']['startDateUtc']:%Y/%m/%d}",
                                            "isSubtle": "true",
                                            "wrap": "true"
                                        }
                                    ],
                                    "width": "stretch"
                                }
                            ]
                        },
                        {
                            "type": "TextBlock",
                            "text": f"{adaptive_card_data['description']}",
                            "wrap": "true"
                        },
                        {
                            "type": "FactSet",
                            "facts": adaptive_card_data["properties"]
                        }
                    ],
                    "actions": [
                        {
                            "type": "Action.OpenUrl",
                            "title": "View Jira release",
                            "url": adaptive_card_data["release"]["url"],
                        }
                    ],
                    "msteams": {
                        "width": "Full",
                        "entities": [
                            {
                                "type": "mention",
                                "text": f"<at>{adaptive_card_data['mention']['name']}</at>",
                                "mentioned": {
                                    "id": adaptive_card_data['mention']['email'],
                                    "name": adaptive_card_data['mention']['name']
                                }
                            }
                        ]
                    },
                    "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                    "version": "1.5",
                }
            }
        ]
    }

    workflow_id = "8cd7acbdbf1543b99fe137f4aa0a7107"
    api_version = "2016-06-01"

    s = requests.Session()
    retries = Retry(
        total=5,
        backoff_factor=0.1,
        allowed_methods={'GET', 'POST'},
        status_forcelist=[408, 429, 500, 502, 503, 504]
    )

    s.mount('https://', HTTPAdapter(max_retries=retries))
    payload = {
        "api-version": api_version,
        "sp": "/triggers/manual/run",
        "sv": "1.0",
        "sig": "NQ2FOCZ_CtVVSduMGf8ry-ijwXj3ms-7TsTwsZoL_g0"
    }
    r = s.post(
        url=f"https://prod-189.westeurope.logic.azure.com:443/workflows/{workflow_id}/triggers/manual/paths/invoke",
        params=payload,
        json=teams_message
    )

    click.echo(r.text)

    # </editor-fold>
