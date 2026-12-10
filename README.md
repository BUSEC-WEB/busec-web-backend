# busec-web-backend

Django + DRF API for the BUSEC blog (see the PRD). Organised as vertical slices: each feature owns everything it needs in `features/<name>/`.

## Requirements

There are two ways to run the project. Pick one:

- **Everything in Docker (easiest).** You only need [Docker](https://docs.docker.com/get-docker/) with Docker Compose, and `git`. The API, PostgreSQL and MinIO all run in containers, so you don't install Python, Poetry or `make`. See [Run everything in Docker](#run-everything-in-docker).
- **API on your machine.** Docker runs only PostgreSQL and MinIO, and you run the API with:
  - Python 3.12+
  - [Poetry](https://python-poetry.org/), which installs the project's dependencies
  - `make` and `git`

Install the tools with the steps for your system below. For the Docker-only way, you need only the Docker Desktop and Git steps. Then go to [Setup](#setup).

### macOS

1. Install Apple's command line tools, which include `make` and `git`:

   ```bash
   xcode-select --install
   ```

2. Install [Homebrew](https://brew.sh) if you don't have it, then Python and pipx:

   ```bash
   brew install python@3.12 pipx
   pipx ensurepath
   ```

   Close and reopen the terminal so the new path takes effect.

3. Install Poetry:

   ```bash
   pipx install poetry
   ```

4. Install [Docker Desktop for Mac](https://docs.docker.com/desktop/setup/install/mac-install/), choosing the Apple silicon or Intel download to match your Mac. Open Docker Desktop once and wait until it says it's running. Docker Compose comes with it.

### Windows

There are two ways to work on Windows. **WSL2 is recommended**: you type exactly the same commands as on macOS, and every step in this README works as written. Command Prompt also works, with the limitations listed in [Option B](#option-b-command-prompt).

If you [run everything in Docker](#run-everything-in-docker), most of those limitations go away: you only install Docker Desktop and Git, and `make` runs inside the container. The bucket setup still needs [the Command Prompt steps](#create-the-buckets-from-command-prompt).

#### Option A: WSL2 (recommended)

WSL2 (Windows Subsystem for Linux) runs an Ubuntu system alongside Windows. With this option, every command in this README is typed in the **Ubuntu terminal**, not in PowerShell or Command Prompt.

1. Open **PowerShell as administrator** and install WSL2 with Ubuntu:

   ```powershell
   wsl --install
   ```

   Restart Windows when asked. Ubuntu then opens and asks you to create a Linux username and password.

2. Check that Ubuntu runs on WSL **version 2**:

   ```powershell
   wsl -l -v
   ```

3. Install [Docker Desktop for Windows](https://docs.docker.com/desktop/setup/install/windows-install/). In its settings:
   - **General**: turn on **Use the WSL 2 based engine**.
   - **Resources → WSL integration**: turn on integration for **Ubuntu**.

   Docker Desktop must be running whenever you use `docker` in Ubuntu. You don't install Docker inside Ubuntu.

4. In the **Ubuntu terminal**, install Python, pipx, `make` and `git`:

   ```bash
   sudo apt update
   sudo apt install -y python3 python3-venv python3-pip pipx make git
   pipx ensurepath
   ```

   Check that `python3 --version` shows 3.12 or later; recent Ubuntu versions include it. Close and reopen the terminal.

5. Install Poetry, still in Ubuntu:

   ```bash
   pipx install poetry
   ```

6. Clone the repository **inside Ubuntu** (for example in `~/projects`), not under `/mnt/c/`. Files on the Windows drive are much slower from WSL2, and the dev server may not reload when you save. Cloning inside Ubuntu also keeps Linux line endings.

7. To use VS Code, install the **WSL** extension, then run `code .` from the project folder in Ubuntu. VS Code opens connected to WSL2.

Windows browsers reach the API and the MinIO console at `localhost`, as in the links below.

#### Option B: Command Prompt

The app itself runs on Windows: none of its dependencies need Linux. The tooling around it was written for macOS and Linux, so with Command Prompt:

- **No `make`.** Windows doesn't include it. Wherever this README says `make ...`, type the full commands from [Commands without make](#commands-without-make) instead.
- **Some commands are different.** Use `copy .env.example .env` instead of `cp .env.example .env`. Don't copy the `# ...` comments at the end of command lines: Command Prompt doesn't treat them as comments.
- **The bucket setup commands don't work as written**, because they use Linux shell quoting. Use [Create the buckets from Command Prompt](#create-the-buckets-from-command-prompt) instead.
- **It isn't Linux.** File names aren't case sensitive on Windows, but they are on the server, so a wrong-case import can work for you and fail in CI.
- **Docker Desktop still uses WSL2** behind the scenes to run the containers, so WSL2 is installed either way.

Install the tools:

1. Install [Python 3.12 or later](https://www.python.org/downloads/windows/) with the python.org installer. On its first screen, tick **Add python.exe to PATH**.

2. Install [Git for Windows](https://git-scm.com/downloads/win).

3. Open **Command Prompt** and install pipx, then Poetry:

   ```bat
   py -m pip install --user pipx
   py -m pipx ensurepath
   ```

   Close and reopen Command Prompt, then:

   ```bat
   pipx install poetry
   ```

4. Install [Docker Desktop for Windows](https://docs.docker.com/desktop/setup/install/windows-install/) and keep the default **Use the WSL 2 based engine** setting. Docker Desktop must be running whenever you use `docker`.

##### Commands without make

Run these from the project folder. Each one does the same as the `make` command in the first column.

| Instead of | Type |
| --- | --- |
| `make run` | `poetry run python manage.py runserver` |
| `make test` | `poetry run pytest` |
| `make coverage` | `poetry run coverage run -m pytest && poetry run coverage report` |
| `make lint` | `poetry run ruff check --fix . && poetry run ruff format . && poetry run mypy .` |
| `make migrate` | `poetry run python manage.py migrate` |
| `make seed PASSWORD=<pick-one>` | `poetry run python manage.py seed --password <pick-one>` |

### Check the tools

In the macOS terminal or the Ubuntu terminal (WSL2):

```bash
python3 --version          # 3.12 or later
poetry --version
docker --version
docker compose version
make --version
```

In Command Prompt:

```bat
python --version
poetry --version
docker --version
docker compose version
```

If Poetry picks an older Python, point it at 3.12 from the project folder: `poetry env use python3.12` on macOS and WSL2, or `poetry env use <path to python.exe>` in Command Prompt (`py -3.12 -c "import sys; print(sys.executable)"` prints the path).

## Setup

Start by copying the example settings and filling in your values (`copy` instead of `cp` in Command Prompt):

```bash
cp .env.example .env
```

### Run everything in Docker

```bash
docker compose up -d               # API, PostgreSQL and MinIO
```

The first run builds the API image, which takes several minutes. Later runs start in seconds. Then create the buckets once (see [Create the buckets](#create-the-buckets-once)).

- The API runs the migrations each time it starts, then serves on <http://localhost:8000>.
- Your project folder is mounted into the container, so when you save a file, the server reloads on its own.
- Run any other command inside the container with `docker compose exec api <command>`:

  ```bash
  docker compose exec api make seed PASSWORD=<pick-one>      # dev data
  docker compose exec api make test                          # tests
  docker compose exec api make lint                          # ruff and mypy
  docker compose exec api python manage.py createsuperuser   # admin account
  docker compose exec api python manage.py makemigrations <slice>
  docker compose logs -f api                                 # the server's output
  ```

  These work in Command Prompt too, because `make` runs inside the container.
- **After `pyproject.toml` or `poetry.lock` changes** (someone added a dependency), rebuild the image: `docker compose up -d --build`.
- The `.env` is the same for both ways of running. Inside the container, `localhost:5432` and `localhost:9000` are forwarded to the database and MinIO containers, so file links still use `localhost:9000`, which your browser can open.

### API on your machine

```bash
docker compose up -d database minio   # only PostgreSQL and MinIO (create the buckets once, see below)
poetry install                        # runtime and dev dependencies
make migrate                          # create the database tables
make seed PASSWORD=<pick-one>         # dev data: test_executive, test_journalist, sample posts
make run                              # API on http://127.0.0.1:8000
```

Name the two services in `docker compose up`, or the API container starts too and takes port 8000. If it's already running, stop it with `docker compose stop api`.

### Links

Either way, the API is at port 8000:

- Swagger UI: <http://127.0.0.1:8000/api/docs/> (click **Authorize** and paste an access token from `POST /api/v1/accounts/login/`)
- Admin: <http://127.0.0.1:8000/admin/> (create an account with `poetry run python manage.py createsuperuser`)
- Health check: <http://127.0.0.1:8000/api/health/> (for uptime monitoring; returns 503 if the database is down)
- API schema: <http://127.0.0.1:8000/api/schema/>

## Local services

[docker-compose.yml](docker-compose.yml) runs the services needed for development. It is not for production. The API's image is built from the [Dockerfile](Dockerfile), which is also for development only.

| Service | Container | Address |
| --- | --- | --- |
| API (Django) | `busec-api` | <http://localhost:8000> |
| PostgreSQL 16 | `busec-database` | `localhost:5432` (user `developer`, database `postgres`) |
| MinIO S3 API | `busec-minio` | `localhost:9000` |
| MinIO web console | `busec-minio` | <http://localhost:9001> |

Compose reads these from your `.env`, and refuses to start if one is missing:

- `POSTGRES_PASSWORD`: must be the same password as in `DATABASE_CONNECTION_STRING`.
- `S3_ACCESS_KEY` and `S3_SECRET_KEY`: become MinIO's admin user and password (the password needs at least 8 characters). Sign in to the web console with them.

```bash
docker compose up -d                  # start everything
docker compose up -d database minio   # start only PostgreSQL and MinIO
docker compose ps                     # check what's running
docker compose stop                   # stop, keeping your data
```

Data lives in Docker volumes and survives restarts. `docker compose down -v` **deletes** the database and every uploaded file. PostgreSQL applies `POSTGRES_PASSWORD` only when its volume is first created, so changing it later doesn't change the password of an existing database.

If a port is already in use, stop the other container or service that holds 8000, 5432, 9000 or 9001. `docker ps` lists containers from other projects that may be holding them.

### Create the buckets (once)

The app never creates buckets, and uploads fail until they exist. With the services running, run these from the project root in the macOS terminal, or the Ubuntu terminal on Windows (WSL2). In Command Prompt, use [the steps below](#create-the-buckets-from-command-prompt) instead. The bucket names must match the `S3_*_BUCKET` values in your `.env`; change them in the commands if yours differ.

1. Sign the MinIO client (`mc`, included in the container) in. It reads the credentials from the container, so you don't type them:

   ```bash
   docker compose exec minio sh -c 'mc alias set local http://localhost:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD"'
   ```

2. Create the three buckets. New buckets are private:

   ```bash
   docker compose exec minio mc mb --ignore-existing local/busec-blog-magazines local/busec-blog-cover-images local/busec-blog-public-media
   ```

3. Allow public reads on `busec-blog-public-media` **only** (ADR-008):

   ```bash
   docker compose exec minio sh -c 'cat > /tmp/public-read.json <<JSON
   {"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"AWS":["*"]},"Action":["s3:GetObject"],"Resource":["arn:aws:s3:::busec-blog-public-media/*"]}]}
   JSON
   mc anonymous set-json /tmp/public-read.json local/busec-blog-public-media'
   ```

   This lets anyone download a file whose address they have, but not list the bucket. Don't use `mc anonymous set download`, which also allows listing.

4. Check the result. It should show a single `s3:GetObject` rule:

   ```bash
   docker compose exec minio mc anonymous get-json local/busec-blog-public-media
   ```

Leave `busec-blog-magazines` and `busec-blog-cover-images` private: the API hands out signed links for them.

#### Create the buckets from Command Prompt

Command Prompt can't run the commands above, because of their Linux shell quoting. Instead, open a Linux shell **inside the MinIO container** and run the same steps there.

1. From the project folder, with the services running:

   ```bat
   docker compose exec minio sh
   ```

   The prompt changes to the container's shell.

2. Type these lines in that shell, one at a time. The policy file (from `cat` to `JSON`) is pasted as one block:

   ```sh
   mc alias set local http://localhost:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD"
   mc mb --ignore-existing local/busec-blog-magazines local/busec-blog-cover-images local/busec-blog-public-media
   cat > /tmp/public-read.json <<JSON
   {"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"AWS":["*"]},"Action":["s3:GetObject"],"Resource":["arn:aws:s3:::busec-blog-public-media/*"]}]}
   JSON
   mc anonymous set-json /tmp/public-read.json local/busec-blog-public-media
   mc anonymous get-json local/busec-blog-public-media
   ```

   The last line should show a single `s3:GetObject` rule.

3. Type `exit` to return to Command Prompt.

## Environment variables

Read and validated in `shared/env.py` (the app fails at startup if one is invalid). See `.env.example`.

| Variable | Purpose |
| --- | --- |
| `DATABASE_CONNECTION_STRING` | PostgreSQL connection URL |
| `POSTGRES_PASSWORD` | Password for the local PostgreSQL container (used by Docker Compose only) |
| `DEBUG` | Django debug mode |
| `SECRET_KEY` | Django secret key |
| `ALLOWED_HOSTS` | Allowed host names |
| `CORS_ALLOWED_ORIGINS` | Origins allowed by CORS |
| `SECURE_MODE` | `true` in production: HTTPS redirect, secure cookies, HSTS (default `false`) |
| `S3_ENDPOINT` | S3-compatible storage host and port, no scheme (MinIO in dev, e.g. `localhost:9000`) |
| `S3_SECURE` | `true` to connect over HTTPS (default `true`) |
| `S3_ACCESS_KEY` / `S3_SECRET_KEY` | Storage credentials |
| `S3_MAGAZINE_BUCKET` | Bucket for e-magazine PDFs |
| `S3_COVER_IMAGE_BUCKET` | Bucket for cover images |
| `S3_PUBLIC_MEDIA_BUCKET` | Public-read bucket for inline post images and committee photos |

Uploads go to these buckets through django-storages; the buckets must already exist. A model field picks a bucket by its `STORAGES` alias with `shared.storage.StorageAlias("magazine_pdfs")`. File URLs are signed and expire after an hour, except in `public_media`, whose bucket allows public reads and whose URLs are permanent (ADR-008).

Never commit `.env`.

## Tests and checks

```bash
make test        # every test, with pytest
make coverage    # tests plus coverage report (fails under 70%)
make lint        # ruff fix + format, then mypy; run before pushing
poetry run python manage.py makemigrations --check --dry-run   # no missing migrations
```

CI (`.github/workflows/ci.yml`) runs ruff, mypy, the migrations check and the tests with coverage on pushes and pull requests to `development` and `dev-onuchukwu`.

Tests use pytest. Shared fixtures live in the root `conftest.py`: `api_client`, `journalist`, `executive`, and `auth_client(user)` (a client signed in with a real JWT). Each slice builds test data with factory-boy factories in its `factories.py`.

Migrations are excluded from ruff formatting and from the `RUF012` rule. Don't edit merged migrations.

## Layout

``` text
config/           settings and root urls
conftest.py       pytest fixtures shared by every slice
docs/
  decisions.md    architecture decisions (ADRs)
shared/           core building blocks, used by every slice
  env.py          reads and validates .env (add new env keys here)
  models.py       TimeStampedModel, SoftDeleteModel
  permissions.py  IsExecutive, IsJournalistOrExecutive, IsAuthorOrExecutive
  exceptions.py   one error format; InvalidTransition (409)
  pagination.py   StandardPagination
  views.py        health check (database check, cached for 5 seconds)
  management/     DevelopmentCommand base (DEBUG-only commands)
features/
  accounts/       staff users, roles, JWT auth
  content/        articles, poems, literature, editorial workflow
  magazine/       e-magazine issues
  committee/      committee members by tenure year
  newsletter/     subscriber signup
```

The reasons behind the structure are in [docs/decisions.md](docs/decisions.md).

## Slice folder convention

Every slice in `features/<slice>/` uses the same files. Create a file when you need it.

``` text
features/<slice>/
  models.py        data, plus behaviour that belongs to a single row
  services.py      business rules and state changes (e.g. submit, publish); no HTTP
  serializers.py   request validation and response shape; status fields are read-only
  views.py         thin: permissions, call a service, return a response
  permissions.py   rules specific to this slice, built on shared/permissions.py
  urls.py          the slice's router, mounted at /api/v1/<slice>/
  factories.py     factory-boy test data builders
  management/      slice-owned management commands
  migrations/
  tests/
    test_models.py
    test_services.py
    test_api.py    endpoints and permissions
```

A slice imports only from itself, `shared/` and `features/accounts` (see ADR-002). The PRD requirements for a slice are listed at the top of its `models.py`.

## Working on a slice

1. Write the model in `models.py`, then run `poetry run python manage.py makemigrations <slice>` and `make migrate`.
2. Put business rules in `services.py`. Change statuses only there, through action endpoints (ADR-003).
3. Write the serializer, then the view (`viewsets.ModelViewSet` covers CRUD).
4. Register viewsets on the `router` in the slice's `urls.py`. It's already mounted at `/api/v1/<slice>/`.
5. Add tests in `features/<slice>/tests/`. Copy the samples: `features/content/tests/test_models.py`, `test_services.py`, and the `test_me_*` tests in `features/accounts/tests/test_api.py`. Then check the endpoint in Swagger.

Defaults already set in `config/settings.py`: JWT auth, every endpoint requires login unless the view sets `permission_classes = [AllowAny]` (public reader endpoints), pagination (`shared.pagination.StandardPagination`, 20 per page, `?page_size=` up to 100), filtering with `filterset_fields`, CORS origins from `.env`, a `newsletter` throttle rate (use `throttle_scope = "newsletter"`), and `MAX_IMAGE_UPLOAD_BYTES` (5 MB, the cap for every image upload, ADR-020).

Errors all use one format: `{"type", "title", "status", "errors"}` (`application/problem+json`). Raise `InvalidTransition(current, target)` for a refused status change (returns 409).

Auth (`/api/v1/accounts/`): `login/`, `refresh/`, `logout/` (blacklists the refresh token), `me/`. Send `Authorization: Bearer <access>`.
