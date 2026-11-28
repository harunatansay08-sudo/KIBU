"""Public pages: home, about, job search and job details. Plus notifications."""

from flask import Blueprint, abort, g, redirect, render_template, request, url_for

from ..constants import EMPLOYMENT_TYPES, LOCATIONS
from ..db import execute, query_all, query_one, query_value, tr_lower
from ..security import login_required

bp = Blueprint("main", __name__)


def job_counts():
    return {
        "jobs": query_value("SELECT COUNT(*) FROM jobs WHERE is_active = 1"),
        "companies": query_value("SELECT COUNT(DISTINCT employer_id) FROM jobs WHERE is_active = 1"),
        "cities": query_value("SELECT COUNT(DISTINCT location) FROM jobs WHERE is_active = 1"),
    }


def applied_job_ids():
    """Set of job ids the logged-in seeker already applied to (for 'Başvuruldu' labels)."""
    if g.user is None or g.user["role"] != "seeker":
        return set()
    rows = query_all("SELECT job_id FROM applications WHERE applicant_id = ?", (g.user["id"],))
    return {r["job_id"] for r in rows}


@bp.route("/")
def index():
    featured = query_all("SELECT * FROM jobs WHERE is_active = 1 ORDER BY created_at DESC, id DESC LIMIT 4")
    return render_template("index.html", featured=featured, counts=job_counts(), applied=applied_job_ids())


@bp.route("/about")
def about():
    return render_template("about.html")


@bp.route("/dashboard")
@login_required
def dashboard():
    return redirect(url_for("seeker.dashboard" if g.user["role"] == "seeker" else "employer.dashboard"))


JOBS_PER_PAGE = 10


def search_jobs(term, location, emp_type, page=1):
    """Build the job search query step by step.

    Only fixed SQL fragments are joined together; every user value goes into
    the `params` list and is sent separately with '?' placeholders.
    Returns (jobs_on_this_page, total_number_of_matches).
    """
    sql = " FROM jobs WHERE is_active = 1"
    params = []
    if term:
        # Escape LIKE wildcards so searching for "%" or "_" is literal.
        safe_term = tr_lower(term).replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        sql += (" AND tr_lower(title || ' ' || company_name || ' ' || tags || ' ' || description)"
                " LIKE ? ESCAPE '\\'")
        params.append(f"%{safe_term}%")
    if location in LOCATIONS:
        sql += " AND location = ?"
        params.append(location)
    if emp_type in EMPLOYMENT_TYPES:
        sql += " AND employment_type = ?"
        params.append(emp_type)
    total = query_value("SELECT COUNT(*)" + sql, params)
    # LIMIT/OFFSET: page 1 -> rows 0-9, page 2 -> rows 10-19, ...
    rows = query_all("SELECT *" + sql + " ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?",
                     params + [JOBS_PER_PAGE, (page - 1) * JOBS_PER_PAGE])
    return rows, total


@bp.route("/jobs")
def jobs():
    term = (request.args.get("q") or "").strip()[:100]
    location = request.args.get("location", "")
    emp_type = request.args.get("type", "")
    page = max(request.args.get("page", 1, type=int), 1)
    results, total = search_jobs(term, location, emp_type, page)
    pages = max((total + JOBS_PER_PAGE - 1) // JOBS_PER_PAGE, 1)   # ceiling division
    return render_template("jobs.html", jobs=results, total=total, page=page, pages=pages,
                           q=term, location=location, emp_type=emp_type, applied=applied_job_ids())


@bp.route("/companies/<int:employer_id>")
def company(employer_id):
    """Public company page: profile + the company's active vacancies."""
    profile = query_one("""SELECT ep.*, u.created_at AS member_since FROM employer_profiles ep
                           JOIN users u ON u.id = ep.user_id WHERE ep.user_id = ?""", (employer_id,))
    if profile is None:
        abort(404)
    jobs_list = query_all("SELECT * FROM jobs WHERE employer_id = ? AND is_active = 1 ORDER BY created_at DESC, id DESC",
                          (employer_id,))
    return render_template("company.html", company=profile, jobs=jobs_list, applied=applied_job_ids())


@bp.route("/jobs/<int:job_id>")
def job_detail(job_id):
    job = query_one("""SELECT j.*, ep.description AS company_description, ep.website AS company_website
                       FROM jobs j LEFT JOIN employer_profiles ep ON ep.user_id = j.employer_id
                       WHERE j.id = ?""", (job_id,))
    if job is None:
        abort(404)
    is_owner = g.user is not None and g.user["id"] == job["employer_id"]
    if not job["is_active"] and not is_owner:
        abort(404)   # unpublished jobs are visible only to their owner

    my_application = None
    if g.user and g.user["role"] == "seeker":
        my_application = query_one(
            "SELECT * FROM applications WHERE job_id = ? AND applicant_id = ?", (job_id, g.user["id"]))
    application_count = query_value("SELECT COUNT(*) FROM applications WHERE job_id = ?", (job_id,)) if is_owner else None
    return render_template("job_details.html", job=job, is_owner=is_owner,
                           my_application=my_application, application_count=application_count,
                           form={}, errors={})


@bp.route("/notifications")
@login_required
def notifications():
    items = query_all("SELECT * FROM notifications WHERE user_id = ? ORDER BY id DESC LIMIT 50", (g.user["id"],))
    # Rendering first, then marking as read, lets the page highlight the new ones.
    page = render_template("notifications.html", items=items)
    execute("UPDATE notifications SET is_read = 1 WHERE user_id = ? AND is_read = 0", (g.user["id"],))
    return page
