# Architecture decisions

Short records of decisions that shape the backend. Each one says what we chose, why, and what it means for day-to-day work. To change a decision, add a new entry that supersedes the old one rather than rewriting history.

ADR - Alternative Dispute Resolution.

## ADR-001: Django + Django REST Framework

**Status:** Accepted

**Context.** A staff workflow that needs login, roles and an admin panel (PRD §3, §4.1). PRD §7 weighed Django against FastAPI.

**Decision.** Django with Django REST Framework, PostgreSQL, and drf-spectacular for the OpenAPI schema (`/api/schema/`, `/api/docs/`).

**Consequences.**

- Auth, permissions, the admin panel, migrations and the ORM come built in, so time goes into BUSEC features instead.
- The React frontend talks to the API only. Django serves no pages except the admin.
- We follow Django conventions (apps, settings, management commands) rather than inventing our own.

## ADR-002: One slice per Django app, no cross-slice imports

**Status:** Accepted

**Context.** Several people work on separate features at once. Shared code that every feature reaches into causes merge conflicts and hidden coupling.

**Decision.** Each feature is a vertical slice and a Django app in `features/<slice>/` (`accounts`, `content`, `magazine`, `committee`, `newsletter`). A slice may import only from:

- itself,
- `shared/` (the core: base models, permissions, pagination, errors, settings helpers),
- `features/accounts` (users and roles are needed everywhere).

**Consequences.**

