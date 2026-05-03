[[_TOC_]]

# H3-Releases-Auto-Follow-Up

This project provides a tool designed to automate [the tasks done by the delivery
manager](https://documentation.pages.hsoftware.com/org-docs/docs/hmm3/HowToDeliverH3/#tasks-done-by-the-delivery-manager).
It operates in an environment integrated with [Jira](https://hsoftware.atlassian.net/) and
the [PSRV](https://psrv.pages.hsoftware.com/fmk2-psrv/doc/).

The project ships with two interchangeable entrypoints sharing the same core logic:

- A **Command-Line Interface (CLI)** built with [Typer](https://typer.tiangolo.com/).
- A **web frontend** built with [NiceGUI](https://nicegui.io/), backed by Microsoft Entra ID
  (Azure AD) authentication and a SQLite history database.

## Features

### Release Management (JIRA + PSRV)

- Sync issues between Jira and the PSRV.
- Commit the latest ticket information to `hmm-packaging`.
- Retrieve the latest or specific releases from Jira.
- Check the release and ticket statuses.
- Automate the creation of fake Change Requests for validation.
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
- Start and stop the PSRV.

### Execution History

- Every release-check run performed through the web frontend is persisted in a SQLite
  database, including the generated report and full execution logs.
- Past executions can be browsed and inspected from the **History** tab.

### Authentication & Authorization

- Optional Microsoft **Entra ID** (Azure AD) login for the web frontend.
- Two roles are derived from Entra group membership:
  - `readwrite` — full access to all tabs.
  - `read` — restricted to the **History** tab.
- When Entra is disabled, the app runs as a single anonymous `readwrite` user (intended for
  local development).

### Demo Mode

Setting `DEMO_MODE=True` swaps Jira, PSRV, LDAP and Lucca with in-memory mocks so the app can
be exercised end-to-end without any external dependency.

### Integration with External Services

- **Jira:** Fetch tickets and update PSRV releases/tickets.
- **PSRV:** Lifecycle management (start/stop/update) and release synchronisation.
- **LDAP:** Resolve assignees / reviewers when building reports.
- **Lucca:** Honour public-holiday calendars when generating reports.
- **Microsoft Teams:** Automatically generates structured reports and sends them to a Teams channel.
  - **Mechanism:** The script performs an HTTP request to a Power Automate Workflow.
  - **Workflow Name:** `[PROD] H3 Releases Auto Follow Up`
  - **Access:** [Click here to view the Flow](https://make.powerautomate.com/environments/Default-e6decde3-6dab-4d65-a0e3-38b36b68dd04/solutions/~preferred/flows/02148dcb-b830-f011-8c4d-7c1e5220bcad/details)
  - **Configuration:** The target Teams channel is configured **within this Power Automate flow**, in the four "Post ..." actions.
- **Microsoft Entra ID:** OAuth2 sign-in for the web frontend.

## Build and Configuration Instructions

### Prerequisites

- Python 3.12 or 3.13
- [Poetry 2.0+](https://python-poetry.org/docs/)
- Docker (optional, for containerized development)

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
   mkdir -p storage/app storage/logs storage/cache
   ```

5. Run the web frontend:
   ```bash
   poetry run my-web
   ```
   The UI is served on http://localhost:8080.

6. Or the CLI directly:
   ```bash
   poetry run my-cli --help
   ```

Make sure you connected to our Gitlab server at least once on your host machine, or else the
PSRV won't be able to pull/push.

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

3. Generate the `known_hosts` file:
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
   cp docker/compose.override.yaml.example compose.override.yaml
   # Edit with appropriate volume paths and UID/GID.
   ```

6. Configure environment variables:
   ```bash
   cp .env.example .env.docker
   # Edit .env.docker with appropriate values
   ```

7. Start the frontend (the container exposes port 8080, mapped to host port **14080**):
   ```bash
   docker compose --profile dev up -d        # dev image with hot reloading
   ```
   or
   ```bash
   docker compose --profile prod up -d       # minimal prod image (built locally)
   ```
   or, using the image from the registry:
   ```bash
   docker compose --profile registry up -d
   ```

   The UI is served on http://localhost:14080.

## CLI Reference

The CLI exposes two command groups: `releases` and `tools`.

```
Usage: my-cli [OPTIONS] COMMAND [ARGS]...

  Automated delivery manager CLI.

Commands:
  releases  Release management commands.
  tools     Tools management commands.
```

### Tools Management

```
Usage: my-cli tools [OPTIONS] COMMAND [ARGS]...

Commands:
  start   Start the given tool.
  stop    Stop the given tool.
  update  Update the given tools.
```

#### tools start
```
Usage: my-cli tools start [OPTIONS] [NAME]

  Start the given tool. Defaults to "psrv".
```

#### tools stop
```
Usage: my-cli tools stop [OPTIONS] [NAME]

  Stop the given tool. Defaults to "psrv".
```

#### tools update
```
Usage: my-cli tools update [OPTIONS] [NAMES]...

  Update the given tools. Defaults to ["java", "psrv"].
```

### Release Management

```
Usage: my-cli releases [OPTIONS] COMMAND [ARGS]...

Commands:
  check       Check release.
  get-latest  Get the latest release.
```

#### releases check
```
Usage: my-cli releases check [OPTIONS]

Options:
  -p, --project-key TEXT                   Project key  [default: ET]
  -r, --release-prefix TEXT                Release prefix  [default: H3]
  --release TEXT                           Release to check. If none is provided,
                                           the latest is determined automatically.
  --start-psrv / --no-start-psrv           Start the PSRV before doing the checks.
                                           [default: start-psrv]
  --stop-psrv / --no-stop-psrv             Stop the PSRV after checks are done.
                                           [default: stop-psrv]
  --hard-reset-repo / --no-hard-reset-repo Hard reset the repo before doing the
                                           checks.  [default: hard-reset-repo]
  --update-tools / --no-update-tools       Update the tools before doing the checks.
                                           [default: update-tools]
  --resync-tickets / --no-resync-tickets   Resync all tickets before doing the checks.
                                           [default: resync-tickets]
  --push-commit / --no-push-commit         Push the 'Refresh tickets' commit after
                                           synchronization.  [default: no-push-commit]
  --reply-to-message-id TEXT               ID of the Teams Channel Message to reply to.
  --show-done-each-step / --no-show-done-each-step
                                           Print 'Done!' after each step completes.
                                           [default: no-show-done-each-step]
```

#### releases get-latest
```
Usage: my-cli releases get-latest [OPTIONS]

Options:
  -p, --project-key TEXT     JIRA Project key   [default: ET]
  -r, --release-prefix TEXT  Release prefix     [default: H3]
```

## Web Frontend

The web frontend is a [NiceGUI](https://nicegui.io/) single-page application. It exposes
the following tabs (visibility depends on the user's role):

| Tab                  | Roles                | Description                                                                                                          |
| -------------------- | -------------------- | -------------------------------------------------------------------------------------------------------------------- |
| Release Check        | `readwrite`          | Run a release check interactively, with the same options as `my-cli releases check`, and stream live execution logs. |
| Get Latest Release   | `readwrite`          | Look up the latest release for a given project key / release prefix.                                                 |
| Tools Management     | `readwrite`          | Start/stop the PSRV, monitor its health, and trigger Java/PSRV updates.                                              |
| History              | `readwrite`, `read`  | Browse past release-check executions, including the full report and captured logs.                                   |

The web entrypoint is `app.web.main:run_web` (registered as the `my-web` script).

## Project Structure

The codebase lives under the top-level `app/` package, organised into three layers:

```
app/
├── cli/         # Typer entrypoint and CLI commands
│   └── main.py
├── web/         # NiceGUI frontend
│   ├── main.py             # NiceGUI app, routing, role-aware tabs
│   ├── auth_routes.py      # Entra ID /login redirect
│   ├── middleware.py       # Auth middleware
│   ├── tabs/               # Top-level UI tabs
│   │   ├── release_check.py
│   │   ├── latest_release.py
│   │   ├── tools_management.py
│   │   └── history.py
│   └── components/         # Reusable widgets
│       ├── release_check_form.py
│       ├── tools_update.py
│       └── psrv_control.py
└── logic/       # Shared core (used by both CLI and web)
    ├── release_checker.py  # Orchestrates a full release-check run
    ├── clients/            # Thin wrappers around external SDKs (Jira, ...)
    ├── config/             # Pydantic settings (env-driven)
    ├── enums/              # Domain enums (e.g. Jira custom fields)
    ├── exceptions/         # Custom exception types
    ├── models/             # Dataclasses / Teams card models
    ├── services/           # Domain services
    │   ├── auth.py             # Entra ID OAuth2 / token exchange
    │   ├── database.py         # SQLAlchemy session / engine
    │   ├── history.py          # Execution history persistence
    │   ├── java.py             # Java JDK install/update
    │   ├── jira.py             # Jira release/ticket operations
    │   ├── ldap.py             # LDAP user lookups
    │   ├── psrv.py             # PSRV lifecycle and sync
    │   ├── release_report.py   # PrettyTable + Teams card report builder
    │   ├── teams.py            # Power Automate workflow integration
    │   └── mock_services.py    # In-memory mocks used in DEMO_MODE
    └── utils/              # Logger, path helpers, file manager, etc.
```

The end-to-end orchestration of a release check lives in
[`app.logic.release_checker.ReleaseChecker`](app/logic/release_checker.py); both the CLI and
the web tab build a `ReleaseCheckerConfig`, invoke `check_async()`, and render the resulting
report.

Persistence uses [SQLAlchemy](https://www.sqlalchemy.org/) on top of SQLite, with the
database path configured by `DATABASE_URL`.

Tests live under `tests/`, mirroring the `app/` layout, and run with `pytest`
(`pytest-asyncio` for async tests and `pytest-mock` for mocking).

## Deployment

This project runs on the `dashupgrade` server.

1. SSH into `dashupgrade`.

2. Switch user:
   ```bash
   sudo su jiratoolprd -
   ```

3. Create a folder for the tool and navigate to it:
   ```bash
   mkdir $HOME/h3-releases-auto-follow-up && cd $HOME/h3-releases-auto-follow-up
   ```

4. Follow steps 2 to 6 of "Local Development Setup (with Docker)".

5. Start the frontend:
   ```bash
   docker compose --profile registry up -d
   ```

The CI pipeline (`.gitlab-ci.yml`) builds the production image and pushes it to
`${DOCKER_REGISTRY}/tools/h3-release-checker:<tag>` whenever a `vX.Y.Z` tag is created.

## Additional Information

### Scheduled Execution (Cron)

The automated reporting is handled by a cron job executing as `jiratoolprd` and pointing to
a wrapper script (`send_post.sh`) that invokes `my-cli releases check ...` inside the
container.

**Cron Configuration:**

```bash
# Monday, Tuesday, Wednesday, and Friday at 8am HKT (2am CEST)
0 2 * * 1-3,5 $HOME/h3-releases-auto-follow-up/send_post.sh

# Wednesday at 8am and 12pm CEST
0 8,12 * * 3 $HOME/h3-releases-auto-follow-up/send_post.sh
```

**Week Parity Logic**: The `send_post.sh` script enforces specific execution rules based on
week parity:
   - **Fridays**: The report is generated only on **EVEN weeks**.
   - **Mon-Thu**: The report is generated only on **ODD weeks**.

### Docker Images

The project uses multi-stage Docker builds with separate targets for development and
production:

- `development`: Includes development dependencies and enables hot-reloading.
- `production`: Minimal image for production deployment.

Both stages run as a non-root `appuser` and start with
`ENTRYPOINT ["python", "-m", "app.web.main"]`. The container listens on port **8080** and
is published on host port **14080** by `compose.yaml`.

### Environment Variables

The application is configured via environment variables loaded by
[pydantic-settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) from:

- `.env` for local development.
- `.env.docker` for Docker development/deployment (mounted into the container as `/app/.env`).

The most relevant groups are:

| Group       | Variables                                                                                                                                                                |
| ----------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Storage     | `LOG_PATH`, `FILESYSTEM_PATH`, `CACHE_PATH`                                                                                                                              |
| Database    | `DATABASE_URL`, `DATABASE_CONNECT_ARGS`                                                                                                                                  |
| Jira        | `JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_API_KEY`                                                                                                                            |
| LDAP        | `LDAP_HOST`, `LDAP_USERNAME`, `LDAP_PASSWORD`, `LDAP_BASE_DN`, `LDAP_USE_SSL`                                                                                            |
| MS Teams    | `TEAMS_WORKFLOW_HOST`, `TEAMS_WORKFLOW_API_VERSION`, `TEAMS_WORKFLOW_ID`, `TEAMS_WORKFLOW_SIGNATURE`, `TEAMS_SEND_NOTIFICATIONS`                                         |
| Lucca       | `LUCCA_HOST`, `LUCCA_API_KEY`                                                                                                                                            |
| PSRV        | `PSRV_SERVER_URL`, `PSRV_HTTP_PORT`, `PSRV_AGENT_PORT`, `PSRV_WEBSOCKET_PORT`, `PSRV_ENV`, `PSRV_SSH_PRIVATE_KEY`, `PSRV_SETUP`, `PSRV_ARTIFACTORY_HOST`, `PSRV_PACKAGING_REPOSITORY`, `PSRV_USER`, `PSRV_PASSWORD`, `PSRV_OPEN_BROWSER` |
| Dashboard   | `DASHBOARD_URL`, `DASHBOARD_HELP_URL`                                                                                                                                    |
| Demo mode   | `DEMO_MODE`                                                                                                                                                              |
| Entra ID    | `ENTRA_ENABLED`, `ENTRA_TENANT_ID`, `ENTRA_CLIENT_ID`, `ENTRA_CLIENT_SECRET`, `ENTRA_READWRITE_GROUP_ID`, `ENTRA_READ_GROUP_ID`                                          |

See `.env.example` for the canonical list and default values.

### Quality Gates

The CI pipeline runs the following on every push:

```bash
poetry run ruff check .
poetry run ruff format --check .
poetry run pytest
```

Locally, the same commands can be invoked through Poetry to mirror CI.
