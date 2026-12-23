# KİBU | Cyprus job platform

KİBU connects job seekers with employers in Cyprus. Visitors can browse and filter jobs. Applicants can manage a profile and PDF CV, apply, track or withdraw applications, respond to interview invitations, and message employers. Companies can publish, edit, close or reopen listings, review candidates, update application status, and schedule interviews.

KİBU is an AII020 System Analysis & Design student project at Near East University. The team is Harun Atansay (Project Lead and Systems Analyst), Mehmet Mayda (Backend and Database), Kerem Cem Ekizoğlu (Frontend and UI/UX), and Nevzat Berkan Tüylüoğlu (Frontend and JavaScript).

## Stack and setup

Python 3.10+, Flask, Jinja, SQLite, CSS, and vanilla JavaScript. The project uses pytest for automated testing.

On Windows, run these commands from the repository root.

```powershell
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m flask --app app run --debug
```

On macOS or Linux, run these commands.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m flask --app app run --debug
```

Open http://127.0.0.1:5000. You can also activate the virtual environment and run `python app.py`.

## Local database and tests

The app initializes `instance/kibu.sqlite3` from `database/schema.sql` and seeds fictional users and jobs when the database is empty. The database, secret key, and uploaded CVs stay under the ignored `instance/` directory.

- `flask --app app init-db` creates missing tables.
- `flask --app app seed-db` adds fictional data to an empty database.
- `flask --app app init-db --reset` prompts before rebuilding and deleting existing database contents.
- `python -m pytest -v` runs the Flask integration tests against temporary databases.

## Local demo

Open the sign-in page while running the local development server in debug mode. Use the quick actions to sign in as the demo applicant or employer. The first quick sign-in creates a sample application and both roles open its details. Use separate browser profiles or a private window to keep the two accounts signed in simultaneously.

| Role | Email |
| --- | --- |
| Mavi Kıyı Otel, Kyrenia | `mavikiyi@kibu.test` |
| AdaTek Çözümler, Nicosia | `adatek@kibu.test` |
| Portakal Kahve, Famagusta | `portakal@kibu.test` |
| Kuzey Nokta, Nicosia | `kuzeynokta@kibu.test` |
| Demo applicant | `aday@kibu.test` |

The shared classroom-only password is defined as `DEMO_PASSWORD` in `kibu/seed.py`.

1. As an employer, create a listing or open the existing example.
2. As an applicant, find the listing and apply.
3. As the employer, review the application and schedule an interview.
4. As the applicant, open the notification and accept the invitation.
5. Return to the employer account to see the response. Exchange a message from the application.
6. Restart Flask to demonstrate that records persist.

## Manual checks

| Workflow | Expected behavior |
| --- | --- |
| Registration | Employer selection shows the company field. Mismatched passwords and empty required fields show validation messages. |
| Sign-in | Successful sign-in shows temporary feedback. |
| Search | Selecting a city submits the filter. Pagination preserves filters when there are more than ten jobs. |
| Apply | The application modal opens and can close with Escape or a click outside it. The company link opens its public profile and active listings. |
| Company controls | Closing a listing prompts for confirmation. Changing an application status saves it and triggers a notification. |
| Interview | Accepting shows the applicant's response and notifies the employer. |
| Withdrawal | A confirmation precedes withdrawal. The employer can no longer change the application's status. |
| Messages | Enter sends. Shift+Enter inserts a newline. Unread messages appear in the desktop and mobile navigation. |
| Profile | CV uploads accept PDFs up to 2 MB. An incorrect current password leaves the existing password in place. |
| Responsive layout | The bottom navigation replaces the sidebar on narrow screens. |
| Progressive enhancement | Application, messaging and status forms can submit without JavaScript. Modal controls require JavaScript. |
| Access control | Opening an application belonging to another account returns 403. |

## Video interviews

Choose the built-in KİBU video interview type when scheduling. After the applicant accepts, either participant can open the room. It opens 15 minutes before the scheduled start and closes two hours after it. The browser prompts for camera and microphone access.

The browsers exchange media over WebRTC. Flask relays signaling data and does not record media. Use localhost for development and HTTPS when deployed. The default STUN server is `stun:stun.l.google.com:19302`. Override it with `KIBU_STUN_URL`. Networks that block direct peer connections may require TURN. Configure `KIBU_TURN_URL`, `KIBU_TURN_USERNAME`, and `KIBU_TURN_CREDENTIAL`. Participants' browsers receive the TURN credentials.

## Repository layout

| Path | Contents |
| --- | --- |
| `app.py` | Flask entry point |
| `kibu/` | Application factory, routes, validation, security, database access, and demo seed |
| `database/schema.sql` | SQLite schema, constraints and indexes |
| `templates/` | Jinja pages and shared components |
| `static/` | CSS and JavaScript |
| `tests/` | Test suite and fixtures |
| `docs/` | [Architecture](docs/ARCHITECTURE.md) and [team learning guide](docs/TEAM_LEARNING_GUIDE.md) |

## MVP limits

Messages update when the page refreshes. Notifications stay in the application. Email verification, password reset, login rate limiting, account deletion, automated schema migrations, and a Content Security Policy are outside this MVP. Listings are closed to preserve applications and conversations. A withdrawn application still counts toward the one-application-per-listing rule. Dates use the server's local time. SQLite suits classroom workloads. A deployed version needs HTTPS, secure cookies, and a production WSGI server.
