# Event Planet

Event Planet is an API-first event planning and management platform built with Django and Django REST Framework. It allows organizers to create and manage events, define event stages and reusable dynamic attributes, manage registrations, collect participant feedback, and publish event results.

The project includes a lightweight Persian-language web interface built with HTML, CSS, and JavaScript. The backend API remains the source of truth for application logic and permissions.

## Features

- **Authentication:** User registration and token-based login.
- **Role-based access:** Separate `PARTICIPANT` and `ORGANIZER` roles, with organizer permissions enforced by the API.
- **Event management:** Create, update, delete, publish, close, and finish events.
- **Event lifecycle:** Enforced status transitions: `DRAFT → PUBLISHED → CLOSED → FINISHED`.
- **Multi-stage events:** Add and manage ordered stages with their own time ranges and speaker information.
- **Dynamic attributes:** Define reusable, typed attributes and store a separate value for each event. The implementation uses typed database fields and does not use `JSONField`.
- **Registrations:** Register for published events, view personal registrations, and cancel registrations.
- **Capacity control:** Check event capacity transactionally during registration.
- **Feedback:** Allow eligible participants to submit feedback after an event is finished.
- **Results:** Let organizers publish results after an event is finished; published results can be viewed through a public API.
- **Search and filtering:** Search public events and filter them by category.
- **Docker support:** Run Django and PostgreSQL together using Docker Compose.

## Technology Stack

- Python 3.12
- Django 6.1
- Django REST Framework 3.18
- PostgreSQL 16
- Gunicorn
- WhiteNoise
- Docker and Docker Compose
- HTML, CSS, and JavaScript for the web interface

## Getting Started

### Requirements

To run the project with Docker, install:

- Docker
- Docker Compose (Docker Compose plugin)

### 1. Configure environment variables

From the project root, create a local `.env` file from the example:

```bash
cp .env.example .env
```

On Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

The example file contains the following settings:

| Variable | Description |
|---|---|
| `APP_ENV` | Application environment, such as `development` or `production` |
| `SECRET_KEY` | Django secret key |
| `DEBUG` | Enables or disables Django debug mode |
| `ALLOWED_HOSTS` | Comma-separated list of allowed host names |
| `DB_NAME` | PostgreSQL database name |
| `DB_USER` | PostgreSQL database user |
| `DB_PASSWORD` | PostgreSQL database password |
| `DB_HOST` | Database host |
| `DB_PORT` | PostgreSQL port |

The values in `.env.example` are intended for local development only. Replace the secret key and database credentials before deploying the application.

### 2. Build and start the services

Run this command from the directory containing `docker-compose.yml`:

```bash
docker compose up --build
```

Docker Compose starts:

- `db`: PostgreSQL 16
- `web`: the Django application

The web service waits for the database health check. The container entrypoint applies database migrations and then starts the application server.

Open the application at:

- Web interface: `http://localhost:8000/`
- API documentation: `http://localhost:8000/api-docs/`
- Django admin: `http://localhost:8000/admin/`

To stop the services:

```bash
docker compose down
```

The PostgreSQL data is stored in a named Docker volume and is preserved when the containers are stopped. To remove the containers and the database volume as well:

```bash
docker compose down -v
```

**Warning:** `docker compose down -v` deletes the database data stored in the Compose volume.

### 3. Create a superuser

In another terminal, run:

```bash
docker compose exec web python manage.py createsuperuser
```

Follow the prompts to create an administrator account. The Django admin panel is available at `http://localhost:8000/admin/`.

## User Roles and Authentication

The application supports two account roles:

- `PARTICIPANT`: can browse public events, register for events, view and cancel their own registrations, and submit feedback when eligible.
- `ORGANIZER`: can create and manage their own events, stages, and event attributes; view participants and feedback; and publish results.

Authentication uses Django REST Framework token authentication. After logging in, include the token in requests to protected endpoints:

```http
Authorization: Token <your-token>
```

