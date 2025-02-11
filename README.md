# H3-Releases-Auto-Follow-Up

This project provides a Command-Line Interface (CLI) tool designed to automate [the tasks done by the delivery
manager](https://documentation.pages.hsoftware.com/org-docs/docs/hmm3/HowToDeliverH3/#tasks-done-by-the-delivery-manager).
It operates in an environment integrated with Jira and [PSRV](https://psrv.pages.hsoftware.com/fmk2-psrv/doc/docs/).

## Table of Contents
* [Features](#features)
  * [Release Management (JIRA + PSRV)](#release-management-jira--psrv)
  * [Tool Management](#tool-management)
  * [Integration with External Services](#integration-with-external-services)
* [Getting started](#getting-started)
  * [Prerequisites](#prerequisites)
  * [Setup steps](#setup-steps)
* [Commands](#commands)
  * [Tools Management](#tools-management)
    * [tools start](#tools-start)
    * [tools stop](#tools-stop)
    * [tools update](#tools-update)
  * [Release Management](#release-management)
    * [releases check](#releases-check)
    * [releases get-latest](#releases-get-latest)

## Features
### Release Management (JIRA + PSRV)

- Syncs issues between Jira and PSRV.
- Retrieves the latest or specific releases from Jira.
- Checks the release and ticket statuses.
- Automates the creation of fake Change Requests for validation
- Generates comprehensive reports, including:
  - Disabled change requests
  - Outdated packages in releases
  - Incomplete tickets or invalid configurations

### Tool Management

- Update and manage tools such as:
  - PSRV
  - Java JDK (using Azul's metadata API)
- Start and stop instances of PSRV

### Integration with External Services

- Jira: Seamlessly integrates to fetch tickets and update PSRV releases/tickets
- Microsoft Teams: Automatically generates structured reports and sends them to a Teams channel, tagging relevant stakeholders

## Getting started
### Prerequisites

-  Python 3.12+
- [Poetry](https://python-poetry.org/docs/)

### Setup steps

1. Clone the repository:

```bash
git clone git@gitlab.hsoftware.com:sysadmin-tools/h3-releases-auto-follow-up.git
```

2. Change to the project directory:

```bash
cd h3-releases-auto-follow-up
```

3. Install the Python dependencies with Poetry:

```bash
poetry install
```

4. Copy the .env.example file to .env and set up required credentials

## Commands
### Tools Management
The CLI provides commands for managing PSRV and Java. These commands are available under the `tools` group.

```
Usage: release-check tools [OPTIONS] COMMAND [ARGS]...

  Tools management commands.

Options:
  --help  Show this message and exit.

Commands:
  start   Start the given tool.
  stop    Stop the given tool.
  update  Update the given tools.
```

#### tools start
```
Usage: release-check tools start [OPTIONS] {psrv}

  Start the given tool.

Options:
  --help  Show this message and exit.
```

#### tools stop
```
Usage: release-check tools stop [OPTIONS] {psrv}

  Stop the given tool.

Options:
  --help  Show this message and exit.
```

#### tools update
```
Usage: release-check tools update [OPTIONS] [[java|psrv]]...

  Update the given tools.

Options:
  --help  Show this message and exit.
```

### Release Management
Commands to manage and verify releases in Jira and PSRV are in the `releases` group.

```
Usage: release-check releases [OPTIONS] COMMAND [ARGS]...

  Release management commands.

Options:
  --help  Show this message and exit.

Commands:
  check       Check release.
  get-latest  Get the latest release.
```

#### releases check
```
Usage: release-check releases check [OPTIONS]

  Check release.

Options:
  -p, --project-key TEXT          Project key  [default: ET]
  -r, --release-prefix TEXT       Release prefix  [default: H3]
  --release TEXT                  Release to check. If none is provided, the
                                  latest will be determined automatically.
  --stop-psrv / --no-stop-psrv    Stop the PSRV after checks are done.
                                  [default: stop-psrv]
  --start-psrv / --no-start-psrv  Start the PSRV before doing the checks.
                                  [default: start-psrv]
  --hard-reset-repo / --no-hard-reset-repo
                                  Hard reset the repo before doing the checks.
                                  [default: hard-reset-repo]
  --update-tools / --no-update-tools
                                  Update the tools before doing the checks.
                                  [default: update-tools]
  --resync-tickets / --no-resync-tickets
                                  Resync all tickets before doing the checks.
                                  [default: resync-tickets]
  --help                          Show this message and exit.
```

#### releases get-latest
```
Usage: release-check releases get-latest [OPTIONS]

  Get the latest release.

Options:
  -p, --project-key TEXT     JIRA Project key
  -r, --release-prefix TEXT  Release prefix
  --help                     Show this message and exit.
```
