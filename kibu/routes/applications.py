"""Applications (both roles), status updates and interview scheduling."""

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from ..constants import APPLICATION_STATUSES, WITHDRAWABLE_STATUSES
from ..db import execute, get_db, now_str, query_all, query_one
from ..security import is_safe_next, login_required, role_required
from ..services import (APPLICATION_SELECT, create_notification, get_application_for_user,
                        interviews_for_user)
from ..validators import validate_interview, validate_interview_response, validate_status
from .video import video_window

bp = Blueprint("applications", __name__)


@bp.route("/applications")
@login_required
def list_applications():
    if g.user["role"] == "seeker":
        rows = query_all(APPLICATION_SELECT + " WHERE a.applicant_id = ? ORDER BY a.created_at DESC", (g.user["id"],))
        return render_template("applications.html", applications=rows)

    # Employer: applications to MY jobs only, with optional filters.
    job_filter = request.args.get("job", type=int)
    status_filter = request.args.get("status", "")
    sql = APPLICATION_SELECT + " WHERE j.employer_id = ?"
    params = [g.user["id"]]
    if job_filter:
        sql += " AND j.id = ?"
        params.append(job_filter)
    if status_filter in APPLICATION_STATUSES:
        sql += " AND a.status = ?"
        params.append(status_filter)
    sql += " ORDER BY a.created_at DESC"
    my_jobs = query_all("SELECT id, title FROM jobs WHERE employer_id = ? ORDER BY title", (g.user["id"],))
    return render_template("employer_applications.html", applications=query_all(sql, params),
                           my_jobs=my_jobs, job_filter=job_filter, status_filter=status_filter)


@bp.route("/applications/<int:application_id>")
@login_required
def detail(application_id):
    app_row = get_application_for_user(application_id, g.user)   # 403/404 if not a participant
    interviews = query_all("SELECT * FROM interviews WHERE application_id = ? ORDER BY scheduled_at DESC",
                           (application_id,))
    message_count = query_one("SELECT COUNT(*) AS n FROM messages WHERE application_id = ?", (application_id,))["n"]
    return render_template("application_detail.html", app=app_row, interviews=interviews,
                           message_count=message_count, form={}, errors={})


@bp.route("/applications/<int:application_id>/status", methods=["POST"])
@role_required("employer")
def update_status(application_id):
    app_row = get_application_for_user(application_id, g.user)
    if g.user["id"] != app_row["employer_id"]:
        abort(403)      # only the job owner may change status
    data, errors = validate_status(request.form)
    if app_row["status"] == "withdrawn":
        flash("Aday bu başvuruyu geri çekti; durum değiştirilemez.", "error")
    elif errors:
        flash(errors["status"], "error")
    elif data["status"] != app_row["status"]:
        execute("UPDATE applications SET status = ?, updated_at = ? WHERE id = ?",
                (data["status"], now_str(), application_id))
        label = APPLICATION_STATUSES[data["status"]][0]
        create_notification(app_row["applicant_id"],
                            f"“{app_row['job_title']}” başvurunuzun durumu güncellendi: {label}",
                            url_for("applications.detail", application_id=application_id))
        flash("Başvuru durumu güncellendi.", "success")
    next_url = request.form.get("next", "")
    return redirect(next_url if is_safe_next(next_url)
                    else url_for("applications.detail", application_id=application_id))