Registration accepts `email`, `password`, `name`, and `role`. The role defaults to `PARTICIPANT` if it is not supplied. The same email address may be used for one participant account and one separate organizer account; each account has its own credentials and token. If an email is associated with more than one account role, the role must be specified during login.

Public registration does not allow clients to assign privileged flags such as `is_organizer`, `is_staff`, or `is_superuser`.

## Event and Registration Rules

### Event lifecycle

Events use the following statuses:

| Status | Meaning |
|---|---|
| `DRAFT` | The event is not publicly visible. |
| `PUBLISHED` | The event is public and accepts registrations. |
| `CLOSED` | Registration is closed. |
| `FINISHED` | The event has ended. |

The allowed transition sequence is:

```text
DRAFT -> PUBLISHED -> CLOSED -> FINISHED
```

Status changes are performed through the organizer transition endpoint. Invalid transitions are rejected.

Only published events appear in the public event listing and can accept registrations.

### Multi-stage events

An event can contain multiple stages. Each stage belongs to one event and has its own order, title, time range, and optional speaker information. Stage order must be unique within its event, and a stage's time range must fit within the event's time range.

**Registration and capacity are event-based, not stage-based.** A participant registers once for the whole event and is registered for all of its stages. The event's capacity is shared by all stages; stages do not have separate registration lists or capacity limits.

### Registrations

- Only `PUBLISHED` events accept registrations.
- A participant can have only one active registration for an event.
- The event capacity is checked before a registration is created.
- Registration capacity checks are protected by a database transaction and row locking.
- A participant can cancel their own registration.
- After cancellation, the participant can register again while the event is still published and capacity is available.

### Feedback and results

- Feedback can be submitted only by a participant with an active registration.
- Feedback is accepted only after the event reaches `FINISHED`.
- Participants can view their own feedback; the event's organizer can view feedback for their own event.
- Organizers can publish or update results only after an event is finished.
- Results can be added for registered participants.
- Published results are available through the public results endpoint.

## Dynamic Attributes

Event-specific information is implemented using reusable attribute definitions and per-event attribute values.

An organizer can define an attribute with a value type, then attach a value for that attribute to an event. Attribute definitions can be reused by multiple events, while each event stores its own value.

Supported value types are represented using typed database fields (including string, numeric, boolean, and date values). The project does not use `JSONField` for dynamic attributes, and it does not add a new database column for each attribute.

Example workflow:

1. Create an attribute definition through `POST /api/v1/organizer/attributes/`.
2. Use its ID when adding an event-specific value through `POST /api/v1/organizer/events/{event_id}/attributes/`.

Example request body:

```json
{
  "attribute": 1,
  "value": "online"
}
```

The submitted value must match the type configured in the attribute definition.

## API Reference

All API endpoints are prefixed with `/api/v1/`. The project also provides an in-app API guide at `/api-docs/`.

### Authentication and health

| Method | Endpoint | Access | Description |
|---|---|---|---|
| `GET` | `/health/` | Public | API health check |
| `POST` | `/auth/register/` | Public | Register a participant or organizer account |
| `POST` | `/auth/login/` | Public | Log in and receive an authentication token |
| `GET` | `/auth/me/` | Authenticated | Get the current account information |

### Public event endpoints

| Method | Endpoint | Access | Description |
|---|---|---|---|
| `GET` | `/events/` | Public | List published events |
| `GET` | `/events/finished/` | Public | List finished events |
| `GET` | `/events/{event_id}/` | Public | Get details of a published event, including its stages and attributes |
| `GET` | `/events/{event_id}/results/` | Public | View results for a finished event |
| `GET` | `/events/{event_id}/reviews/` | Public | View public event reviews |

The public event list supports text search and category filtering. For example:

```text
GET /api/v1/events/?search=workshop
GET /api/v1/events/?category=SPORTS
```

### Participant endpoints

