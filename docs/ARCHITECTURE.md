# KİBU architecture

## Request flow

Flask receives an HTTP request, loads the session user, and checks CSRF protection for writes. The relevant route validates inputs and checks permissions before reading or writing to SQLite. A GET normally renders a Jinja template. A successful POST normally redirects to a GET, with a flash message for feedback.

| Component | Responsibility |
| --- | --- |
| `app.py` and `kibu/__init__.py` | Build and configure Flask, register blueprints, initialize data, and handle errors. |
| `kibu/db.py`, `database/schema.sql` | Manage request-scoped SQLite connections, schema setup, queries, constraints and indexes. |
| `kibu/security.py` | Session user loading, role guards, CSRF protection, redirect validation and response headers. |
| `kibu/validators.py`, `kibu/constants.py` | Server-side form checks and supported values. |
| `kibu/services.py` | Shared queries, application-level access checks and notifications. |
| `kibu/templating.py`, `templates/` | Shared labels, role-specific navigation, Jinja layouts and pages. |
| `static/` | Responsive CSS and JavaScript for forms, dialogs, feedback, messaging and interview controls. |
| `kibu/seed.py`, `tests/` | Fictional seed data and Flask integration tests. |

## Routes

| Blueprint | Examples |
| --- | --- |
| Main | `/`, `/about`, `/jobs`, `/jobs/<id>`, `/companies/<id>`, `/dashboard`, `/notifications` |
| Auth | `/register`, `/login`, `/logout`, and local demo entry at `/login/demo` |
| Applicant | `/seeker/dashboard` and `/seeker/jobs/<id>/apply` |
| Employer | `/employer/dashboard`, `/employer/jobs`, listing creation, editing and visibility toggles |
| Applications | Lists and details under `/applications`, status changes, withdrawal, and interview scheduling |
| Interviews | `/interviews`, applicant replies and employer cancellation |
| Messages | `/messages` and posts to the application conversation |
| Profile | `/profile`, password changes, CV upload and deletion, and protected CV downloads |
| Video | `/interviews/<id>/room` and its signaling endpoint |

## Data relationships

- A user has a role and a matching applicant or employer profile.
- An employer can own many jobs. An applicant and a job are linked through an application. The pair is unique.
- An application can have multiple messages and interview proposals. Messages link back to the sender and application.
- A user can receive multiple notifications. An interview can have temporary signaling records for its two participants.
- Foreign keys, unique constraints, status constraints and indexes live in the schema.

## Access and design decisions

Passwords use Werkzeug's password hashing. The session stores the account identity. Role checks limit actions to applicants or employers, while application-level checks keep unrelated accounts out of conversations, records and CV downloads. CV uploads require a PDF extension and file signature, are limited to 2 MB per request, and use generated filenames outside the public static directory.

Queries bind parameters. Multi-step writes, such as creating an interview and moving the application to the interview stage, use transactions to preserve consistent state. Listing closure keeps related application records. Server-rendered forms remain the primary interface, with JavaScript enhancing interactions. Unlike the original browser-storage prototype, the MVP persists shared records in SQLite and uses independent signed-in accounts.