- Each slice owns its models, migrations, routes (mounted at `/api/v1/<slice>/`) and tests, so slice owners never edit root config.
- If two slices need the same thing, it moves to `shared/` instead of one slice importing the other.
- `shared/` application code imports only `accounts`. Tests in `shared/tests/` use `content.Post` as a concrete model for the abstract base models; this is the one allowed exception.
- Tests that cover several slices, such as the permission matrix, call endpoints by URL instead of importing slice code (ADR-019).
- See [Slice folder convention](../README.md#slice-folder-convention) for the files inside a slice.

## ADR-003: Status changes only through action endpoints

**Status:** Accepted

**Context.** Posts move through draft → submitted → published, or are sent back to draft (PRD §5.2). If `status` were a writable field, any update could skip review or publish without an executive.

**Decision.** `status` is read-only on every serializer. Each transition is its own action endpoint (for example `POST /api/v1/content/posts/{id}/submit/`, `publish/`, `send-back/`, and `unpublish/`, added by ADR-018) that calls a function in the slice's `services.py`.

**Consequences.**

- The allowed moves live in one place (`features/content/services.py`). A refused move raises `InvalidTransition` and returns `409 Conflict`.
- Each action carries its own permission: journalists submit, only executives publish, send back or unpublish.
- The same pattern applies to any future state machine in another slice.

## ADR-004: Journalists edit only their own drafts, executives edit anything

**Status:** Accepted and final. Answers PRD §3 and §14, open question 4.

**Context.** The PRD recommended this rule as a default and left it open. It has now been confirmed.

**Decision.**

- A journalist may edit only their own posts, and only while the post is a draft.
- Once submitted, a post is locked for its author.
- If an executive sends it back, it returns to draft and the author can edit it again.
- An executive may edit any post in any status, including published.
- Site admins manage accounts through the Django admin and have no content rights.

**Consequences.**

- Views combine `shared.permissions.IsAuthorOrExecutive` (author or executive) with a draft-only check for journalists.
- The lock is enforced on the backend (PRD §6), not only hidden in the interface.
- Changing this rule needs a new ADR that supersedes this one.

## ADR-005: Soft delete for posts

**Status:** Accepted

**Context.** Only executives may delete, and mistakes must be recoverable (PRD §5.2).

**Decision.** `Post` inherits `shared.models.SoftDeleteModel`. Deleting sets `deleted_at` instead of removing the row.

**Consequences.**

- `Post.objects` hides deleted posts everywhere, including public endpoints and related lookups. `Post.all_objects` sees everything, for restore and admin views.
- The API delete endpoint is executive-only and calls `soft_delete()`. Restoring calls `restore()`.
- Rows are never removed through the API. Permanent removal, if ever needed, is a deliberate admin or database task.

## ADR-006: JWT authentication

**Status:** Accepted

**Context.** The React app is hosted separately from the API (PRD §7, §9), so cookie sessions across domains would add CSRF and cookie-domain setup. Readers never sign in; only staff do.

**Decision.** JSON Web Tokens with `djangorestframework-simplejwt`, sent as `Authorization: Bearer <access>`.

- Endpoints: `POST /api/v1/accounts/login/`, `refresh/`, `logout/`, and `GET /api/v1/accounts/me/`.
- Access tokens last 15 minutes and refresh tokens 7 days.
- Refresh tokens rotate on every refresh, and the old one is blacklisted. Logout blacklists the current refresh token.

**Consequences.**

- Every endpoint requires a signed-in user by default. Public reader endpoints opt out with `permission_classes = [AllowAny]`.
- A stolen access token works for at most 15 minutes. A refresh token is useless after logout or rotation.
- The frontend refreshes the access token before it expires and calls `me/` to tailor the UI to the user's role.

## ADR-007: S3-compatible object storage for uploads

**Status:** Accepted. The production provider is still to be chosen. "Buckets are private" is partly superseded by ADR-008, and image compression is decided in ADR-009.

**Context.** The PRD says media should live in a managed service, not on the server (PRD §7), and notes that large e-magazine PDFs may need separate file storage (PRD §9). Hosting free tiers often have temporary disks that are wiped on redeploy.

**Decision.** Uploads go to S3-compatible buckets through `django-storages` (`storages.backends.s3.S3Storage`). In dev that is a MinIO container; in production it is any S3-compatible provider.

- Two buckets, each a named entry in `settings.STORAGES`:
  - `magazine_pdfs` (`S3_MAGAZINE_BUCKET`): `MagazineIssue.pdf`.
  - `cover_images` (`S3_COVER_IMAGE_BUCKET`): `MagazineIssue.cover` and `Post.cover_image`.
- One connection for all buckets, from `S3_ENDPOINT`, `S3_SECURE`, `S3_ACCESS_KEY` and `S3_SECRET_KEY` (validated in `shared/env.py`).
- Model fields choose a bucket by alias: `FileField(storage=StorageAlias("magazine_pdfs"))` from `shared/storage.py`.
- Buckets are private. File URLs are signed and expire after an hour.
- An upload with an existing name gets a new name; files are never silently replaced.

**Consequences.**

- Switching from MinIO to a production provider changes only env values, not code or migrations: migrations record the alias, never the bucket name or credentials.
- Any slice can store files by adding an alias to `STORAGES` and using `StorageAlias`. It doesn't need its own storage code.
- Buckets are infrastructure. They're created once in the MinIO console or the provider's dashboard; the app never creates them, and uploads fail until they exist.
- Every environment, CI included, must set the `S3_*` variables. CI uses placeholders because tests never contact storage.
- A signed URL stops working after an hour, so clients ask the API for a fresh one instead of storing it.
- Image compression and resizing (PRD §6, mobile first) are not handled by plain S3 storage. A later decision covers them if needed.

## ADR-008: A public bucket for public images

**Status:** Accepted. Partly supersedes ADR-007 ("Buckets are private").

**Context.** The rich text editor puts an image's URL straight into the post's HTML body. ADR-007's buckets are private, and their signed URLs expire after an hour, so an image saved in a body would break an hour later. Committee photos are also public and rarely change.

**Decision.**

- A third bucket, alias `public_media` (`S3_PUBLIC_MEDIA_BUCKET`), allows public reads. Its storage sets `querystring_auth: False`, so its URLs are permanent and unsigned.
- It holds images inside post bodies (through a `Media` model in the content slice) and committee photos (under `committee/`).
- `magazine_pdfs` and `cover_images` stay private, with signed URLs.

**Consequences.**

- Anything stored in `public_media` can be read by anyone with the URL. Only content that is meant to be public goes there.
- The bucket must be created with a public-read policy, in the MinIO console for dev and the provider's dashboard for production. Without that policy, the URLs return 403.
- Every environment, CI included, must set `S3_PUBLIC_MEDIA_BUCKET`.

## ADR-009: Images are compressed in the backend and need alt text

**Status:** Accepted.

**Context.** The PRD is mobile first, with pages usable in under 3 seconds on 4G (PRD §2, §6), and photos from phones are often 3–6 MB. Plain S3 storage doesn't resize images (ADR-007). The PRD also requires alt text on images (PRD §6).

**Decision.**

- **Pillow** is the system's image processor. No other image library is used.
- Uploaded images are resized with Pillow to at most 1600px wide and preserve their source format. JPEG and WebP use quality 80; PNG remains lossless and is optimized; other supported formats use Pillow's format-specific defaults. Files that aren't real images are rejected.
- The resize helper lives in `shared/`, because content and committee both use it (ADR-002). Every image upload (cover images, inline images, committee photos) goes through it.
- Uploads over the size cap are refused before processing (ADR-020).
- Alt text is required: `Post.cover_alt_text` whenever a cover image is set, and `Media.alt_text` on every inline image.

**Consequences.**

- Pillow is an approved dependency.
- The result doesn't depend on which storage provider we choose, and uploads made through Swagger or the admin get compressed too.
- The API refuses an image that has no alt text.

## ADR-010: Post categories are a model

**Status:** Accepted. Answers PRD §14, open question 6.

**Context.** Readers browse by category at launch (PRD §4.2, §5.1). A free-text `category` lets "Campus News" and "campus news" split into two categories. The next tenure must be able to manage the site without developers (PRD §2).

**Decision.** A `Category` model (`name`, `slug`) in the content slice, managed in Django admin. `Post.category` becomes a foreign key to it.

**Consequences.**

- Site admins add or rename categories without a code change.
- The public API lists the categories, and the frontend builds its menu from that list.

## ADR-011: Post bodies are stored as sanitised HTML

**Status:** Accepted.

**Context.** The rich text editor (TipTap or CKEditor, PRD §7) produces HTML. Storing it unchecked would let someone inject a `<script>` that runs for every reader. PRD §6 requires security to be enforced on the backend.

**Decision.** `Post.body` is HTML, cleaned on save with **nh3** so that only safe formatting tags and attributes remain.

**Consequences.**

- nh3 is an approved dependency.
- The frontend can render the body directly, whichever editor it picks.
- The cleaning rules must keep the line breaks and spacing in poems and literature (PRD §5.1), and a test must check this.

## ADR-012: Posts have a slug that is frozen once published

**Status:** Accepted. Clarified by ADR-018: the slug stays frozen if a published post is unpublished.

**Context.** Articles are shared on WhatsApp and X, so URLs should be clean and readable (PRD §6). If a shared URL changes, the old link breaks.

**Decision.**

- Every post has a `slug` made from its title, unique across all posts.
- The slug updates while the post is a draft and never changes once it is published.
- Public endpoints look posts up by slug.

**Consequences.**

- Two posts with the same title get distinct slugs (clashes are resolved automatically).
- Editing the title of a published post does not change its URL.

## ADR-013: Published posts are edited in place, with no unpublish step

**Status:** Superseded by ADR-018. Editing published posts in place still applies and is restated there.

**Context.** ADR-004 already lets executives edit any post in any status, so typos on live posts can be fixed. The workflow in `features/content/services.py` treats "published" as final. Soft delete (ADR-005) already removes a post from public view in a way that can be undone.

**Decision.** Executives edit published posts in place. There is no transition from published back to draft. To take a post down, an executive soft-deletes it and can restore it later.

**Consequences.**

- The state machine stays at three states and three transitions.
- If BUSEC later wants published posts sent back for rework, a new ADR adds an unpublish transition.

## ADR-014: Committee member data

**Status:** Accepted.

**Context.** Profiles have a name, position, photo and tenure year, and readers filter by year (PRD §5.4). Tenures follow academic sessions, positions change between tenures, and executives must manage the page without developers. M1 asks the editorial side for bios.

**Decision.**

- `tenure_year` is the start year as an integer (`2025`). The API also returns a label, `"2025/2026"`, and filters with `?tenure_year=2025`.
- `position` is free text. An integer `display_order`, set by the executive, orders members within a tenure. Members with the same number are sorted by name.
- `bio` is optional, at most 500 characters.
- Photos go to `public_media` under `committee/` (ADR-008), resized as in ADR-009.
- Executives add, edit and remove members. Readers see the list.

**Consequences.**

- New or renamed positions need no code change.
- The year filter can't contain typos, because years are integers.

## ADR-015: Magazine issues

**Status:** Accepted.

**Context.** PRD §5.3 doesn't say who uploads issues. Large PDFs make the flipbook slow on phones (PRD §13), and compressing PDFs on the server needs heavy tools such as Ghostscript.

**Decision.**

- Only executives create, edit and delete issues. An issue is public as soon as it is saved, with no review workflow.
- PDFs are limited to 25 MB. The editorial team compresses them before uploading.
- `MagazineIssue` uses `SoftDeleteModel`, so deleted issues can be restored (as posts are under ADR-005).

**Consequences.**

- The handover guide (PRD §12) must explain how to compress a PDF before uploading it.
- A deleted issue's PDF stays in storage until it is removed deliberately.

## ADR-016: Newsletter subscribers

**Status:** Accepted. Answers PRD §14, open question 5, for the MVP.

**Context.** The site collects signups. Executives export the list and send through Brevo or MailerLite, and the site itself sends no email (PRD §4.2, §5.5). The Nigeria Data Protection Act needs consent, secure storage and a way to unsubscribe (PRD §6).

**Decision.**

- **Signup:** email required, name optional, `consent: true` required. We store `consented_at` and `consent_version`.
- **Duplicates:** always the same success message. No second row is created, and an email that had unsubscribed is re-subscribed. The response never reveals who is on the list.
- **Spam:** the `newsletter` throttle plus a honeypot field. If the honeypot is filled, the API replies with success and saves nothing.
- **Unsubscribe:** a signed link per subscriber, made with `django.core.signing`. Subscribers are marked unsubscribed, never deleted.
- **Export:** an executive-only CSV of active subscribers, with columns `email, name, subscribed_at, unsubscribe_url`.
- **Opt-in:** single opt-in. Double opt-in waits until the site can send email.

**Consequences.**

- No new dependency and no email setup is needed.
- Executives put the `unsubscribe_url` column into each email as a merge field.
- When the consent statement's wording changes, `consent_version` must be bumped too.

## ADR-017: Dependency approvals for the MVP

**Status:** Accepted.

**Context.** AGENTS.md requires approval before any dependency is added.

**Decision.** Approved: `Pillow` (ADR-009), `nh3` (ADR-011) and `gunicorn` (production server). Not approved: `whitenoise` and `sentry-sdk`.

**Consequences.**

- Because `whitenoise` isn't approved, the deployment must serve the admin and Swagger static files another way, such as the host's static-file feature or a bucket.
- Error tracking (PRD §9) waits until `sentry-sdk` or an alternative is approved.

## ADR-018: Executives can unpublish a post

**Status:** Accepted. Supersedes ADR-013. Extends ADR-003 and clarifies ADR-012.

**Context.** Under ADR-013 the only way to take a post down was a soft delete (ADR-005). A soft-deleted post is hidden from normal queries, so it can't be fixed while it is down, and restoring it puts it back on the site before it is corrected. Unpublish has the same public effect as delete, which PRD §3 gives to executives.

**Decision.**

- An executive can unpublish a published post, which returns it to **submitted**. No new status is added.
- Only executives can do this, and only from published. From any other status the API answers `409 Conflict`.
- The endpoint is `POST /api/v1/content/posts/{id}/unpublish/`, backed by `unpublish` in `features/content/services.py`.
- The `slug` and `publish_date` are kept. Once a post has been published, its slug never changes again, even if it is later sent back to draft.
- `featured` is cleared, so a post that is down can't stay on the landing page.
- This applies to posts only. Magazine issues have no workflow and keep soft delete (ADR-015).
- Executives still edit published posts in place, and soft delete remains the way to remove a post.
- Journalists can't unpublish. One who wants a piece pulled asks an executive; a "request takedown" feature is out of scope.

**Consequences.**

- An unpublished post leaves the public lists and returns 404 publicly, but stays in the staff review queue.
- An executive can edit it and publish it again, or send it back to its author, who can then edit it (ADR-004). Shared links work again once it is republished.
- `ALLOWED_TRANSITIONS` checks only the target status. Allowing published → submitted there is not enough: `unpublish` must accept only published posts, and `submit` must still refuse them.
- If the frontend caches or pre-renders pages, it must refresh them, or a stale copy of an unpublished post can linger.

## ADR-019: Cross-slice tests call endpoints by URL

**Status:** Accepted. Applies ADR-002 to tests.

**Context.** The permission matrix tests check every role against every slice's endpoints. Vertical slices must not import each other (ADR-002), so these tests can't import one slice's views, serializers or services to drive another.

**Decision.** Tests call endpoints by URL, not by importing slice code. Calling a URL is the same as what a real client does, so the rule isn't broken.

**Consequences.**

- The tests check what the API actually returns (status codes and responses), not internal functions.
- A slice can change its internals freely; only a change to its URLs or responses affects these tests.
- The permission matrix lives in `shared/tests/test_permission_matrix.py`.
- Users come from the root fixtures and `features/accounts` factories (allowed by ADR-002). Every other object a test needs is created through the API.
- A row whose endpoint hasn't merged yet is skipped, with the PR and owner in the reason. A failing row is never skipped and its expected value is never changed; it is reported to the slice owner and the backend lead.

## ADR-020: One size cap for every image upload

**Status:** Accepted. Extends ADR-009.

**Context.** Cover images, inline images and committee photos all go through the same Pillow pipeline (ADR-009): resized to at most 1600px wide while preserving the source format; JPEG and WebP use quality 80, PNG is optimized losslessly, and other supported formats use Pillow's format-specific defaults. A size cap is only a safety guard before that processing.

**Decision.**

- One universal cap of **5 MB** for every image upload, set as `MAX_IMAGE_UPLOAD_BYTES = 5 * 1024 * 1024` in `config/settings.py`.
- Images over the cap are refused with a validation error before Pillow opens them.
- Magazine PDFs keep their separate 25 MB cap (ADR-015).

**Consequences.**

- Code reads the cap from `django.conf.settings.MAX_IMAGE_UPLOAD_BYTES`; no slice hard-codes its own limit.
- Separate caps per image type would only add settings nobody needs.
