# syntax=docker/dockerfile:1
# Keep this syntax directive! It's used to enable Docker BuildKit

###############
# python-base #
###############
FROM python:3.13.12-slim AS python-base

# ensures that the Python output streams are sent straight to the terminal
ENV PYTHONUNBUFFERED=1 \
    # prevents python creating .pyc files
    PYTHONDONTWRITEBYTECODE=1 \
    \
    # pip
    PIP_DISABLE_PIP_VERSION_CHECK=on \
    PIP_DEFAULT_TIMEOUT=100 \
    \
    # poetry
    # https://python-poetry.org/docs/configuration/#using-environment-variables
    POETRY_VERSION=2.3.2 \
    # make poetry install to this location
    POETRY_HOME="/opt/poetry" \
    # make poetry create the virtual environment in the project's root
    # it gets named `.venv`
    POETRY_VIRTUALENVS_IN_PROJECT=1 \
    POETRY_VIRTUALENVS_CREATE=1 \
    \
    # paths
    # this is where our requirements + virtual environment will live
    PYSETUP_PATH="/opt/pysetup" \
    VENV_PATH="/opt/pysetup/.venv"

# prepend poetry and venv to path
ENV PATH="$POETRY_HOME/bin:$VENV_PATH/bin:$PATH"

################
# builder-base #
################
FROM python-base AS builder-base

ARG DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install --no-install-recommends -y \
        build-essential \
        curl \
        ssh \
    && rm -rf /var/lib/apt/lists/*

# install poetry - respects $POETRY_VERSION & $POETRY_HOME
RUN --mount=type=cache,target=/root/.cache \
    curl -sSL https://install.python-poetry.org | python3 -

# copy project requirement files here to ensure they will be cached.
WORKDIR $PYSETUP_PATH
COPY poetry.lock pyproject.toml ./

# install runtime deps - uses $POETRY_VIRTUALENVS_IN_PROJECT internally
RUN --mount=type=cache,target=/root/.cache \
    poetry install --no-root --without=dev

# add gitlab hash
RUN mkdir -p ~/.ssh
RUN ssh-keyscan -H "gitlab.hsoftware.com" >> ~/.ssh/known_hosts

###########################################
# development                             #
# Image used during development / testing #
###########################################
FROM python-base AS development

# Create a non-root user to run the app
RUN groupadd -r appuser && useradd -r -g appuser appuser

WORKDIR $PYSETUP_PATH

# copy in our built poetry + venv
COPY --from=builder-base /root/.ssh/ /home/appuser/.ssh/
COPY --from=builder-base $POETRY_HOME $POETRY_HOME
COPY --from=builder-base $PYSETUP_PATH $PYSETUP_PATH

# quicker install as runtime deps are already installed
RUN --mount=type=cache,target=/root/.cache \
    poetry install --no-root --with=dev

# will become mountpoint of our code
WORKDIR /app

# Set the ownership of the app directory to the non-root user
RUN chown -R appuser:appuser /app
RUN chown -R appuser:appuser /home/appuser/.ssh

# Switch to the non-root user
USER appuser

ENTRYPOINT ["uvicorn", "--reload", "--host", "0.0.0.0", "release_check.web.main:app"]

################################
# production                   #
# Final image used for runtime #
################################
FROM python-base AS production

# Create a non-root user to run the app
RUN groupadd -r appuser && useradd -r -g appuser appuser

COPY --from=builder-base /root/.ssh/ /home/appuser/.ssh/
COPY --from=builder-base $PYSETUP_PATH $PYSETUP_PATH
COPY ./release_check /app/release_check

WORKDIR /app

# Set permissions for the non-root user
RUN chown -R appuser:appuser /app
RUN chown -R appuser:appuser /home/appuser/.ssh

# Switch to the non-root user
USER appuser

ENTRYPOINT ["uvicorn", "--host", "0.0.0.0", "--timeout-graceful-shutdown", "1", "release_check.web.main:app"]