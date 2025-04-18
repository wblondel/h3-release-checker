[[_TOC_]]

# H3-Releases-Auto-Follow-Up

This project provides a Command-Line Interface (CLI) tool designed to automate [the tasks done by the delivery
manager](https://documentation.pages.hsoftware.com/org-docs/docs/hmm3/HowToDeliverH3/#tasks-done-by-the-delivery-manager).
It operates in an environment integrated with [Jira](https://hsoftware.atlassian.net/ and
the [PSRV](https://psrv.pages.hsoftware.com/fmk2-psrv/doc/).

In addition to the CLI, this project includes a web frontend that allows users to execute the CLI
commands through a browser-based interface.

## Features
### Release Management (JIRA + PSRV)

- Sync issues between Jira and the PSRV.
- Commit the latest ticket information to `hmm-packaging`.
- Retrieve the latest or specific releases from Jira.
- Check the release and ticket statuses.
- Automate the creation of fake Change Requests for validation
- Generate comprehensive reports, including:
  - Disabled change requests
  - Outdated packages in releases
  - Incomplete tickets or invalid configurations

### What is checked exactly?

Note that tickets with the tag "INTERNAL" are excluded by this tool.

1. Tickets that are missing in the PSRV release but present in the Jira release
2. Tickets that are missing in the Jira release but present in the PSRV release
3. Tickets that have invalid fix version(s)
4. Disabled change requests
5. Tickets with invalid H3 packages.
6. Outdated packages (example: `SHORTSELL 0.16.0 (latest: 0.17.0), GUI 4.22.0 (latest: 4.23.0)`)
7. Tickets that are not ready (all tickets with statusCategory != 'done')

### Tool Management

- Update and manage tools such as:
  - PSRV
  - Java JDK (using Azul's metadata API)
- Start and stop the PSRV

### Integration with External Services

- Jira: Fetch tickets and update PSRV releases/tickets
- Microsoft Teams: Automatically generates structured reports and sends them to a Teams channel, tagging relevant stakeholders

## Getting started
### Prerequisites

- Python 3.13
- [Poetry 2.1+](https://python-poetry.org/docs/)

### Setup steps

#### Without Docker
```bash
git clone git@gitlab.hsoftware.com:sysadmin-tools/h3-releases-auto-follow-up.git
```

```bash
cd h3-releases-auto-follow-up
```

```bash
poetry install
```

```bash
cp .env.example .env # and set up required variables
```

```bash
mkdir storage
```

```bash
cp compose.override.yaml.example compose.override.yaml # and set the correct volume paths.
```

Make sure you connected to our Gitlab server at least once on your host machine, or else the PSRV won't be able to pull/push!

#### With Docker
Create a `storage` folder and a `jgit_home` folder.

Create an `ssh` directory and generate a `known_hosts` file containing our Gitlab hashes:
```
mkdir -p ssh
ssh-keyscan -H "gitlab.hsoftware.com" > ssh/known_hosts
chmod 700 ssh
chmod 644 ssh/known_hosts
```

Create a `.gitconfig` file to configure the Git name and email:
```
[user]
    name = H3 Release Checker
    email = h3-rel-checker@horizontrading.local
```

Create a `compose.yaml` file like the `compose.registry.yaml` file in this repository

Create a `compose.override.yaml` file like the `compose.registry.override.yaml` file in this repository and set the correct volume paths

Verify environment: Check that your `.env.docker` file contains all required variables from `.env.example`

Start the service: `UID=${UID} GID=${GID} docker compose up`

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
This project uses the [Click](https://click.palletsprojects.com/en/stable/) package to create a modular CLI, 
and [FastAPI](https://fastapi.tiangolo.com/) for the frontend.

```
.
└── release_check
    ├───cli
    │   ├───commands
    │   │   ├───releases
    │   │   └───tools
    │   └───core
    │       ├───config
    │       ├───enums
    │       ├───services
    │       └───utils
    └───web
        ├───api
        │   └───v1
        │       └───endpoints
        ├───core
        ├───db
        ├───frontend
        │   └───endpoints
        ├───static
        ├───tasks
        └───templates
 ```

The code related to the CLI is in the `cli` folder,
and the code related to web part (frontend + API) is in the `web` folder.

### CLI
The commands are structured into two groups, `releases` and `tools`, located in the `commands` module.
Each command is in its own file.

The entire logic of generating the report is in the `release_check.commands.releases.check.check` function. 
Editor folds were added to separate the steps of the generation, but a refactor would be highly appreciated.

The `core` module contains:

- the `config` module, where the configuration files are located
- the `enums` module, where the enums are located
- the `services` module, containing reusable Service classes
- the `utils` module, containing helper functions

### Frontend and API
The web part is a simple [FastAPI](https://fastapi.tiangolo.com/) application.

SQLite as the DBMS, using [SQLModel](https://sqlmodel.tiangolo.com/) 
([tutorial](https://fastapi.tiangolo.com/tutorial/sql-databases/)).

The templating engine is [Jinja](https://jinja.palletsprojects.com/en/stable/) 
([tutorial](https://fastapi.tiangolo.com/advanced/templates/)).

## Deployment & update
This project runs on the `dashupgrade` server.

### Deployment
SSH into `dashupgrade`

Switch user: `su jiratoolprd`

Create a folder for the tool and navigate to it: `mkdir $HOME/h3-releases-auto-follow-up && cd $HOME/h3-releases-auto-follow-up`

Create a `storage` folder and a `jgit_home` folder.

Create an `ssh` directory and generate a `known_hosts` file containing our Gitlab hashes:
```
mkdir -p ssh
ssh-keyscan -H "gitlab.hsoftware.com" > ssh/known_hosts
chmod 700 ssh
chmod 644 ssh/known_hosts
```

Create a `.gitconfig` file to configure the Git name and email:
```
[user]
    name = H3 Release Checker
    email = h3-rel-checker@horizontrading.local
```

Create a `compose.yaml` file like the `compose.registry.yaml` file in this repository

Create a `compose.override.yaml` file like the `compose.registry.override.yaml` file in this repository and set the correct volume paths

Verify environment: Check that your `.env.docker` file contains all required variables from `.env.example`

Start the service: `docker compose up`
