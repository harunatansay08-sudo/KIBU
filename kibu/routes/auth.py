"""Registration, login and logout."""

import sqlite3

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from ..db import get_db, now_str, query_one
from ..security import is_safe_next
from ..validators import validate_registration

bp = Blueprint("auth", __name__)


def dashboard_url(user):
    return url_for("seeker.dashboard" if user["role"] == "seeker" else "employer.dashboard")


def start_session(user_id):
    """Log the user in. session.clear() first prevents 'session fixation'."""
    session.clear()
    session["user_id"] = user_id


@bp.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(dashboard_url(g.user))

    form, errors = {"role": request.args.get("role", "seeker")}, {}
    if request.method == "POST":
        form, errors = validate_registration(request.form)
        if not errors:
            conn = get_db()
            try:
                # Two INSERTs that must succeed together -> one transaction.
                with conn:
                    cur = conn.execute(
                        "INSERT INTO users (email, password_hash, role, created_at) VALUES (?, ?, ?, ?)",
                        (form["email"], generate_password_hash(form["password"]), form["role"], now_str()),
                    )
                    user_id = cur.lastrowid
                    if form["role"] == "seeker":
                        conn.execute(
                            "INSERT INTO seeker_profiles (user_id, full_name, location) VALUES (?, ?, ?)",
                            (user_id, form["full_name"], form["location"]),
                        )
                    else:
                        conn.execute(
                            "INSERT INTO employer_profiles (user_id, company_name, location) VALUES (?, ?, ?)",
                            (user_id, form["company_name"], form["location"]),
                        )
            except sqlite3.IntegrityError:
                # UNIQUE(email) in the schema rejected a duplicate address.
                errors["email"] = "Bu e-posta adresiyle zaten bir hesap var."
            else:
                start_session(user_id)
                flash("Hesabınız oluşturuldu. KİBU'ya hoş geldiniz!", "success")
                return redirect(url_for("seeker.dashboard" if form["role"] == "seeker" else "employer.dashboard"))
        form.pop("password", None)  # never send the password back to the page
    return render_template("register.html", form=form, errors=errors), (400 if errors else 200)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(dashboard_url(g.user))

    email, error = "", None
    next_url = request.values.get("next", "")
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        user = query_one("SELECT * FROM users WHERE email = ?", (email,))
        # Same message for "no such user" and "wrong password": we do not reveal
        # which e-mail addresses are registered.
        if user is None or not check_password_hash(user["password_hash"], password):
            error = "E-posta veya şifre hatalı."
        else:
            start_session(user["id"])
            flash("Giriş yapıldı.", "success")
            return redirect(next_url if is_safe_next(next_url) else dashboard_url(user))
    return render_template("login.html", email=email, error=error, next_url=next_url), (401 if error else 200)


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("Çıkış yaptınız.", "success")
    return redirect(url_for("main.index"))
