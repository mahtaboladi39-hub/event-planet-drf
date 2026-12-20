# Agent Plan — Event Planet Hardening & Completion

## Mission

Review and improve the existing Event Planet Django REST Framework project in place. Preserve its current architecture and API behavior where practical. Do **not** rewrite the project from scratch.

The project requirements are defined in the accompanying `HW_L5_03_DRF_[EVENT PLANET].pdf`. Treat that document as the acceptance specification. The existing codebase uses Django, DRF Token Authentication, PostgreSQL, Docker Compose, and an EAV-style implementation for dynamic event attributes.

## Working rules

1. Inspect the repository before editing. Confirm the actual current code; do not assume findings from an earlier review are still present.
2. Work incrementally. Make a small change, add or update tests, then run the relevant tests.
3. Do not remove existing features or change endpoint contracts without a clear reason and corresponding README updates.
4. Do not add `JSONField`; dynamic attributes must remain typed and EAV-based.
5. Do not commit secrets, real credentials, local database files, virtual environments, or generated artifacts.
6. Prefer DRF permission classes and serializer validation over hand-written response handling.
7. Keep database changes backward-compatible where possible. If a schema change is necessary, create and test migrations.
8. At the end, report files changed, migrations created, commands run, test results, and any remaining limitations. Never claim a test passed unless it was actually run.

## Current project map

- `config/settings.py`: Django and DRF configuration.
- `core/models.py`: custom User, Event, Stage, Attribute, EventAttributeValue, Registration, Feedback, EventResult.
- `core/serializers.py`: request/response serialization and validation.
- `core/api/auth.py`: registration and current-user endpoints.
- `core/api/events.py`: public event APIs, transitions, feedback, public results.
- `core/api/registrations.py`: participant registration, listing, cancellation.
- `core/api/organizer.py`: organizer event, stage, attribute, participant, feedback, and result APIs.
- `core/api/common.py`: shared role and ownership helpers.
- `docker-compose.yml`, `Dockerfile`, `entrypoint.sh`: container execution and migrations.
- `README.md`: setup, design decisions, and API documentation.
- `plan.md`: existing implementation checklist; update it to reflect verified status.

## Phase 0 — Baseline and repository verification

- [x] Inspect source files, URL routes, migrations, Docker configuration, README, and existing tests.
- [x] Check whether a test suite exists; identify any missing coverage (none existed; baseline test command found 0 tests).
- [x] Run `python manage.py check` (passed with no issues).
- [x] Run `python manage.py makemigrations --check --dry-run` (no model changes; database history check warned because local PostgreSQL rejected configured credentials).
- [x] Run the existing test suite (command passed but discovered 0 tests).
- [x] Docker Engine was unavailable during baseline; runtime verification was completed after it became available in Phase 8.
- [x] Record baseline failures before making changes (0 tests; local PostgreSQL credential mismatch; Docker Engine unavailable).

**Deliverable:** a short baseline report with reproducible commands and failures.

## Phase 1 — Authentication and role-assignment security

### 1.1 Separate accounts for participant and organizer roles

The product supports two distinct accounts for the same email address: one `PARTICIPANT` and one `ORGANIZER`. The selected account type is part of registration and login; account permissions such as staff or superuser remain server-controlled.

- [x] Allow one account per email and role, protected by a database uniqueness constraint.
- [x] Normalize new email addresses and reject case-insensitive duplicates for the same role.
- [x] Let public signup choose only `PARTICIPANT` or `ORGANIZER`; never accept `is_organizer`, `is_staff`, or `is_superuser` from signup.
- [x] Require account type at login when an email has accounts in both roles; retain the old email-only login form for single-account emails.
- [x] Keep passwords and tokens separate for each role account and make Django admin login resolve staff accounts safely.
- [x] Ensure `create_superuser` still creates a valid superuser when the email already has a participant account.
- [x] Update README and both account screens to explain and support the separate role accounts.

### 1.2 Authentication behavior

- [x] Verify unauthenticated access to every protected endpoint returns DRF's standard `401` response for Token Authentication (all protected route methods are covered).
- [x] Verify authenticated users with the wrong role receive `403`.
- [x] Verify `/auth/me/` is protected and returns only the current user's own account details.
- [x] Verify password values do not appear in API responses; signup/API serializers use write-only password input, and code review found no application request-body logging.
- [x] Add tests for role-specific signup/login, same-email accounts, invalid credentials, token access, and privilege-flag rejection.

