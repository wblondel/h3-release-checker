[[_TOC_]]

# H3-Releases-Auto-Follow-Up

This project provides a Command-Line Interface (CLI) tool designed to automate [the tasks done by the delivery
manager](https://documentation.pages.hsoftware.com/org-docs/docs/hmm3/HowToDeliverH3/#tasks-done-by-the-delivery-manager).
It operates in an environment integrated with [Jira](https://hsoftware.atlassian.net/) and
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

- **Jira:** Fetch tickets and update PSRV releases/tickets
- **Microsoft Teams:** Automatically generates structured reports and sends them to a Teams channel.
  - **Mechanism:** The script performs an HTTP request to a Power Automate Workflow.
  - **Workflow Name:** `[PROD] H3 Releases Auto Follow Up`
  - **Access:** [Click here to view the Flow](https://make.powerautomate.com/environments/Default-e6decde3-6dab-4d65-a0e3-38b36b68dd04/solutions/~preferred/flows/02148dcb-b830-f011-8c4d-7c1e5220bcad/details)
  - **Configuration:** The target Teams channel is configured **within this Power Automate flow**, in the four "Post ..." actions.

## Build and Configuration Instructions
### Prerequisites

- Python 3.13
- [Poetry 2.1+](https://python-poetry.org/docs/)
- Docker (optional, for containerized development))

### Local Development Setup (without Docker)

1. Clone the repository:
   ```bash
   git clone git@gitlab.hsoftware.com:sysadmin-tools/h3-releases-auto-follow-up.git
   cd h3-releases-auto-follow-up
   ```

2. Install dependencies:
   ```bash
   poetry install --with dev
   ```

3. Configure environment variables:
   ```bash
   cp .env.example .env
   # Edit .env with appropriate values
   ```

4. Create required directories:
   ```bash
   mkdir storage
   ```

5. Run the frontend:
   ```bash
   poetry run uvicorn release_check.web.main:app --port 8000 --reload
   ```

6. Or the CLI directly:
   ```bash
   poetry run release-check
   ```

Make sure you connected to our Gitlab server at least once on your host machine, or else the PSRV won't be able to pull/push!

### Local Development Setup (with Docker)
1. Clone the repository:
   ```bash
   git clone git@gitlab.hsoftware.com:sysadmin-tools/h3-releases-auto-follow-up.git
   cd h3-releases-auto-follow-up
   ```
   
2. Create required directories:
   ```bash
   mkdir -p storage jgit_home ssh
   ```

3. Generate known_hosts file:
   ```bash
   ssh-keyscan -H "gitlab.hsoftware.com" > ssh/known_hosts
   chmod 700 ssh
   chmod 644 ssh/known_hosts
   ```

4. Create a Git configuration file (`.gitconfig`) with:
   ```
   [user]
       name = H3 Release Checker
       email = h3-rel-checker@horizontrading.local
   ```

5. Configure Docker Compose:
   ```bash
   cp compose.override.yaml.example compose.override.yaml
   cp compose.registry.override.yaml.example compose.registry.override.yaml
   # Edit both files with appropriate volume paths and UID/GID.
   ```

6. Configure environment variables:
   ```bash
   cp .env.example .env.docker # Edit .env.docker with appropriate values
   ```

7. Start the frontend: 
   ```bash
   docker compose --profile dev up -d # for dev image with hot reloading
   ```
   or
   ```bash
   docker compose --profile prod up -d # for minimal prod image
   ```
   or, using the image from the registry:
   ```bash
   docker compose -f compose.registry.yaml -f compose.registry.override.yaml up -d
   ```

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
  --reply-to-message-id TEXT      ID of the Teams Channel Message ID to reply
                                  to.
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

## Project Structure

The project is organized into two main parts:

1. **CLI** (`release_check.cli`):
   - [Click](https://click.palletsprojects.com/en/stable/) application
   - Commands are organized in the `commands` module, grouped by functionality
   - Core functionality is in the `core` module
   - Services for external integrations are in the `services` module
   - Helper functions are in the `utils` module

2. **Web** (`release_check.web`):
   - [FastAPI](https://fastapi.tiangolo.com/) application with API endpoints and frontend
   - Uses SQLite with [SQLModel](https://sqlmodel.tiangolo.com) for database operations ([tutorial](https://fastapi.tiangolo.com/tutorial/sql-databases/))
   - [Jinja2](https://jinja.palletsprojects.com/en/stable/) for templating ([tutorial](https://fastapi.tiangolo.com/advanced/templates/))

The entire logic of generating the report is in the `release_check.cli.commands.releases.check.check` function. 

Editor folds were added to separate the steps of the generation, but a refactor would be highly appreciated.

## Deployment
This project runs on the `dashupgrade` server.

1. SSH into `dashupgrade`

2. Switch user:
   ```bash
   sudo su jiratoolprd -
   ```

3. Create a folder for the tool and navigate to it:
   ```bash
   mkdir $HOME/h3-releases-auto-follow-up && cd $HOME/h3-releases-auto-follow-up
   ```

4. Follow steps 2 to 6 of "Local Development Setup (with Docker)", 
   using only the `compose.registry.yaml` and `compose.registry.override.yaml` files from the repository.

5. Start the frontend:
   ```bash
   docker compose up -d
   ```

## Additional Information

### Scheduled Execution (Cron)
The automated reporting is handled by a cron job executing as `jiratoolprd` and pointing to a wrapper script (`send_post.sh`).

**Cron Configuration:**

```bash
# Monday, Tuesday, Wednesday, and Friday at 8am HKT (2am CEST)
0 2 * * 1-3,5 $HOME/h3-releases-auto-follow-up/send_post.sh

# Wednesday at 8am and 12pm CEST
0 8,12 * * 3 $HOME/h3-releases-auto-follow-up/send_post.sh
```

**Week Parity Logic**: The `send_post.sh` script enforces specific execution rules based on week parity:
   - **Fridays**: The report is generated only on **EVEN weeks**.
   - **Mon-Wed**: The report is generated only on **ODD weeks**.

### Docker Images

The project uses multi-stage Docker builds with separate targets for development and production:

- `development`: Includes development dependencies and enables hot-reloading
- `production`: Minimal image for production deployment

### Environment Variables

The application is configured using environment variables loaded from:

- `.env` file for local development
- `.env.docker` file for Docker development/deployment

See `.env.example` for required variables and their descriptions.