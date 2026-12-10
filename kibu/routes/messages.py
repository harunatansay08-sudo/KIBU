"""Application-based messaging.

Every conversation = one application. The two participants are the applicant
and the employer who owns the job. The recipient is always computed on the
server (other_participant_id), never taken from the form, so a user cannot
send a message "as" someone else or to an unrelated person.
"""

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from ..db import execute, now_str, query_all
from ..security import login_required
from ..services import get_application_for_user, other_participant_id
from ..validators import validate_message

bp = Blueprint("messages", __name__)


def conversations_for(user):
    column = "a.applicant_id" if user["role"] == "seeker" else "j.employer_id"   # fixed strings only
    return query_all(f"""
        SELECT a.id, a.status, j.title AS job_title, j.company_name, sp.full_name AS applicant_name,
               (SELECT body FROM messages m WHERE m.application_id = a.id
                 ORDER BY m.created_at DESC, m.id DESC LIMIT 1)                       AS last_body,
               (SELECT MAX(created_at) FROM messages m WHERE m.application_id = a.id) AS last_at,
               (SELECT COUNT(*) FROM messages m
                 WHERE m.application_id = a.id AND m.recipient_id = ? AND m.is_read = 0) AS unread
        FROM applications a
        JOIN jobs j             ON j.id = a.job_id
        JOIN seeker_profiles sp ON sp.user_id = a.applicant_id
        WHERE {column} = ?
        ORDER BY COALESCE(last_at, a.created_at) DESC""", (user["id"], user["id"]))


@bp.route("/messages")
@login_required
def inbox():
    conversations = conversations_for(g.user)
    selected_id = request.args.get("app", type=int)
    if selected_id is None and conversations:
        selected_id = conversations[0]["id"]

    selected, messages = None, []
    if selected_id is not None:
        selected = get_application_for_user(selected_id, g.user)   # 403 for other people's chats
        # Mark messages sent TO me in this conversation as read.
        execute("UPDATE messages SET is_read = 1 WHERE application_id = ? AND recipient_id = ? AND is_read = 0",
                (selected_id, g.user["id"]))
        messages = query_all("SELECT * FROM messages WHERE application_id = ? ORDER BY created_at ASC, id ASC",
                             (selected_id,))
        # refresh unread counters in the list after marking as read
        conversations = conversations_for(g.user)
    return render_template("messages.html", conversations=conversations, selected=selected, messages=messages)


@bp.route("/applications/<int:application_id>/messages", methods=["POST"])
@login_required
def send(application_id):
    app_row = get_application_for_user(application_id, g.user)
    data, errors = validate_message(request.form)
    if errors:
        flash(errors["body"], "error")
    else:
        execute("""INSERT INTO messages (application_id, sender_id, recipient_id, body, created_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (application_id, g.user["id"], other_participant_id(app_row, g.user), data["body"], now_str()))
    return redirect(url_for("messages.inbox", app=application_id) + "#chat-end")