**Acceptance criteria:** covered by automated tests for public signup, Organizer API access, and authenticated account access.

## Phase 2 — Public data privacy and serializer boundaries

The current public event serializer nests `UserSerializer` for the organizer, and `UserSerializer` includes email. This can expose Organizer email addresses through public event list/detail responses.

- [x] Introduce a narrowly scoped public organizer serializer (for example: `id`, `name`) or a read-only `organizer_name` field.
- [x] Use the public representation in public event list/detail APIs.
- [x] Review all serializers and response payloads for accidental disclosure of email addresses, role details, internal fields, or other users' data.
- [x] Keep email visible only where the authenticated caller has a legitimate operational need, such as an Organizer viewing their own event participants, if this is intended by the specification.
- [x] Add regression tests proving public event responses do not include Organizer email.
- [x] Check feedback and result responses for unintended personal-data exposure.

**Acceptance criteria:** public event endpoints expose only the intended public Organizer information; private user data is not leaked.

## Phase 3 — Authorization and ownership consistency

- [x] Audit every route in `core/api/urls.py` and map it to its required authentication state, role, and ownership rule.
- [x] Ensure every Organizer operation is restricted to Organizer accounts.
- [x] Ensure every event-specific Organizer operation is scoped to an event owned by the requesting Organizer.
- [x] Ensure Participant endpoints operate only on the requesting Participant's own registrations and feedback.
- [x] Ensure object lookups do not reveal another Organizer's event existence; use consistent `404` behavior for non-owned event resources where appropriate.
- [x] Replace ad-hoc role checks with reusable DRF permission classes where this improves consistency. Do not introduce a broad refactor unless tests protect existing behavior.
- [x] Specifically inspect the stage-detail and event-attribute-detail views. Verify that authorization is enforced through DRF's normal request lifecycle and that unauthorized requests return correct `401`/`403` responses.
- [x] Test cross-account access: Organizer A must not read, edit, delete, or publish data for Organizer B's event.

**Acceptance criteria:** role checks and ownership checks are applied consistently to all protected endpoints.

## Phase 4 — Event, stage, and lifecycle validation

- [x] Verify event `end_at` is later than `start_at` on create and partial update.
- [x] Verify event capacity is at least one.
- [x] Verify the status transition graph is exactly `DRAFT -> PUBLISHED -> CLOSED -> FINISHED`; reject skipped, reverse, repeated, and unknown transitions.
- [x] Ensure clients cannot change status through ordinary event create/update payloads; status changes must use the transition endpoint.
- [x] Decide and document whether event dates may be edited after publication. Enforce the selected policy in the API.
- [x] Verify stage start/end times are valid and fall within the parent event interval.
- [x] Verify stage order is unique within one event but may be reused in another event.
- [x] Verify stage records cannot be attached to an event other than the event in the URL.
- [x] Review whether speaker, judge, and coach are intentionally plain text. The PDF gives these as possible stage roles but does not require separate user accounts. Keep the current text design unless the product owner explicitly requires linked users.
- [x] Add model/serializer/API tests for valid and invalid event and stage data.

**Acceptance criteria:** invalid dates, invalid transitions, duplicate stage order, and cross-event stage manipulation are rejected.

## Phase 5 — Dynamic attributes (EAV) and type safety

The specification explicitly prohibits `JSONField`, requires reusable attribute definitions, event-specific values, and type-safe storage.

- [x] Preserve the `Attribute` and `EventAttributeValue` EAV structure; do not add one database column per attribute and do not use `JSONField`.
- [x] Verify an Attribute definition can be reused by multiple events.
- [x] Verify each event has at most one value for a given Attribute.
- [x] Verify values are stored in the matching typed column (`value_str`, `value_int`, `value_bool`, or `value_date`).
- [x] Reject wrong types, including booleans supplied where an integer is expected.
- [x] Verify `false`, `0`, empty strings (if allowed), and null are handled deliberately and without truthiness bugs.
- [x] Verify changing an attribute's type cannot leave incompatible existing values silently accepted.
- [x] Verify an Organizer can only attach/manage attribute values for their own events.
- [x] Decide whether Attribute definitions are globally reusable or Organizer-owned. The current model is global; document this design and prevent unauthorized mutation if global sharing is intended.
- [x] Add database/model/serializer/API tests for all supported value types and invalid combinations.

**Acceptance criteria:** reusable metadata, event-specific values, strict type safety, and no `JSONField`.

