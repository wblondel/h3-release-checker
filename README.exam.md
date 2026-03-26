# Offline / Exam Setup

This document explains how to build and run the project **without access to the internal GitLab** (`gitlab.hsoftware.com`).

## Why is this needed?

The project depends on `lucca`, a private Python package hosted on our internal GitLab. During `docker build`, Poetry tries to fetch it — which fails outside the office network.

To solve this, we use **overlay files** that swap in a locally vendored copy of `lucca`, without modifying any of the original project files.

## Files involved

| File | Role |
|---|---|
| `vendor/lucca/` | Local clone of the `lucca` package (v0.4.0) |
| `docker/pyproject.exam.toml` | Copy of `pyproject.toml` with `lucca` pointing to `vendor/lucca/` |
| `docker/Dockerfile.exam` | Same multi-stage build, but no SSH/GitLab access required |
| `docker/compose.exam.yaml` | Compose override that uses `Dockerfile.exam` |

## Prerequisites

Make sure the following are present on the machine:

- Docker & Docker Compose
- The `vendor/lucca/` directory (already included if you copied the full project)
- A configured `.env.docker` file
- A `compose.override.yaml` file (for volumes, user mapping, SSH keys, etc.)

## How to run

### Start the app (dev mode with hot-reload)

```bash
docker compose -f compose.yaml -f docker/compose.exam.yaml -f compose.override.yaml --profile dev up --build -d
```

### Start the app (production mode)

```bash
docker compose -f compose.yaml -f docker/compose.exam.yaml -f compose.override.yaml --profile prod up --build -d
```

### View logs

```bash
docker compose --profile dev logs -f
```

### Stop the app

```bash
docker compose --profile dev down
```

## How it works

`docker/compose.exam.yaml` overrides the `build.dockerfile` field for both `app` and `app-dev` services, pointing them to `docker/Dockerfile.exam` instead of `docker/Dockerfile`.

`docker/Dockerfile.exam` copies `docker/pyproject.exam.toml` as `pyproject.toml` inside the build context, along with the `vendor/` directory. It then runs `poetry lock` to generate a fresh lockfile and installs dependencies — all without needing network access to GitLab.

## Refreshing the vendored package

If `lucca` is updated, re-clone it **from the office**:

```bash
rm -rf vendor/lucca
git clone --branch <new-tag> --depth 1 https://gitlab.hsoftware.com/bdeckmyn/lucca.git vendor/lucca
```

Then rebuild the Docker image.