| Method | Endpoint | Access | Description |
|---|---|---|---|
| `POST` | `/events/{event_id}/register/` | Participant | Register for a published event |
| `GET` | `/registrations/` | Participant | List the current participant's registrations |
| `DELETE` | `/registrations/{registration_id}/` | Participant | Cancel the participant's own registration |
| `POST` | `/events/{event_id}/feedback/` | Eligible participant | Submit feedback after the event is finished |
| `GET` | `/events/{event_id}/feedback/` | Participant | View the participant's own feedback |

### Organizer endpoints

| Method | Endpoint | Access | Description |
|---|---|---|---|
| `GET`, `POST` | `/organizer/events/` | Organizer | List the organizer's events or create an event |
| `GET`, `PATCH`, `PUT`, `DELETE` | `/organizer/events/{event_id}/` | Event owner | Retrieve, update, or delete an owned event |
| `POST` | `/organizer/events/{event_id}/transition/` | Event owner | Change the event status |
| `GET`, `POST` | `/organizer/events/{event_id}/stages/` | Event owner | List or create stages |
| `GET`, `PATCH`, `PUT`, `DELETE` | `/organizer/events/{event_id}/stages/{stage_id}/` | Event owner | Manage an individual stage |
| `GET`, `POST` | `/organizer/attributes/` | Organizer | List or create reusable attribute definitions |
| `GET`, `POST` | `/organizer/events/{event_id}/attributes/` | Event owner | List or add event-specific attribute values |
| `GET`, `PATCH`, `PUT`, `DELETE` | `/organizer/events/{event_id}/attributes/{value_id}/` | Event owner | Manage an event attribute value |
| `GET` | `/organizer/events/{event_id}/participants/` | Event owner | List registered participants |
| `GET` | `/organizer/events/{event_id}/feedback/` | Event owner | View feedback for the organizer's event |
| `POST` | `/organizer/events/{event_id}/results/` | Event owner | Publish or update a participant's result |

The API enforces role permissions and event ownership on the backend. Organizers cannot manage events owned by other organizers.

### Pagination

List endpoints return 20 items per page. Use the `page` query parameter to move between pages:

```text
GET /api/v1/events/?page=2
```

Paginated responses include `count`, `next`, `previous`, and `results`.

## Example API Workflow

The following examples use `curl`. Replace IDs and tokens with values returned by your API.

### 1. Register an organizer account

```bash
curl -X POST http://localhost:8000/api/v1/auth/register/ \
  -H "Content-Type: application/json" \
  -d '{
    "email": "organizer@example.com",
    "name": "Event Organizer",
    "password": "Change-This-Password-123!",
    "role": "ORGANIZER"
  }'
```

### 2. Log in and obtain a token

```bash
curl -X POST http://localhost:8000/api/v1/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{
    "email": "organizer@example.com",
    "password": "Change-This-Password-123!",
    "role": "ORGANIZER"
  }'
```

Use the returned token in subsequent organizer requests:

```bash
-H "Authorization: Token <token>"
```

### 3. Create an event

```bash
curl -X POST http://localhost:8000/api/v1/organizer/events/ \
  -H "Authorization: Token <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Design Workshop",
    "description": "A practical design workshop.",
    "start_at": "2027-06-20T09:00:00Z",
    "end_at": "2027-06-20T12:00:00Z",
    "capacity": 30
  }'
```

New events are created with the `DRAFT` status.

### 4. Publish the event

```bash
curl -X POST http://localhost:8000/api/v1/organizer/events/1/transition/ \
  -H "Authorization: Token <token>" \
  -H "Content-Type: application/json" \
  -d '{"to": "PUBLISHED"}'
```

### 5. Register a participant

First register and log in using a `PARTICIPANT` account. Then call:

```bash
curl -X POST http://localhost:8000/api/v1/events/1/register/ \
  -H "Authorization: Token <participant-token>"
```

### 6. Add a stage