## Phase 6 — Registration correctness and concurrency

- [x] Verify only `PUBLISHED` events accept registrations.
- [x] Verify only Participants can register.
- [x] Verify duplicate active registrations are rejected.
- [x] Preserve the documented policy that a cancelled registration can be reactivated, if that remains the intended behavior.
- [x] Verify capacity is checked atomically under concurrent requests. Keep the transaction and row-lock strategy; add a concurrency test if the test database supports it.
- [x] Verify capacity cannot be exceeded even when multiple requests arrive at the same time.
- [x] Verify Participants can list and cancel only their own registrations.
- [x] Decide and document whether cancellation is allowed after an event is `CLOSED` or `FINISHED`; enforce the chosen rule.
- [x] Ensure cancellation and re-registration do not corrupt registration timestamps or capacity counts.
- [x] Add tests for full capacity, duplicate registration, cancellation, reactivation, wrong role, and cross-user cancellation.

**Acceptance criteria:** registration rules from the PDF are enforced, including capacity and duplicate prevention.

## Phase 7 — Feedback and results

### Feedback

- [x] Verify only a Participant with a qualifying registration can submit feedback.
- [x] Verify feedback is accepted only when the event is `FINISHED`.
- [x] Verify rating is within the allowed range (1–5).
- [x] Verify one feedback record per Participant per event.
- [x] Verify Participants can read only their own feedback.
- [x] Verify only the event's Organizer can read feedback for that event.
- [x] Make an explicit product decision about feedback eligibility after a registration is cancelled. The current behavior checks for an active `REGISTERED` status; document and test that policy, or change it intentionally.
- [x] Add tests for all allowed and forbidden cases.

### Results

- [x] Verify only the event's Organizer can publish/update results.
- [x] Verify results can be published only after the event is `FINISHED`.
- [x] Verify a result can only refer to a Participant registered for that event, according to the chosen cancellation policy.
- [x] Verify public results are visible only for finished events and are not exposed before publication is permitted.
- [x] Verify duplicate participant results are updated rather than duplicated.
- [x] Validate rank and score rules; do not invent event-specific result schemas unless required. The current generic rank/score/note model is an acceptable documented design choice if it meets the assignment.
- [x] Add tests for authorization, event status, registration eligibility, uniqueness, and public visibility.

**Acceptance criteria:** feedback and result publication obey the PDF's eligibility and lifecycle rules.

## Phase 8 — Docker, environment, and deployment safety

- [x] Review `Dockerfile`, `docker-compose.yml`, and `entrypoint.sh`.
- [x] Keep Django and PostgreSQL as separate Compose services with a database health check.
- [x] Verify migrations run after the database is healthy and the server starts only if migrations succeed.
- [x] Verify all database credentials and `SECRET_KEY` are read from environment variables.
- [x] Remove unsafe production defaults. In production mode, require a strong `SECRET_KEY` and non-debug configuration rather than silently using known fallback secrets.
- [x] Keep developer-friendly local defaults only if they are clearly restricted to local development and documented.
- [x] Ensure `.env` is ignored by Git and `.env.example` contains placeholders only.
- [x] Verify `DEBUG=False` and correct `ALLOWED_HOSTS` behavior for production.
- [x] Check that PostgreSQL data persists through the named volume.
- [x] Built and started the Compose stack; PostgreSQL is healthy, migrations `0004` and `0005` applied, and the public health endpoint returned HTTP 200. The named database volume remains configured; the stack was left running to keep the site available.
- [x] Document production configuration separately from local development.

**Acceptance criteria:** one documented Compose command starts Django and PostgreSQL; migrations run; secrets are not hard-coded for production.

## Phase 9 — Automated tests and quality gates

Create a maintainable test suite, preferably using Django's test framework or DRF `APITestCase` unless the repository already uses another test framework.

Minimum test groups:

- [x] Authentication and signup role assignment.
- [x] Public event list/detail visibility (only `PUBLISHED`).
- [x] Organizer ownership and role permissions.
- [x] Event lifecycle transitions.
- [x] Stage validation and ordering.
- [x] EAV attribute reuse and type safety.
- [x] Registration capacity, duplicate prevention, cancellation, and reactivation.
- [x] Feedback eligibility, uniqueness, and visibility.
- [x] Result publishing and public visibility.
- [x] Health endpoint and pagination behavior.

