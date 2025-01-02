import subprocess
import sys
import textwrap

from jira import JIRA
import re
import click
from prettytable import PrettyTable
from .config import config
from pathlib import Path
from .commands.tools import tools

@click.group()
@click.version_option()
def cli():
    """Amazing CLI to check the status of releases in Jira and PSRV."""

def main():
    _create_directories()

    cli.add_command(tools)
    cli()




def get_unreleased_versions_starting_with(jira, prefix, project_key):
    versions = jira.project_versions(project_key)
    filtered = filter(lambda v: matches_format(v.name, prefix) and not v.released, versions)

    return list(filtered)

def matches_format(s, prefix):
    pattern = rf'^{prefix}-\d{{4}}\.(\d|[1-9]\d)$'
    return bool(re.match(pattern, s))



# @click.command()
# @click.option('--project-key', prompt='Project Key', default="ET", help='Project Key to use')
# @click.option('--release-prefix', prompt='Release Prefix', default="H3", help='Release Prefix to use')
# @click.option('--release', prompt='Release', default='', help='Release to use. If null, will get the next one automatically.')
# @click.option('--update-psrv', is_flag=True)
# @click.option('--update-jdk', is_flag=True)
# def cli(project_key, release_prefix, release, update_psrv, update_jdk):
#     _create_directories()
#
#     jira = JIRA(
#         server=config.services.jira.base_url,
#         basic_auth=(config.services.jira.email, config.services.jira.api_key),
#         options={
#             'agile_rest_path': 'agile'
#         }
#     )
#
#     click.echo(f"[PROJECT] {project_key}")
#
#     if not release:
#         versions = get_unreleased_versions_starting_with(jira, release_prefix, project_key)
#         click.echo(f"[VERSIONS] Found {len(versions)} unreleased versions")
#
#         if len(versions) == 0:
#             sys.exit(1)
#
#         sorted_versions = sorted(versions, key=lambda v: getattr(v, 'releaseDate', ''))
#
#         release = sorted_versions[0]
#     else:
#         release = jira.get_project_version_by_name(project_key, release_prefix+"-"+release)
#
#
#     R = "\033[0;31;40m"  # RED
#     G = "\033[0;32;40m"  # GREEN
#     N = "\033[0m"  # Reset
#
#     release_date = getattr(release, 'releaseDate', 'No release date')
#     release_status = G + "Released" + N if release.released else R + "Unreleased" + N
#
#     click.echo(f"[VERSION] Name: {release.name} | {release_status} | Release Date: {release_date}")
#
#     # Search for issues in the specified version
#     jql_query = f'project = {project_key} AND fixVersion = "{release.name}"'
#     issues = jira.search_issues(jql_query)
#
#     click.echo(f"[TICKETS] [JIRA] Found {len(issues)} tickets on Jira.")
#     tickets_from_jira = [issue.key for issue in issues]
#     click.echo(f"[TICKETS] [JIRA] " + ', '.join(tickets_from_jira))
#
#     match release_prefix:
#         case "H3":
#             distribution = "HMM"
#         case _:
#             print("Distribution not found.")
#             exit(1)
#
#     # Get tickets for given release from PSRV
#     result = subprocess.run(
#         [
#             ".\\psrv\\jdk\\zulu17.54.21-ca-jdk17.0.13-win_x64\\bin\\java.exe",
#             "-jar",
#             ".\\psrv\\psrv-cli.jar",
#             "distribution",
#             "listTickets",
#             distribution,
#             release.name[len(release_prefix)+1:]
#         ],
#         capture_output=True,
#         text=True,
#     )
#     clean_output = result.stdout.strip()
#
#     if clean_output:
#         tickets_from_psrv = clean_output.split(' ')
#         click.echo(f"[TICKETS] [PSRV] {', '.join(tickets_from_psrv)}\n")
#     else:
#         tickets_from_psrv = []
#         click.echo("[TICKETS] [PSRV] Did not return any tickets.\n")
#
#     tickets_in_psrv_not_in_jira = list(set(tickets_from_psrv) - set(tickets_from_jira))
#     click.echo(f"[TICKETS] [ONLY IN PSRV] {', '.join(tickets_in_psrv_not_in_jira)}")
#     tickets_in_jira_not_in_psrv = list(set(tickets_from_jira) - set(tickets_from_psrv))
#     click.echo(f"[TICKETS] [ONLY IN JIRA] {', '.join(tickets_in_jira_not_in_psrv)}\n")
#
#     table = PrettyTable()
#     table.field_names = [
#         "ID",
#         "Title",
#         "Assignee",
#         "Reporter",
#         "Status",
#         "PO",
#         "QC Assignee",
#         "Code Reviewer",
#         "Fix versions",
#         "H3 Build",
#         'H3 Package(s)',
#         'Is on PSRV?'
#     ]
#
#     for issue in issues:
#         # Track not yet done tickets
#         # Ready for delivery = 10113
#         # Delivered = 10114
#         # Officially released = 10701
#         if issue.fields.status.id not in ["10113", "10114", "10701"]:
#             status = R + issue.fields.status.name + N
#         else:
#             status = G + issue.fields.status.name + N
#
#         if issue.key in tickets_from_psrv:
#             is_in_psrv = G + "YES" + N
#         else:
#             is_in_psrv = R + "NO" + N
#
#         table.add_row([
#             issue.key,
#             textwrap.shorten(issue.fields.summary, width=35),
#             issue.fields.assignee.displayName.split(' ')[-1],
#             issue.fields.reporter.displayName.split(' ')[-1],
#             status,
#             issue.fields.customfield_10800.displayName.split(' ')[-1] if issue.fields.customfield_10800 else '',
#             issue.fields.customfield_10306.displayName.split(' ')[-1] if issue.fields.customfield_10306 else '',
#             issue.fields.customfield_10903.displayName.split(' ')[-1] if issue.fields.customfield_10903 else '',
#             ', '.join([v.name for v in issue.fields.fixVersions]),
#             issue.fields.customfield_11439 if issue.fields.customfield_11439 else '',
#             ', '.join(issue.fields.customfield_11303) if issue.fields.customfield_11303 else '',
#             is_in_psrv,
#         ])
#
#     click.echo(table.get_string(sortby="Status"))


def _create_directories():
    Path(config.log.path).mkdir(
        mode=0o760,
        exist_ok=True,
        parents=True,
    )

    Path(config.filesystem.path).mkdir(
        mode=0o760,
        exist_ok=True,
        parents=True,
    )

    Path(config.cache.path).mkdir(
        mode=0o760,
        exist_ok=True,
        parents=True,
    )