```bash
curl -X POST http://localhost:8000/api/v1/organizer/events/1/stages/ \
  -H "Authorization: Token <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "order": 1,
    "title": "Opening Session",
    "start_at": "2027-06-20T09:00:00Z",
    "end_at": "2027-06-20T10:00:00Z",
    "speaker": "Alex"
  }'
```

### 7. Submit feedback after the event

After the event has transitioned to `FINISHED`, an actively registered participant can submit feedback:

```bash
curl -X POST http://localhost:8000/api/v1/events/1/feedback/ \
  -H "Authorization: Token <participant-token>" \
  -H "Content-Type: application/json" \
  -d '{
    "rating": 5,
    "comment": "Great event!"
  }'
```

### 8. Publish a result

An organizer can publish a result for a registered participant after the event is finished:

```bash
curl -X POST http://localhost:8000/api/v1/organizer/events/1/results/ \
  -H "Authorization: Token <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "participant": 2,
    "rank": 1,
    "score": "98.50",
    "note": "Winner"
  }'
```

## Running Tests

The project includes tests for authentication, authorization, event validation, dynamic attributes, registrations, feedback and results, public event endpoints, and deployment settings.

To run the test suite inside the Docker web container (using the configured PostgreSQL service):

```bash
docker compose exec web python manage.py test
```

For local development, the test settings use SQLite:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run --settings=config.test_settings
python manage.py test --settings=config.test_settings
```

The capacity concurrency behavior relies on real database row locking and should be tested against PostgreSQL (or another database that supports the required `SELECT FOR UPDATE` behavior).

## Project Structure

```text
.
├── config/
│   ├── settings.py
│   ├── test_settings.py
│   ├── urls.py
│   └── wsgi.py
├── core/
│   ├── api/
│   │   ├── auth.py
│   │   ├── common.py
│   │   ├── events.py
│   │   ├── organizer.py
│   │   ├── registrations.py
│   │   └── urls.py
│   ├── management/
│   │   └── commands/
│   │       └── seed_demo_data.py
│   ├── migrations/
│   ├── static/
│   ├── templates/
│   ├── tests/
│   ├── admin.py
│   ├── apps.py
│   ├── auth_backends.py
│   ├── models.py
│   └── serializers.py
├── .env.example
├── Dockerfile
├── docker-compose.yml
├── entrypoint.sh
├── manage.py
└── requirements.txt
```

## Production Notes

For production deployment:

1. Set `APP_ENV=production`.
2. Set `DEBUG=False`.
3. Configure `ALLOWED_HOSTS` with the actual host names.
4. Use a strong, unique `SECRET_KEY` (at least 50 characters).
5. Replace all development database credentials with secure values.
6. Configure HTTPS/TLS at the reverse proxy.
7. Do not commit the real `.env` file or production secrets to version control.

The application rejects unsafe production configurations such as a weak or default secret key, empty allowed hosts, or default development database credentials.

## License

See the [LICENSE](LICENSE) file for license details.

## تصمیم ثبت‌نام رویدادهای چندمرحله‌ای

اگر رویداد مرحله داشته باشد، شرکت‌کننده هنگام ثبت‌نام یکی از دو گزینه را انتخاب می‌کند:

- `EVENT`: ثبت‌نام در کل رویداد
- `FIRST_STAGE`: ثبت‌نام فقط در مرحلهٔ اول

این انتخاب در فیلد `scope` ثبت‌نام ذخیره می‌شود. برای رویداد بدون مرحله، مقدار `EVENT` به‌صورت خودکار استفاده می‌شود. ظرفیت فعلاً در سطح کل رویداد کنترل می‌شود.

برای ثبت‌نام مرحله‌ای، هر مرحله فیلد ظرفیت مستقل دارد و شمارش شرکت‌کننده‌ها فقط برای همان مرحله انجام می‌شود. یک کاربر می‌تواند در چند مرحلهٔ یک رویداد ثبت‌نام کند. ثبت‌نام `EVENT` از ظرفیت کل رویداد استفاده می‌کند.
