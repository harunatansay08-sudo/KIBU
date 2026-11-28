"""Employer pages: dashboard and managing the employer's own job listings."""

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from ..db import execute, now_str, query_all, query_one, query_value
from ..security import role_required
from ..services import APPLICATION_SELECT, interviews_for_user
from ..validators import validate_job

bp = Blueprint("employer", __name__, url_prefix="/employer")


def get_own_job(job_id):
    """Object-level access control for jobs: only the owner may edit."""
    job = query_one("SELECT * FROM jobs WHERE id = ?", (job_id,))
    if job is None:
        abort(404)
    if job["employer_id"] != g.user["id"]:
        abort(403)
    return job


@bp.route("/dashboard")
@role_required("employer")
def dashboard():
    uid = g.user["id"]
    stats = {
        "jobs": query_value("SELECT COUNT(*) FROM jobs WHERE employer_id = ? AND is_active = 1", (uid,)),
        "applications": query_value(
            "SELECT COUNT(*) FROM applications a JOIN jobs j ON j.id = a.job_id WHERE j.employer_id = ?", (uid,)),
        "pending": query_value(
            """SELECT COUNT(*) FROM applications a JOIN jobs j ON j.id = a.job_id
               WHERE j.employer_id = ? AND a.status = 'pending'""", (uid,)),
        "messages": query_value("SELECT COUNT(*) FROM messages WHERE recipient_id = ? AND is_read = 0", (uid,)),
    }
    recent = query_all(APPLICATION_SELECT + " WHERE j.employer_id = ? ORDER BY a.created_at DESC LIMIT 5", (uid,))
    return render_template("employer_dashboard.html", stats=stats, recent=recent,
                           interviews=interviews_for_user(g.user, upcoming_only=True)[:3])


@bp.route("/jobs")
@role_required("employer")
def my_jobs():
    jobs = query_all("""
        SELECT j.*, (SELECT COUNT(*) FROM applications a WHERE a.job_id = j.id) AS application_count
        FROM jobs j WHERE j.employer_id = ? ORDER BY j.created_at DESC, j.id DESC""", (g.user["id"],))
    return render_template("my_jobs.html", jobs=jobs)


@bp.route("/jobs/new", methods=["GET", "POST"])
@role_required("employer")
def new_job():
    profile = query_one("SELECT * FROM employer_profiles WHERE user_id = ?", (g.user["id"],))
    form = {"company_name": profile["company_name"], "location": profile["location"], "employment_type": "full_time"}
    errors = {}
    if request.method == "POST":
        form, errors = validate_job(request.form)
        if not errors:
            job_id = execute(
                """INSERT INTO jobs (employer_id, title, company_name, location, employment_type,
                                     salary, description, tags, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (g.user["id"], form["title"], form["company_name"], form["location"], form["employment_type"],
                 form["salary"] or "Mülakatta", form["description"], form["tags"], now_str()))
            flash("✅ İlan yayınlandı!", "success")
            return redirect(url_for("main.job_detail", job_id=job_id))
    return render_template("job_form.html", form=form, errors=errors, job=None), (400 if errors else 200)


@bp.route("/jobs/<int:job_id>/edit", methods=["GET", "POST"])
@role_required("employer")
def edit_job(job_id):
    job = get_own_job(job_id)
    form, errors = dict(job), {}
    if request.method == "POST":
        form, errors = validate_job(request.form)
        if not errors:
            execute(
                """UPDATE jobs SET title = ?, company_name = ?, location = ?, employment_type = ?,
                                   salary = ?, description = ?, tags = ?
                   WHERE id = ? AND employer_id = ?""",
                (form["title"], form["company_name"], form["location"], form["employment_type"],
                 form["salary"] or "Mülakatta", form["description"], form["tags"], job_id, g.user["id"]))
            flash("İlan güncellendi.", "success")
            return redirect(url_for("employer.my_jobs"))
    return render_template("job_form.html", form=form, errors=errors, job=job), (400 if errors else 200)


@bp.route("/jobs/<int:job_id>/toggle", methods=["POST"])
@role_required("employer")
def toggle_job(job_id):
    """Publish / unpublish. We do not hard-delete jobs, so applications,
    messages and interviews linked to them are kept."""
    job = get_own_job(job_id)
    new_value = 0 if job["is_active"] else 1
    execute("UPDATE jobs SET is_active = ? WHERE id = ? AND employer_id = ?", (new_value, job_id, g.user["id"]))
    flash("İlan yeniden yayında." if new_value else "İlan yayından kaldırıldı.", "success")
    return redirect(url_for("employer.my_jobs"))