@bp.route("/applications/<int:application_id>/interviews", methods=["POST"])
@role_required("employer")
def schedule_interview(application_id):
    app_row = get_application_for_user(application_id, g.user)
    if g.user["id"] != app_row["employer_id"]:
        abort(403)
    if app_row["status"] in ("rejected", "withdrawn"):
        flash("Reddedilmiş veya geri çekilmiş bir başvuru için mülakat planlanamaz.", "error")
        return redirect(url_for("applications.detail", application_id=application_id))

    form, errors = validate_interview(request.form)
    if errors:
        interviews = query_all("SELECT * FROM interviews WHERE application_id = ? ORDER BY scheduled_at DESC",
                               (application_id,))
        flash("Mülakat kaydedilemedi. Lütfen formu kontrol edin.", "error")
        return render_template("application_detail.html", app=app_row, interviews=interviews,
                               message_count=0, form=request.form, errors=errors, open_interview=True), 400

    ts = now_str()
    conn = get_db()
    with conn:   # interview + status change saved together
        conn.execute(
            """INSERT INTO interviews (application_id, scheduled_at, mode, location, notes, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (application_id, form["scheduled_at"], form["mode"], form["location"], form["notes"], ts))
        conn.execute("UPDATE applications SET status = 'interview', updated_at = ? WHERE id = ?", (ts, application_id))
    create_notification(app_row["applicant_id"],
                        f"📅 “{app_row['job_title']}” için mülakata davet edildiniz: {form['scheduled_at']}",
                        url_for("applications.detail", application_id=application_id))
    flash("Mülakat planlandı ve adaya bildirildi.", "success")
    return redirect(url_for("applications.detail", application_id=application_id))


@bp.route("/interviews/<int:interview_id>/cancel", methods=["POST"])
@role_required("employer")
def cancel_interview(interview_id):
    interview = query_one("SELECT * FROM interviews WHERE id = ?", (interview_id,))
    if interview is None:
        abort(404)
    app_row = get_application_for_user(interview["application_id"], g.user)
    if g.user["id"] != app_row["employer_id"]:
        abort(403)
    execute("UPDATE interviews SET status = 'cancelled' WHERE id = ?", (interview_id,))
    create_notification(app_row["applicant_id"],
                        f"“{app_row['job_title']}” mülakatı iptal edildi ({interview['scheduled_at']}).",
                        url_for("applications.detail", application_id=app_row["id"]))
    flash("Mülakat iptal edildi.", "success")
    return redirect(url_for("applications.detail", application_id=app_row["id"]))


@bp.route("/applications/<int:application_id>/withdraw", methods=["POST"])
@role_required("seeker")
def withdraw(application_id):
    """The applicant cancels their own application while the process is open."""
    app_row = get_application_for_user(application_id, g.user)
    if g.user["id"] != app_row["applicant_id"]:
        abort(403)
    if app_row["status"] not in WITHDRAWABLE_STATUSES:
        flash("Bu başvuru artık geri çekilemez.", "error")
        return redirect(url_for("applications.detail", application_id=application_id))

    ts = now_str()
    conn = get_db()
    with conn:   # status change + cancel open interviews together
        conn.execute("UPDATE applications SET status = 'withdrawn', updated_at = ? WHERE id = ?", (ts, application_id))
        conn.execute("UPDATE interviews SET status = 'cancelled' WHERE application_id = ? AND status = 'scheduled'",
                     (application_id,))
    create_notification(app_row["employer_id"],
                        f"{app_row['applicant_name']} “{app_row['job_title']}” başvurusunu geri çekti.",
                        url_for("applications.detail", application_id=application_id))
    flash("Başvurunuz geri çekildi.", "success")
    return redirect(url_for("applications.detail", application_id=application_id))


@bp.route("/interviews/<int:interview_id>/respond", methods=["POST"])
@role_required("seeker")
def respond_interview(interview_id):
    """The applicant confirms the proposed time or says it does not suit them."""
    interview = query_one("SELECT * FROM interviews WHERE id = ?", (interview_id,))
    if interview is None:
        abort(404)
    app_row = get_application_for_user(interview["application_id"], g.user)
    if g.user["id"] != app_row["applicant_id"]:
        abort(403)
    data, errors = validate_interview_response(request.form)
    if errors or interview["status"] != "scheduled":
        flash("Bu mülakata yanıt verilemez.", "error")
        return redirect(url_for("applications.detail", application_id=app_row["id"]))

    execute("UPDATE interviews SET applicant_response = ? WHERE id = ?", (data["response"], interview_id))
    answer = "onayladı ✅" if data["response"] == "accepted" else "uygun olmadığını bildirdi ❌"
    create_notification(app_row["employer_id"],
                        f"{app_row['applicant_name']}, {interview['scheduled_at']} mülakatını {answer}",
                        url_for("applications.detail", application_id=app_row["id"]))
    flash("Yanıtınız işverene iletildi." + ("" if data["response"] == "accepted"
                                             else " Yeni bir zaman önermek için mesaj gönderebilirsiniz."), "success")
    return redirect(url_for("applications.detail", application_id=app_row["id"]))


@bp.route("/interviews")
@login_required
def interviews():
    rows = interviews_for_user(g.user)
    now = now_str()[:16]
    upcoming = [
        i for i in rows if i["status"] == "scheduled" and
        (i["scheduled_at"] >= now or video_window(i) == "open")
    ]
    past = [i for i in rows if i not in upcoming]
    return render_template("interviews.html", upcoming=upcoming, past=list(reversed(past)))
