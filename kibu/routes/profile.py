"""User profiles and secure CV upload/download."""

import os
import uuid

from flask import (Blueprint, abort, current_app, flash, g, redirect, render_template, request,
                   send_from_directory, url_for)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from ..db import execute, query_one, query_value
from ..security import login_required, role_required
from ..validators import validate_employer_profile, validate_password_change, validate_seeker_profile

bp = Blueprint("profile", __name__)

PDF_MAGIC = b"%PDF-"   # every real PDF file starts with these bytes


def load_profile(user):
    table = "seeker_profiles" if user["role"] == "seeker" else "employer_profiles"   # fixed strings
    return query_one(f"SELECT * FROM {table} WHERE user_id = ?", (user["id"],))


@bp.route("/profile", methods=["GET", "POST"])
@login_required
def edit():
    profile = load_profile(g.user)
    form, errors = dict(profile), {}
    if request.method == "POST":
        if g.user["role"] == "seeker":
            form, errors = validate_seeker_profile(request.form)
            if not errors:
                execute("""UPDATE seeker_profiles SET full_name = ?, location = ?, skills = ?, bio = ?, phone = ?
                           WHERE user_id = ?""",
                        (form["full_name"], form["location"], form["skills"], form["bio"], form["phone"], g.user["id"]))
        else:
            form, errors = validate_employer_profile(request.form)
            if not errors:
                execute("""UPDATE employer_profiles SET company_name = ?, location = ?, description = ?,
                                  phone = ?, website = ? WHERE user_id = ?""",
                        (form["company_name"], form["location"], form["description"], form["phone"],
                         form["website"], g.user["id"]))
        if not errors:
            flash("Profiliniz kaydedildi.", "success")
            return redirect(url_for("profile.edit"))
    return render_template("profile.html", form=form, errors=errors, profile=profile), (400 if errors else 200)


@bp.route("/profile/password", methods=["POST"])
@login_required
def change_password():
    data, errors = validate_password_change(request.form)
    stored_hash = query_value("SELECT password_hash FROM users WHERE id = ?", (g.user["id"],))
    if not errors and not check_password_hash(stored_hash, data["current_password"]):
        errors["current_password"] = "Mevcut şifre hatalı."
    if errors:
        flash(next(iter(errors.values())), "error")   # show the first problem as a toast
    else:
        execute("UPDATE users SET password_hash = ? WHERE id = ?",
                (generate_password_hash(data["new_password"]), g.user["id"]))
        flash("Şifreniz değiştirildi.", "success")
    return redirect(url_for("profile.edit") + "#password")


def _remove_cv_file(stored_name):
    if stored_name:
        path = os.path.join(current_app.config["UPLOAD_FOLDER"], stored_name)
        if os.path.exists(path):
            os.remove(path)


@bp.route("/profile/cv", methods=["POST"])
@role_required("seeker")
def upload_cv():
    file = request.files.get("cv")
    if file is None or not file.filename:
        flash("Lütfen bir PDF dosyası seçin.", "error")
        return redirect(url_for("profile.edit"))

    original = secure_filename(file.filename)        # removes "../", spaces, odd characters
    header = file.stream.read(5)
    file.stream.seek(0)
    if not original.lower().endswith(".pdf") or header != PDF_MAGIC:
        flash("Yalnızca PDF dosyası yükleyebilirsiniz.", "error")
        return redirect(url_for("profile.edit"))

    # Random name on disk: users can never choose or guess the stored path.
    stored = f"{uuid.uuid4().hex}.pdf"
    file.save(os.path.join(current_app.config["UPLOAD_FOLDER"], stored))

    old = query_value("SELECT cv_stored_name FROM seeker_profiles WHERE user_id = ?", (g.user["id"],))
    execute("UPDATE seeker_profiles SET cv_stored_name = ?, cv_original_name = ? WHERE user_id = ?",
            (stored, original or "cv.pdf", g.user["id"]))
    _remove_cv_file(old)
    flash("CV yüklendi.", "success")
    return redirect(url_for("profile.edit"))


@bp.route("/profile/cv/delete", methods=["POST"])
@role_required("seeker")
def delete_cv():
    old = query_value("SELECT cv_stored_name FROM seeker_profiles WHERE user_id = ?", (g.user["id"],))
    execute("UPDATE seeker_profiles SET cv_stored_name = NULL, cv_original_name = NULL WHERE user_id = ?",
            (g.user["id"],))
    _remove_cv_file(old)
    flash("CV silindi.", "success")
    return redirect(url_for("profile.edit"))


@bp.route("/cv/<int:user_id>")
@login_required
def download_cv(user_id):
    """Who may download a CV?  The owner, or an employer who received an
    application from this seeker for one of their own jobs."""
    allowed = g.user["id"] == user_id or (
        g.user["role"] == "employer" and query_value(
            """SELECT COUNT(*) FROM applications a JOIN jobs j ON j.id = a.job_id
               WHERE a.applicant_id = ? AND j.employer_id = ?""", (user_id, g.user["id"])) > 0)
    if not allowed:
        abort(403)
    row = query_one("SELECT cv_stored_name, cv_original_name FROM seeker_profiles WHERE user_id = ?", (user_id,))
    if row is None or not row["cv_stored_name"]:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], row["cv_stored_name"],
                               as_attachment=True, download_name=row["cv_original_name"] or "cv.pdf",
                               mimetype="application/pdf")
