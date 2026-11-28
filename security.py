"""Authentication, authorization and CSRF helpers.

Three layers of protection are used in KİBU:
1. Authentication  – "Who are you?"        -> login_required
2. Role check      – "Are you an employer?" -> role_required("employer")
3. Object check    – "Is THIS application yours?" -> services.get_application_for_user
JavaScript never makes these decisions; Flask enforces them on the server.
"""

from functools import wraps
import secrets

from flask import abort, current_app, flash, g, redirect, request, session, url_for

from .db import query_one

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def load_logged_in_user():
    """Runs before every request: puts the logged-in user (or None) on g.user."""
    user_id = session.get("user_id")
    g.user = None
    if user_id is not None:
        g.user = query_one("SELECT id, email, role, created_at FROM users WHERE id = ?", (user_id,))
        if g.user is None:          # account no longer exists -> forget the session
            session.clear()


# --- CSRF -------------------------------------------------------------------
# A random token is kept in the (signed) session cookie and also printed as a
# hidden <input name="csrf_token"> in every form. A malicious external site can
# make the browser send our cookie, but it cannot read the token, so its
# forged POST request will be rejected.

def generate_csrf_token():
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_urlsafe(32)
    return session["_csrf_token"]


def csrf_protect():
    if not current_app.config.get("CSRF_ENABLED", True):
        return
    if request.method not in UNSAFE_METHODS:
        return
    expected = session.get("_csrf_token")
    sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
    if not expected or not sent or not secrets.compare_digest(expected, sent):
        abort(400, description="Güvenlik doğrulaması başarısız oldu (CSRF). Sayfayı yenileyip tekrar deneyin.")


# --- Decorators ---------------------------------------------------------------

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("Bu sayfayı görmek için giriş yapmalısınız.", "error")
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def role_required(role):
    """Usage: @role_required("employer") — implies login_required."""
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                flash("Bu sayfayı görmek için giriş yapmalısınız.", "error")
                return redirect(url_for("auth.login", next=request.path))
            if g.user["role"] != role:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def is_safe_next(target):
    """Only allow redirects to our own site (prevents 'open redirect' attacks)."""
    return bool(target) and target.startswith("/") and not target.startswith("//") and "\\" not in target


def add_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    return response