Quality gates before completion:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run --settings=config.test_settings
python manage.py test --settings=config.test_settings
```

Docker Compose configuration passed, `docker compose up --build -d` succeeded, `docker compose ps` showed the database healthy and web running, logs confirmed both new migrations, and `GET /api/v1/health/` returned HTTP 200.

```bash
docker compose config
docker compose up --build -d
docker compose ps
docker compose logs --no-color web
```

The health request is verified. The stack is intentionally left running so the site remains accessible; `docker compose down` can stop it later without deleting the named database volume (do not use `-v` unless intentionally deleting data).

The local SQLite suite ran 47 tests: 46 passed and the row-lock test was skipped. The Docker/PostgreSQL suite ran all 47 tests successfully, including the concurrent-capacity test. Do not report success for a command that was not run.

## Phase 10 — Documentation and handoff

- [x] Update `README.md` to reflect the actual endpoints, request/response behavior, authentication, role provisioning, EAV design, registration scope, capacity scope, feedback policy, and result policy.
- [x] Document environment variables and safe local/production setup.
- [x] Document how to create a superuser and how Organizer accounts are provisioned safely.
- [x] Include example API requests for signup, login, event creation, publishing, registration, feedback, and results.
- [x] Update `plan.md` checkboxes only after each item is verified.
- [x] Remove accidental tracked `__pycache__`/`.pyc` files if present and ensure `.gitignore` excludes them.
- [x] Do not modify or delete migrations merely to make checks pass; investigate migration history first.

## Priority order

1. **P0 — Security:** public role escalation; public Organizer email exposure; authentication and ownership enforcement.
2. **P1 — Data integrity:** event/stage validation; EAV type safety; registration capacity/concurrency; feedback/results eligibility.
3. **P1 — Deployment:** production-safe secrets, DEBUG, environment handling, Compose startup.
4. **P2 — Verification:** comprehensive automated tests and README accuracy.
5. **P2 — Cleanup:** repository hygiene and maintainability improvements.

## Definition of done

The task is complete only when:

- [x] All P0 issues are fixed and covered by regression tests.
- [x] All assignment requirements in the PDF are implemented or explicitly documented as design decisions.
- [x] No `JSONField` has been introduced.
- [x] Role-based access and event ownership are enforced at API level.
- [x] Registration capacity and duplicate constraints are safe under concurrent requests to the extent supported by the database/test setup.
- [x] Feedback and results obey event lifecycle and participant eligibility rules.
- [ ] Docker Compose build, startup, migrations, database health, service logs, and HTTP health response verified for the final migration set.
- [ ] `manage.py check`, migration consistency check, and automated tests pass against the final migration set.
- [x] README and this plan accurately describe the delivered implementation.
- [x] The final agent response lists changes, tests actually executed, their results, and remaining risks.

## Final audit addendum — 2026-12-20

- Fixed `EventAttributeDetailView.put()` to run its save in a transaction and return HTTP 400 for Django validation and database integrity errors. A regression test confirmed duplicate attribute assignment does not replace the original value.
- Registration API requests lock the parent event and reject active whole-event plus stage registrations for the same participant. A participant can still register for multiple separate stages. The API regression test covered both orderings.
- Replaced the stale event-only registration text in `README.md` with the implemented scope and capacity rules, and removed the contradictory mojibake appendix.
- Added migration `0010` to align the Stage capacity validator with the model. Added migration `0011` and matching model constraints for minimum event/stage capacity and exactly one populated EAV value column. PostgreSQL preflight found zero existing rows violating these new constraints.
- The complete 54-test suite passed against PostgreSQL after fixes to the PUT handler, registration API, README, and migration `0010`. Migration `0011` was added afterward, so the full suite has not yet been run against the final source state.
- `makemigrations --check --dry-run` reports no model changes pending. Its local PostgreSQL migration-history check warned that local credentials were rejected; this does not verify applied migration state.
- Docker Compose had previously rebuilt successfully with PostgreSQL healthy, migrations through `0010` applied, and `/api/v1/health/` returning HTTP 200. Verification of `0011` and the final test run is blocked because Docker Desktop stopped with a WSL data-disk formatting error (`mkfs` failed on `/dev/sde`); the final `docker compose up --build -d` then failed with Docker's overlay metadata database becoming read-only.
- The two old ZIP archives were removed from `tmp/delivery`. No ZIP files remain under `tmp/`.
- Final completion remains pending until Docker Desktop is repaired and migration `0011`, the full PostgreSQL suite, and the health endpoint are verified against the final source state.
