"""Reusable database queries shared by several route files.

The most important function here is get_application_for_user():
it is the single place that decides whether the logged-in user may
see/change an application, its messages and its interviews.
"""

from flask import abort

from .db import execute, now_str, query_all, query_one, query_value

# One SELECT reused everywhere we need "an application with its job and people".
APPLICATION_SELECT = """
    SELECT a.*, j.title AS job_title, j.company_name, j.location AS job_location,
           j.employment_type, j.employer_id, j.is_active AS job_is_active,
           sp.full_name AS applicant_name, sp.location AS applicant_location,
           sp.skills AS applicant_skills, sp.bio AS applicant_bio, sp.phone AS applicant_phone,
           sp.cv_original_name AS applicant_cv, u.email AS applicant_email
    FROM applications a
    JOIN jobs j             ON j.id = a.job_id
    JOIN seeker_profiles sp ON sp.user_id = a.applicant_id
    JOIN users u            ON u.id = a.applicant_id
"""


def get_application_for_user(application_id, user):
    """Return the application if `user` is a participant, otherwise abort.

    Participants are exactly two people:
      * the job seeker who applied     (applications.applicant_id)
      * the employer who owns the job  (jobs.employer_id)
    404 = it does not exist, 403 = it exists but belongs to someone else.
    """
    app_row = query_one(APPLICATION_SELECT + " WHERE a.id = ?", (application_id,))
    if app_row is None:
        abort(404)
    if user["id"] not in (app_row["applicant_id"], app_row["employer_id"]):
        abort(403)
    return app_row


def other_participant_id(app_row, user):
    return app_row["employer_id"] if user["id"] == app_row["applicant_id"] else app_row["applicant_id"]


def display_name(user):
    """Name shown in the sidebar: full name or company name."""
    if user is None:
        return ""
    if user["role"] == "seeker":
        name = query_value("SELECT full_name FROM seeker_profiles WHERE user_id = ?", (user["id"],))
    else:
        name = query_value("SELECT company_name FROM employer_profiles WHERE user_id = ?", (user["id"],))
    return name or user["email"]


def create_notification(user_id, message, link=""):
    execute(
        "INSERT INTO notifications (user_id, message, link, created_at) VALUES (?, ?, ?, ?)",
        (user_id, message, link, now_str()),
    )


def unread_message_count(user_id):
    return query_value(
        "SELECT COUNT(*) FROM messages WHERE recipient_id = ? AND is_read = 0", (user_id,)
    )


def unread_notification_count(user_id):
    return query_value(
        "SELECT COUNT(*) FROM notifications WHERE user_id = ? AND is_read = 0", (user_id,)
    )


def interviews_for_user(user, upcoming_only=False):
    """Interviews the user takes part in (as applicant or as employer)."""
    column = "a.applicant_id" if user["role"] == "seeker" else "j.employer_id"
    sql = f"""
        SELECT i.*, a.id AS application_id, a.status AS application_status,
               j.title AS job_title, j.company_name, sp.full_name AS applicant_name
        FROM interviews i
        JOIN applications a     ON a.id = i.application_id
        JOIN jobs j             ON j.id = a.job_id
        JOIN seeker_profiles sp ON sp.user_id = a.applicant_id
        WHERE {column} = ?
    """
    # `column` is chosen from two fixed strings above, never from user input.
    params = [user["id"]]
    if upcoming_only:
        sql += " AND i.status = 'scheduled' AND i.scheduled_at >= ?"
        params.append(now_str()[:16])
    sql += " ORDER BY i.scheduled_at ASC"
    return query_all(sql, params)
