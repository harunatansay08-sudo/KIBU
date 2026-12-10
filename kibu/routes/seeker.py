"""Job seeker pages: dashboard and applying for a job."""

import sqlite3

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from ..db import get_db, now_str, query_all, query_one, query_value
from ..security import role_required
from ..services import APPLICATION_SELECT, create_notification, display_name, interviews_for_user
from ..validators import validate_application

bp = Blueprint("seeker", __name__, url_prefix="/seeker")


@bp.route("/dashboard")
@role_required("seeker")
def dashboard():
    uid = g.user["id"]
    applications = query_all(APPLICATION_SELECT + " WHERE a.applicant_id = ? ORDER BY a.updated_at DESC LIMIT 5", (uid,))
    stats = {
        "applications": query_value("SELECT COUNT(*) FROM applications WHERE applicant_id = ?", (uid,)),
        "interviews": len(interviews_for_user(g.user, upcoming_only=True)),
        "messages": query_value("SELECT COUNT(*) FROM messages WHERE recipient_id = ? AND is_read = 0", (uid,)),
    }
    # Suggest the newest active jobs the seeker has not applied to yet.
    suggestions = query_all("""
        SELECT * FROM jobs WHERE is_active = 1
          AND id NOT IN (SELECT job_id FROM applications WHERE applicant_id = ?)
        ORDER BY created_at DESC, id DESC LIMIT 4""", (uid,))
    return render_template("seeker_dashboard.html", applications=applications, stats=stats,
                           interviews=interviews_for_user(g.user, upcoming_only=True)[:3],
                           suggestions=suggestions, applied=set())


@bp.route("/jobs/<int:job_id>/apply", methods=["POST"])
@role_required("seeker")
def apply(job_id):
    job = query_one("SELECT * FROM jobs WHERE id = ?", (job_id,))
    if job is None or not job["is_active"]:
        abort(404)

    form, errors = validate_application(request.form)
    if errors:
        flash(errors["note"], "error")
        return redirect(url_for("main.job_detail", job_id=job_id))

    existing = query_one("SELECT id FROM applications WHERE job_id = ? AND applicant_id = ?", (job_id, g.user["id"]))
    if existing:
        flash("Bu ilana zaten başvurdunuz.", "error")
        return redirect(url_for("applications.detail", application_id=existing["id"]))

    ts = now_str()
    try:
        conn = get_db()
        with conn:
            cur = conn.execute(
                """INSERT INTO applications (job_id, applicant_id, note, status, created_at, updated_at)
                   VALUES (?, ?, ?, 'pending', ?, ?)""",
                (job_id, g.user["id"], form["note"], ts, ts))
    except sqlite3.IntegrityError:
        # Second safety net: UNIQUE(job_id, applicant_id) in the schema
        # (e.g. the user double-clicked and two requests arrived together).
        flash("Bu ilana zaten başvurdunuz.", "error")
        return redirect(url_for("main.job_detail", job_id=job_id))

    application_id = cur.lastrowid
    create_notification(job["employer_id"],
                        f"Yeni başvuru: {display_name(g.user)} → {job['title']}",
                        url_for("applications.detail", application_id=application_id))
    flash("🎉 Başvurunuz başarıyla gönderildi!", "success")
    return redirect(url_for("applications.detail", application_id=application_id))
