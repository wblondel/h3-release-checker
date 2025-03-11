[[_TOC_]]

# H3-Releases-Auto-Follow-Up

This project provides a Command-Line Interface (CLI) tool designed to automate [the tasks done by the delivery
manager](https://documentation.pages.hsoftware.com/org-docs/docs/hmm3/HowToDeliverH3/#tasks-done-by-the-delivery-manager).
It operates in an environment integrated with Jira and [PSRV](https://psrv.pages.hsoftware.com/fmk2-psrv/doc/docs/).

## Features
### Release Management (JIRA + PSRV)

- Sync issues between Jira and PSRV.
- Retrieve the latest or specific releases from Jira.
- Check the release and ticket statuses.
- Automate the creation of fake Change Requests for validation
- Generate comprehensive reports, including:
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

- Python 3.13
- [Poetry 2.1+](https://python-poetry.org/docs/)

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
  --push-commit / --no-push-commit
                                  Push the 'Refresh tickets' commit after
                                  synchronization.  [default: no-push-commit]
  --show-done-each-step / --no-show-done-each-step
                                  On each step, write 'Done!' at the end of
                                  line when done.  [default: no-show-done-
                                  each-step]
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

## Architecture Overview
This project uses the [Click](https://click.palletsprojects.com/en/stable/) package to create a modular CLI.

```
release_check/
├── __main__.py
├── cli.py
├── commands/
│   ├── releases/
│   │   ├── check.py
│   │   └── get_latest.py
│   └── tools/
│       ├── start.py
│       ├── stop.py
│       └── update.py
└── core/
    ├── config/
    │   ├── cache.py
    │   ├── filesystem.py
    │   ├── log.py
    │   └── services.py
    ├── enums/
    │   └── jira_custom_field.py
    ├── services/
    │   ├── jira_service.py
    │   ├── ldap_service.py
    │   ├── psrv_service.py
    │   └── tools_service.py
    └── utils/
        ├── dotdict.py
        └── path_helper.py
```

The commands are structured into two groups, `releases` and `tools`, located in the `commands` module.
Each command is in its own file.

The entire logic of generating the report is in the `release_check.commands.releases.check.check` function. 
Editor folds were added to separate the steps of the generation, but a refactor would be highly appreciated.

The `core` module contains:

- the `config` module, where the configuration files are located
- the `enums` module, where the enums are located
- the `services` module, containing reusable Service classes
- the `utils` module, containing helper functions

## Deployment
This project is currently deployed on `dashupgrade`.

1. Log into the `dashupgrade` server
2. Switch to the `jiratoolprd` user
3. Go to the `/home/jiratoolprd/H3-Releases-Auto-Follow-Up` directory
4. Pull the latest changes from the repository: `git pull`
5. Make sure the project's environment is in sync with the `poetry.lock` file: `poetry sync`
6. Make sure your `.env` file is updated based on the `.env.example` file

Changes to the web interface have
to be made on [this repository](https://gitlab.hsoftware.com/ingalys-tools/jira-scripts/-/tree/next/devtransfer).
