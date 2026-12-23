# KİBU team learning guide

## Everyone | Explain a request from browser to database

Follow one job application from the Jinja form to Flask. The browser submits a POST, Flask checks the session and CSRF token, a route validates the form, and a transaction saves the application. The route redirects to a GET and the next page displays feedback. For a presentation, show the same record from both account roles.

## Harun | Project Lead and Systems Analyst

- **Actors and use cases.** Visitors browse listings. Applicants apply, track status and confirm interviews. Employers publish listings, review applications and schedule interviews.
- **Application states.** The main progression is pending, under review, interview, and accepted. Rejection and withdrawal are alternate outcomes. Interview acceptance records attendance intent and has its own status.
- **Component coordination.** Follow one requirement through the route, database relationship, screen and test. Use a real job application to explain why each component exists.
- **Test strategy.** Describe the difference between isolated validation and an integration test that follows a complete workflow. Run `python -m pytest -v` to rehearse verification.

## Mehmet | Backend Developer and Database Coordinator

- **Routes and decorators.** A Flask route maps a URL and method to a function. A role decorator checks whether the account can perform the action.
- **Queries and joins.** Bind values with SQLite parameters. Join jobs, employer profiles, applicants and applications to render a complete review screen.
- **Transactions.** Scheduling creates an interview and changes the application stage. A transaction groups those related writes.
- **Passwords.** Explain the purpose of password hashing and how Werkzeug verifies an entered password against the stored hash.
- **Message access.** Each conversation belongs to an application. The route checks that the account participates in that application before reading or writing messages.

## Kerem | Frontend Developer and UI/UX Designer

- **Template inheritance.** `base.html` supplies the layout. Individual pages define the title and main content. Macros render shared UI elements.
- **Jinja syntax.** Show a variable, a conditional section and a loop over job listings. Explain how automatic escaping protects rendered user-supplied text.
- **Forms and errors.** Associate labels with fields, retain submitted values after validation errors and point the user to the field that needs attention.
- **Responsive design.** Explain the desktop sidebar, mobile bottom navigation and how cards and forms respond to narrow screens.
- **User flow.** Compare what an applicant needs to find a job with what an employer needs to review an application.

## Nevzat Berkan | Frontend Developer and JavaScript Specialist

- **Initialization and DOM events.** Explain how page behavior attaches to controls after the script loads.
- **Toast feedback.** Flask supplies flash messages and JavaScript dismisses the rendered toasts.
- **Modals and confirmations.** Demonstrate opening and closing the interview modal. Explain how confirmation pauses form submission until the user chooses to proceed.
- **Form validation.** Show required-field, matching-password and future-date feedback. Server validation applies independently of browser validation.
- **Other interactions.** Demonstrate search filter submission, unread indicators, Enter to send and Shift+Enter for a new message line.

## Practice questions

| Question | Point to explain |
| --- | --- |
| How do you prevent duplicate applications? | A unique database constraint on the job and applicant pair. |
| When does a notification appear? | When a workflow event creates a notification for the other account. |
| How does an employer know the applicant accepted? | The same interview record stores the response and a notification alerts the employer. |
| How does KİBU persist work after a restart? | The SQLite database is stored under `instance/`. |
| Why use both JavaScript and server-side validation? | Browser checks give immediate feedback. Server checks enforce the rules on every write. |
| How do you test without affecting the demo? | The pytest fixtures create a temporary database for each test. |
