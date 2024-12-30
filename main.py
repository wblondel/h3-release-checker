import sys
import textwrap

from jira import JIRA
import datetime
import re
import click
from prettytable import PrettyTable


def get_release_period_around(date):
    # Next week version: until first thursday of sprint, look at the period ending that thursday.
    # Starting Friday, look at period from this Friday to next Thursday
    end_delta = None
    start_delta = None
    year, week, weekday = date.isocalendar()
    if week % 2 == 0:
        if weekday < 6:
            end_delta = 5 - weekday
        else:
            start_delta = weekday - 6
    else:
        start_delta = - (1 + weekday)
    if end_delta is not None:
        end_date = date + datetime.timedelta(days=end_delta)
        start_date = end_date - datetime.timedelta(days=13)
    elif start_delta is not None:
        start_date = date + datetime.timedelta(days=start_delta)
        end_date = start_date + datetime.timedelta(days=13)
    return (start_date, end_date) # start_date included, end_date excluded


def get_unreleased_versions_starting_with(jira, prefix, project_key):
    versions = jira.project_versions(project_key)
    filtered = filter(lambda v: matches_format(v.name, prefix) and not v.released, versions)

    return list(filtered)

def matches_format(s, prefix):
    pattern = rf'^{prefix}-\d{{4}}\.(\d|[1-9]\d)$'
    return bool(re.match(pattern, s))

@click.command()
@click.option('--project-key', prompt='Project Key', default="ET", help='Project Key to use')
@click.option('--release-prefix', prompt='Release Prefix', default="H3", help='Release Prefix to use')
@click.option('--release', prompt='Release', default='', help='Release to use. If null, will get the next one automatically.')
def main(project_key, release_prefix, release):
    jira_url = 'https://hsoftware.atlassian.net'
    jira = JIRA(
        server=jira_url,
        basic_auth=creds,
        options={
            'agile_rest_path': 'agile'
        }
    )

    click.echo(f"[PROJECT] {project_key}")

    if not release:
        versions = get_unreleased_versions_starting_with(jira, release_prefix, project_key)
        click.echo(f"[VERSIONS] Found {len(versions)} unreleased versions")

        if len(versions) == 0:
            sys.exit(1)

        sorted_versions = sorted(versions, key=lambda v: getattr(v, 'releaseDate', ''))

        release = sorted_versions[0]
    else:
        release = jira.get_project_version_by_name(project_key, release)

    release_date = getattr(release, 'releaseDate', 'No release date')

    click.echo(f"[VERSION] Name: {release.name}, Release Date: {release_date}")

    # Search for issues in the specified version
    jql_query = f'project = {project_key} AND fixVersion = "{release.name}"'
    issues = jira.search_issues(jql_query)

    click.echo(f"[ISSUES] Found {len(issues)} issues")
    click.echo()

    R = "\033[0;31;40m"  # RED
    G = "\033[0;32;40m"  # GREEN
    N = "\033[0m"  # Reset

    table = PrettyTable()
    table.field_names = ["ID", "Title", "Assignee", "Reporter", "Status", "Product Owner", "QC Assignee", "Code Reviewer", "Fix versions", "H3 Build"]
    for issue in issues:
        # Track not yet done tickets
        # Ready for delivery = 10113
        # Delivered = 10114
        if issue.fields.status.id not in ["10113", "10114"]:
            status = R + issue.fields.status.name + N
        else:
            status = G + issue.fields.status.name + N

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
            issue.fields.customfield_11439,
        ])

    table.align["Title"] = "l"
    click.echo(table.get_string(sortby="Status"))






if __name__ == "__main__":
    main()