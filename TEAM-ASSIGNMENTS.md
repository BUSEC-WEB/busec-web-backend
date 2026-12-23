# Backend team assignments

Who builds what, and the decisions everyone must follow so the slices fit together. Read this alongside the [PRD](BUSEC%20Blog%20PRD.md), the [README](README.md) and the [architecture decisions](docs/decisions.md).

Reviewer for every PR: **Daniel** (backend lead).

Last updated: 2026-12-08.

| Who | Slice | GitHub |
| --- | --- | --- |
| Greatness (co-lead) | Content workflow and media | @Greatness0123 |
| David | Magazine, then newsletter | @Oshila |
| Jesutofunmi | Step 0 part 2 (Pillow and the resize helper), then committee, then the permission matrix tests | @Tofsonline |
| To be assigned | Deployment | |

---

## 1. Where things stand

Already on `development`, so don't rebuild it:

- Django + DRF, PostgreSQL, Swagger at `/api/docs/`. Each slice is already mounted at `/api/v1/<slice>/`.
- Accounts: the `User` model with roles `journalist`, `executive` and `site_admin`; JWT login, refresh, logout and `me/`.
- `shared/`: `TimeStampedModel`, `SoftDeleteModel`, permissions (`IsExecutive`, `IsJournalistOrExecutive`, `IsAuthorOrExecutive`), one error format, `InvalidTransition` (returns 409), pagination, health check, `StorageAlias`.
- Content: the `Post` model, and `submit`, `publish` and `send_back` in `features/content/services.py`. **No API yet.**
- Magazine: the `MagazineIssue` model. **No API yet.**
- Committee and newsletter: empty, except a list of the PRD's requirements at the top of `models.py`.
- Tests: pytest, factory-boy factories, shared fixtures in `conftest.py`, and a CI coverage gate of 70%.
- The `public_media` storage alias and the `S3_PUBLIC_MEDIA_BUCKET` env variable, with tests in `shared/tests/test_storage.py`. CI sets the variable (PR #6).
- ADR-008 to ADR-017 in `docs/decisions.md`, and this file (PR #6).
- Docker Compose for local PostgreSQL and MinIO, with setup steps in the [README](README.md#local-services).
- ADR-004 marked final, and ADR-018 (executives can unpublish a post).

Start your branch from the latest `development`, so you have the local setup and the final rules.

---

## 2. Rules everyone follows

These come from [AGENTS.md](AGENTS.md) and the ADRs. Reviews check them.

#### Git and PRs

- Work on your own branch, never on `main` or `development`. Open PRs into `development`.
- Commit small and often, with at most 16 files per commit.
- Fill in the [PR template](.github/pull_request_template.md) completely. Run `make lint` and `make coverage` before pushing.
- Never commit `.env` or secrets. Never use `--no-verify`, force push, or `git reset --hard` on shared branches.
- Never edit a migration that has been merged, CI config, or `AGENTS.md`.
- Never make a failing test pass by changing its assertion. Report the failure instead.

#### Code

- **Stay in your slice** (ADR-002). A slice imports only from itself, `shared/` and `features/accounts`. If two slices need the same code, it goes in `shared/`: ask Daniel first.
- **Tests that cover several slices call endpoints by URL** (ADR-019), never by importing another slice's code. Calling a URL is what a real client does, so it doesn't break the slice rule.
- **Touch only your slice's folder.** Changes to `config/`, `shared/`, `pyproject.toml` or `conftest.py` need Daniel's OK first.
- **No new dependencies** beyond the approved ones in [section 3.7](#37-dependencies).
- **Don't invent features, fields or rules.** If something isn't covered here, in the PRD or in an ADR, ask before building it.
- **Follow the slice folder convention** in the README: `models.py`, `services.py`, `serializers.py`, `views.py`, `permissions.py`, `urls.py`, `factories.py`, `tests/`.
- **Status changes only through action endpoints** (ADR-003). `status` is read-only on every serializer, and transitions live in `services.py`.
- **Public reader endpoints** set `permission_classes = [AllowAny]`. Everything else requires login by default.
- **Executive-only actions** use `shared.permissions.IsExecutive`. Hiding a button on the frontend isn't enough; the backend must refuse.
- **Errors use the shared format.** Don't build custom error responses.
- **Each slice writes its own tests and factories** in `features/<slice>/tests/` and `features/<slice>/factories.py`.
- **Register every model in Django admin** so the site admin can fix data without a developer.
- **Check your endpoints in Swagger** (`/api/docs/`) before asking for review. Swagger is how we agree the API shape with the frontend team (Demi, Mayor).

---

## 3. Decisions (enforce these)

These were decided by the backend lead and are recorded with their reasons as ADR-008 to ADR-020 in [docs/decisions.md](docs/decisions.md). Build exactly to them. If one turns out to be wrong in practice, raise it with Daniel instead of working around it unknowingly.

### 3.1 Cross-slice

| Topic | Decision |
| --- | --- |
| Public images | A new **public** S3 bucket, storage alias `public_media`, env var `S3_PUBLIC_MEDIA_BUCKET`. URLs are permanent, not signed. Used for images inside posts and for committee photos. |
| Private files | The existing `cover_images` and `magazine_pdfs` buckets stay private, with signed URLs that expire after 1 hour (ADR-007). |
| Image processor | **Pillow** is the system's only image processor (ADR-009). Don't add another image library. |
| Image compression | Done in the backend with Pillow when an image is uploaded: resize to at most **1600px wide** and preserve the source format. JPEG and WebP use quality **80**; PNG remains lossless and is optimized; other supported formats use Pillow's format-specific defaults. Files that aren't real images are rejected. The resize helper lives in `shared/` because content and committee both use it. Cover images, inline images and committee photos all go through it. |
| Image size cap | One cap for **every** image upload: **5 MB**, read from `settings.MAX_IMAGE_UPLOAD_BYTES` (already in `config/settings.py`). Larger files are refused with a validation error before Pillow opens them. Never hard-code a limit in a slice (ADR-020). Magazine PDFs keep their own 25 MB cap (section 3.5). |
| Alt text | Required whenever an image is set (see content and media below). |
| Soft delete | Used for posts **and** magazine issues (`shared.models.SoftDeleteModel`). |

### 3.2 Content (§5.1, §5.2)

| Topic | Decision |
| --- | --- |
| Categories | A `Category` model (`name`, `slug`) managed in Django admin. `Post.category` becomes a foreign key to it, replacing the current free-text field. |
| Body format | Stored as **HTML** and **cleaned on save with nh3**. Only safe formatting tags are allowed; `<script>`, event handlers and similar are removed. Line breaks and spacing in poems and literature must survive cleaning. |
| URLs | Every post gets a `slug`, made from the title and **unique across all posts**. It updates while the post is a draft and **never changes once the post has been published**, even if it is later unpublished and sent back to draft. Public endpoints look posts up by slug. |
| Editing | Journalists edit only their own posts, and only while in draft. Once submitted, a post is locked; if an executive sends it back, it returns to draft and the author can edit again. Executives edit any post in any status, including published (ADR-004, final). |
| Unpublish | **Executives only**, and only from published (anything else is a 409). The post returns to **submitted**, keeping its `slug` and `publish_date`, and `featured` is cleared. Executives then edit and republish it, or send it back to the author. Posts only (ADR-018). |
| Removing a post | Soft delete, which an executive can restore (ADR-005). Use unpublish to take a post down temporarily and fix it. |
| Featured | Only executives can set or clear `featured`. |

### 3.3 Media (§4.1)

| Topic | Decision |
| --- | --- |
| Images inside posts | Stored in the `public_media` bucket, through a `Media` model in the content slice: `file`, `uploaded_by`, `alt_text`, timestamps. |
| Alt text | `Media.alt_text` is required. `Post.cover_alt_text` is required whenever `cover_image` is set. |
| Who uploads | Journalists and executives. |

### 3.4 Committee (§5.4)

| Topic | Decision |
| --- | --- |
| Tenure | Stored as the **start year**, an integer (e.g. `2025`). The API also returns a label, `"2025/2026"`. Filter with `?tenure_year=2025`. |
| Photo | Stored in the `public_media` bucket under `committee/`, compressed with the shared Pillow helper. |
| Position | Free text. |
| Order | An integer `display_order` set by the executive (1 comes first). Members with the same number are sorted by name. |
| Bio | Optional, at most 500 characters. |
| Who manages | Executives add, edit and remove members. Readers see the public list. |

### 3.5 Magazine (§5.3)

| Topic | Decision |
| --- | --- |
| Who manages | **Executives only.** An issue is public as soon as it's saved; there's no review workflow. |
| PDF size | At most **25 MB**. The API rejects larger files with a clear error. The editorial team compresses PDFs before uploading. |
| Delete | Soft delete. A deleted issue leaves the archive but can be restored, and the PDF stays in storage. |

### 3.6 Newsletter (§5.5, NDPA)

| Topic | Decision |
| --- | --- |
| Signup | Email required, name optional, `consent: true` required. |
| Duplicates | Always the **same success message**. No second row is created. An email that had unsubscribed is re-subscribed. |
| Invalid email | Returned as a validation error in the shared error format. |
| Consent | Store `consented_at` (timestamp) and `consent_version` (for example `"2026-11"`). |
| Spam | The existing `newsletter` throttle (5 per hour) **plus a honeypot field**. If the honeypot is filled, reply with success but save nothing. |
| Unsubscribe | A **signed link per subscriber**, made with Django's built-in `django.core.signing`. One click marks the subscriber unsubscribed. Subscribers are never deleted. |
| Export | Executive-only **CSV of active subscribers only**, with columns `email, name, subscribed_at, unsubscribe_url`. |
| Opt-in | **Single opt-in** for the MVP. The site sends no email. |

### 3.7 Dependencies

| Package | Status | Added in |
| --- | --- | --- |
| `Pillow` | Approved | Step 0 |
| `nh3` | Approved | Content PR 1 |
| `gunicorn` | Approved | Deployment |
| `whitenoise`, `sentry-sdk` | Not approved | |

Anything else needs Daniel's approval first.

---

## 4. Who can do what (the permission matrix)

This is the contract the backend enforces and the permission matrix tests check (Permission matrix tests verify that each user role can perform only the actions it is allowed to do and is blocked from everything else across the application).

- "Reader" means not signed in.
- "Own draft" means the journalist is the post's author and the post is a draft.
- Expected refusals: **401** when not signed in on a staff endpoint, **403** when signed in with the wrong role, **409** for a status change that isn't allowed. A journalist editing their own post after submitting it gets **403**.

| Action | Reader | Journalist | Executive | Site admin |
| --- | --- | --- | --- | --- |
| Read published posts, issues, committee | ✅ | ✅ | ✅ | ✅ |
| Subscribe / unsubscribe (newsletter) | ✅ | ✅ | ✅ | ✅ |
| Create a post | 401 | ✅ | ✅ | 403 |
| Edit a post | 401 | own draft only | ✅ any | 403 |
| Submit a post | 401 | own draft only | ✅ | 403 |
| Publish / send back a post | 401 | 403 | ✅ | 403 |
| Unpublish a post | 401 | 403 | ✅ | 403 |
| Set or clear featured | 401 | 403 | ✅ | 403 |
| Delete / restore a post | 401 | 403 | ✅ | 403 |
| See drafts and submitted posts | 401 | own only | ✅ all | 403 |
| Upload an image inside a post (Media) | 401 | ✅ | ✅ | 403 |
| Create / edit / delete a magazine issue | 401 | 403 | ✅ | 403 |
| Create / edit / delete a committee member | 401 | 403 | ✅ | 403 |
| Export subscribers | 401 | 403 | ✅ | 403 |
| Manage accounts and categories | Django admin only, as site admin | | | |

The "Manage accounts and categories" row is done through Django admin, which only the site admin can use, not through the API.

---

## 5. Order of work

```text
Step 0 part 1          ──► Greatness: content PR 1 ──► content PR 2 ──► content PR 3 (media, needs part 2)
                       └──► Jesutofunmi: step 0 part 2 ──► committee ──► permission matrix (as slices merge)
David: magazine ──► newsletter        (doesn't need step 0)
Deployment: runs alongside, owner to be assigned
```

Content PR 1 goes first among the content work: the frontend has been waiting on it since M2.

### Step 0: shared setup

Shared files are handled here, in one place, so that two people don't edit them at once. Greatness and Jesutofunmi start their image work only after it's merged.

Part 1, done by Daniel and merged into `development` (PR #6):

- [x] `shared/env.py` and `.env.example`: add `S3_PUBLIC_MEDIA_BUCKET` (required, like the other buckets).
- [x] `config/settings.py`: add the `public_media` entry to `STORAGES`, with unsigned, permanent URLs (`querystring_auth: False`) for this bucket only.
- [x] Tests in `shared/tests/test_storage.py`: `public_media` points at the configured bucket and its URLs are unsigned, while `cover_images` and `magazine_pdfs` stay signed.
- [x] Add `S3_PUBLIC_MEDIA_BUCKET` to the CI env in `.github/workflows/ci.yml`.
- [x] Record the decisions as ADR-008 to ADR-017 in `docs/decisions.md`, and update the README env table.
- [x] Open the PR from `dev-onuchukwu` into `development` and merge it.

Part 2, owned by **Jesutofunmi** (assigned 2026-11-28), one small PR before the committee work:

- [ ] Add `Pillow` to `pyproject.toml` and `poetry.lock`.
- [ ] Add the image resize helper to `shared/` (1600px maximum width; preserve source format, using quality 80 for JPEG/WebP and lossless optimization for PNG; reject files that aren't images and files over `settings.MAX_IMAGE_UPLOAD_BYTES` before opening them), with tests in `shared/tests/`.

**Everyone**, to set up your own machine:

1. Add these to your local `.env`, copying the lines from `.env.example`:
   - `S3_PUBLIC_MEDIA_BUCKET`: the app won't start without it.
   - `POSTGRES_PASSWORD`: Docker Compose won't start without it. Use the same password in `DATABASE_CONNECTION_STRING`.
2. Start PostgreSQL and MinIO with `docker compose up -d`.
3. Create the three buckets once and make `public_media`'s bucket public-read, following [Create the buckets](README.md#create-the-buckets-once) in the README.

---

## 6. Assignments

### Greatness: content workflow and media

Folder: `features/content/`. The biggest slice, and it blocks the frontend, so ship it as three PRs.

#### PR 1: staff workflow

- [ ] Add the `Category` model and register it in admin. Change `Post.category` to a foreign key. A new migration handles any existing free-text values.
- [ ] Add `slug` to `Post`: unique across all posts, made from the title, updates only while the post is a draft that has never been published, handles clashes between posts with the same title.
- [ ] Add `cover_alt_text` to `Post`, required whenever `cover_image` is set.
- [ ] Add `nh3` and clean `body` on save. Test that `<script>` is removed **and** that poem line breaks and spacing survive.
- [ ] Serializers: `status`, `author`, `publish_date` and `slug` are read-only (ADR-003).
- [ ] Staff `PostViewSet`: list, create, retrieve and update, with the permissions in [section 4](#4-who-can-do-what-the-permission-matrix). Journalists see their own posts; edit only their own drafts.
- [ ] Enforce the edit lock (ADR-004) in `features/content/permissions.py`: `shared.permissions.IsAuthorOrExecutive` plus a draft-only check for journalists. Test that the author is refused once the post is submitted or published, can edit again after it's sent back, and that executives can edit in every status.
- [ ] Action endpoints calling `services.py`: `submit/`, `publish/`, `send-back/` and `unpublish/` (paths from ADR-003), plus executive-only feature/unfeature and restore.
- [ ] **Unpublish** (ADR-018): add `unpublish` to `services.py` beside the other three, and an executive-only `unpublish/` endpoint. It moves published → submitted, clears `featured`, and keeps `slug` and `publish_date`. Update the workflow diagram at the top of `services.py`.
  - **Careful:** `_move` checks only the target status. Just allowing published → submitted would let `submit` take a live post down, and let `unpublish` accept a draft. Check the starting status in both.
  - [ ] Tests: unpublishing a draft or submitted post returns 409; `submit` on a published post still returns 409; a journalist, including the author, gets 403; `featured` is cleared; `slug` and `publish_date` survive unpublish and republish.
- [ ] Delete: executive-only soft delete (ADR-005).
- [ ] Filters: `type`, `category`, `status`, `featured`.
- [ ] Register `Post` in admin.
- [ ] Tests: models, services and API, covering every role.

#### PR 2: public read endpoints (`AllowAny`, published posts only, never deleted ones)

- [ ] Listing by type: articles, poems, literature.
- [ ] Single post by slug.
- [ ] Featured posts.
- [ ] Browse by category, plus a public list of categories for the frontend's menu.
- [ ] Image fields return URLs the frontend can use directly. The cover is a signed URL; inline images already have permanent URLs.
- [ ] Tests: drafts, submitted and deleted posts never appear publicly, and an unpublished post leaves the lists and returns 404.

#### PR 3: media upload

- [ ] `Media` model in the content slice, using the `public_media` bucket: `file`, `uploaded_by`, `alt_text` (required).
- [ ] Upload endpoint for journalists and executives, returning the permanent URL for the editor to insert.
- [ ] Validation: images only, at most 5 MB (`settings.MAX_IMAGE_UPLOAD_BYTES`, ADR-020); resize with the shared helper.
- [ ] Apply the shared resize helper to `Post.cover_image` uploads too.
- [ ] Register in admin; add tests.

### David: magazine, then newsletter

Folders: `features/magazine/`, `features/newsletter/`. Magazine needs nothing from step 0, so start there.

#### PR 1: magazine (`features/magazine/`)

- [ ] Make `MagazineIssue` use `SoftDeleteModel` (new migration; never edit the existing ones).
- [ ] Reject PDFs over 25 MB, and files that aren't PDFs, with a clear error.
- [ ] Serializers: `cover` and `pdf` returned as signed URLs. The signed `pdf` URL is the download fallback the PRD asks for.
- [ ] Public (`AllowAny`): archive list (newest issue first) and single issue.
- [ ] Executive-only: create, edit, delete (soft) and restore.
- [ ] Register in admin; factories and tests (model, API, every role).

#### PR 2: newsletter (`features/newsletter/`)

- [ ] `Subscriber` model: `email` (unique), `name` (optional), `consented_at`, `consent_version`, subscribed/unsubscribed state, timestamps.
- [ ] Public signup (`AllowAny`, `throttle_scope = "newsletter"`), with:
  - [ ] `consent: true` required;
  - [ ] the honeypot field: if it's filled, reply with success and save nothing;
  - [ ] duplicates get the same success message, and unsubscribed emails are re-subscribed;
  - [ ] invalid emails return a validation error.
- [ ] Public unsubscribe endpoint taking a signed token (`django.core.signing`). A bad or tampered token is refused.
- [ ] Executive-only CSV export of active subscribers: `email, name, subscribed_at, unsubscribe_url`.
- [ ] Register in admin; factories and tests, including throttle, honeypot, duplicates and tampered tokens.
- [ ] Agree the honeypot field's name and the unsubscribe page URL with the frontend team.

### Jesutofunmi: step 0 part 2, committee, then the permission matrix

Folder: `features/committee/`. Small and self-contained: use the content slice as the example to copy. Start with step 0 part 2 (see [section 5](#5-order-of-work)): the committee photo field and Greatness's media PR both depend on its resize helper.

#### PR 1: committee

- [ ] `Member` model: `name`, `position` (free text), `photo` (`public_media` bucket, `committee/` folder, resized with the shared helper), `tenure_year` (integer start year), `display_order` (integer), `bio` (optional, at most 500 characters), timestamps.
- [ ] Default order: `tenure_year` newest first, then `display_order`, then `name`.
- [ ] Serializer includes a read-only `tenure_label` (`"2025/2026"`).
- [ ] Public (`AllowAny`): member list with the `?tenure_year=` filter, and a list of the years that have members (for the filter dropdown).
- [ ] Executive-only: create, edit, delete.
- [ ] Register in admin; factory and tests (model, API, every role, the year filter).

#### PR 2: permission matrix tests

##### What the matrix is

The table in [section 4](#4-who-can-do-what-the-permission-matrix) says, for every action, what each of the four roles gets: reader (not signed in), journalist, executive and site admin. Each slice owner tests their own endpoints. This PR adds one test that checks the **whole table in one place**, so that a gap in permissions anywhere in the API, such as a site admin who can publish, fails CI.

Each test case is one role trying one action, checking only the **status code**. The table's ✅ becomes the exact success code (`200`, `201` or `204`), and the refusals are `401` or `403` as written. Response bodies are already tested by each slice.

##### Where it lives

`shared/tests/test_permission_matrix.py`, one file for the whole API.

##### Rules for the file

- **Call endpoints by URL** (ADR-019), using the paths shown in Swagger, for example `/api/v1/content/posts/{id}/publish/`. Never import a slice's views, serializers, services or factories.
- **Users** come from the root `conftest.py` fixtures (`api_client`, `journalist`, `executive`, `auth_client`) and `features.accounts.factories`. Importing from accounts is allowed (ADR-002). There's no site admin fixture, so build one in this file with `SiteAdminFactory`; don't edit the root `conftest.py`.
- **Everything else a row needs** (a draft post, a magazine issue, a committee member) is **created through the API**, signed in as a user who is allowed to create it. For example, a journalist `POST`s a draft before the test checks who can submit it.
- pytest-django gives every case a fresh database, so a case that succeeds (an executive publishing) doesn't affect the next one.

##### How a row is structured

One row per action and role. Each row holds:

| Field | Meaning | Example |
| --- | --- | --- |
| `action` | The section 4 action, worded the same way | `"publish a post"` |
| `role` | `reader`, `journalist`, `executive` or `site_admin` | `"site_admin"` |
| `method` | HTTP method | `"post"` |
| `path` | URL, with `{id}` or `{slug}` filled in from the setup | `"/api/v1/content/posts/{id}/publish/"` |
| `setup` | What must exist first, created through the API | a submitted post written by a journalist |
| `expected` | The status code from section 4 | `403` |

Give every case a readable id, such as `"publish a post / site_admin"`, so a failure names the exact cell in the table.

Some section 4 rows cover several endpoints: "Read published posts, issues, committee" needs one test row per endpoint. Skip "Manage accounts and categories", which happens in Django admin and not through the API.

##### Worked example: "Publish a post"

Section 4 says: reader `401`, journalist `403`, executive ✅, site admin `403`.

1. **Setup** (the same for all four cases): a journalist `POST`s a draft to `/api/v1/content/posts/`, then `POST`s to `/api/v1/content/posts/{id}/submit/`. Publishing needs a submitted post, so this setup makes sure the only thing being tested is permission, not a refused status change (`409`).
2. **Cases**, each a `POST` to `/api/v1/content/posts/{id}/publish/`:

| Case id | Client | Expected |
| --- | --- | --- |
| `publish a post / reader` | `api_client` (no token) | `401` |
| `publish a post / journalist` | `auth_client(journalist)` | `403` |
| `publish a post / executive` | `auth_client(executive)` | `200` |
| `publish a post / site_admin` | `auth_client(site_admin)` | `403` |

The journalist case checks a journalist who is **not** the author. Where section 4 says "own draft only" (edit, submit), write two journalist rows: the author, who is allowed, and another journalist, who is refused.

##### The skip rule

Write a row for every action in section 4 from the start, even when its endpoint isn't built yet.

- A row whose endpoint hasn't merged into `development` is skipped, naming the PR and owner it waits for:

  ```python
  pytest.param(..., marks=pytest.mark.skip(reason="waits for newsletter PR 2 (David)"))
  ```

- When that PR merges, remove the skip in a follow-up PR. A skip is only ever for an endpoint that doesn't exist yet.
- **Never skip a row because it fails.** A skipped failure is a permission gap that nobody can see.

##### When a row fails

A failing row means the API and section 4 disagree. Section 4 is the contract, so the code is wrong until Daniel decides otherwise.

1. **Don't change the expected value, and don't skip the row** (AGENTS.md).
2. Tell the slice owner and Daniel: the case id, the expected code and the code you got. For example: "`publish a post / site_admin`: expected 403, got 200".
3. The slice owner fixes their permission check in their own slice. You don't edit their code.
4. Only Daniel can change section 4. If it changes, the row is updated to match the new table, in the same PR as the change to section 4.

##### Checklist

- [ ] Create `shared/tests/test_permission_matrix.py`, with a site admin built from `SiteAdminFactory`.
- [ ] Write one parametrised test with a row for every action and role in section 4, structured as above, with readable case ids.
- [ ] Create each row's data through the API; import only from `features/accounts`, `shared/` and the root fixtures.
- [ ] Skip rows whose endpoints haven't merged, with the PR and owner in the reason.
- [ ] Report any failing row to its slice owner and Daniel; never change the expected value or skip it.
- [ ] Remove each skip once its endpoint merges.

### Deployment (owner to be assigned)

- [ ] Choose the backend host, production database and production S3 provider (PRD §9), all registered under the BUSEC committee email (PRD §12).
- [ ] Add `gunicorn` and the start command; run migrations on deploy.
- [ ] Decide how static files are served for the admin and Swagger pages, since `whitenoise` wasn't approved.
- [ ] Set production env: `DEBUG=false`, `SECURE_MODE=true`, `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, all `S3_*` values. Create all three production buckets.
- [ ] Staging deployment, automated database backups, and uptime monitoring on `/api/health/`.
- [ ] Pass `manage.py check --deploy`, connect the domain, HTTPS.

---

## 7. A PR is done when

- [ ] It does what its checklist above says, and nothing outside its slice.
- [ ] `make lint` and `make coverage` pass, and CI is green.
- [ ] `makemigrations --check --dry-run` reports no missing migrations.
- [ ] Every new endpoint appears correctly in Swagger and is tested for every role.
- [ ] Each decision in [section 3](#3-decisions-enforce-these) that applies is followed.
- [ ] The PR template is filled in and Daniel has approved it.

---

## 8. Still open (ask, don't guess)

- Are there existing articles or past magazine issues to migrate (PRD §14 Q7)?
- The owner of deployment.
