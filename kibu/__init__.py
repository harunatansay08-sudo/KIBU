"""KİBU application factory.

create_app() builds and configures the Flask application:
  1. configuration (database path, secret key, cookie settings, upload limit)
  2. database setup (tables are created automatically if missing)
  3. request hooks (load the user, check CSRF, add security headers)
  4. blueprints (groups of routes: auth, main, seeker, employer, ...)
  5. template helpers (filters, navigation, unread counters)
  6. error pages
"""

import os
import secrets
from pathlib import Path

from flask import Flask, flash, g, redirect, render_template, request, url_for

from . import db
from .constants import (APPLICATION_STATUSES, EMPLOYER_STATUS_CHOICES, EMPLOYMENT_TYPES,
                        INTERVIEW_MODES, LOCATIONS, ROLES, WITHDRAWABLE_STATUSES)
from .security import add_security_headers, csrf_protect, generate_csrf_token, load_logged_in_user
from .services import display_name, unread_message_count, unread_notification_count
from .templating import register_template_filters, navigation_for

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_secret_key(instance_path):
    """Use KIBU_SECRET_KEY if set; otherwise create a random key once and keep it
    in instance/secret_key (git-ignored). Nothing secret is hard-coded."""
    env_key = os.environ.get("KIBU_SECRET_KEY")
    if env_key:
        return env_key
    key_file = Path(instance_path) / "secret_key"
    if key_file.exists():
        return key_file.read_text(encoding="utf-8").strip()
    key = secrets.token_hex(32)
    key_file.write_text(key, encoding="utf-8")
    return key


def create_app(test_config=None):
    instance = BASE_DIR / "instance"
    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "templates"),
        static_folder=str(BASE_DIR / "static"),
        instance_path=str(instance),
    )

    app.config.from_mapping(
        SECRET_KEY=None,
        DATABASE=str(instance / "kibu.sqlite3"),
        UPLOAD_FOLDER=str(instance / "uploads"),
        MAX_CONTENT_LENGTH=2 * 1024 * 1024,      # 2 MB: max request size (CV upload)
        SESSION_COOKIE_HTTPONLY=True,            # JavaScript cannot read the session cookie
        SESSION_COOKIE_SAMESITE="Lax",           # cookie not sent on cross-site POSTs
        SESSION_COOKIE_SECURE=os.environ.get("KIBU_SECURE_COOKIES") == "1",  # enable behind HTTPS
        CSRF_ENABLED=True,
        SEED_DEMO=True,                          # add demo data when the DB is empty
    )
    if test_config:
        app.config.update(test_config)

    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    if not app.config["SECRET_KEY"]:
        app.config["SECRET_KEY"] = _load_secret_key(app.instance_path)

    # --- database ----------------------------------------------------------
    db.init_app(app)
    with app.app_context():
        db.init_db()                       # safe: CREATE TABLE IF NOT EXISTS
        if app.config["SEED_DEMO"] and db.is_empty():
            from .seed import seed_demo_data
            seed_demo_data()

    # --- request hooks (order matters: user first, then CSRF) ---------------
    app.before_request(load_logged_in_user)
    app.before_request(csrf_protect)
    app.after_request(add_security_headers)

    # --- blueprints ----------------------------------------------------------
    from .routes import applications, auth, employer, main, messages, profile, seeker, video
    for module in (auth, main, seeker, employer, applications, messages, profile, video):
        app.register_blueprint(module.bp)

    # --- template helpers ------------------------------------------------------
    register_template_filters(app)

    @app.context_processor
    def inject_globals():
        user = g.get("user")
        unread_msgs = unread_message_count(user["id"]) if user else 0
        return {
            "current_user": user,
            "current_user_name": display_name(user),
            "csrf_token": generate_csrf_token,
            "unread_messages": unread_msgs,
            "unread_notifications": unread_notification_count(user["id"]) if user else 0,
            "nav_items": navigation_for(user, unread_msgs),
            "LOCATIONS": LOCATIONS,
            "EMPLOYMENT_TYPES": EMPLOYMENT_TYPES,
            "APPLICATION_STATUSES": APPLICATION_STATUSES,
            "EMPLOYER_STATUS_CHOICES": EMPLOYER_STATUS_CHOICES,
            "WITHDRAWABLE_STATUSES": WITHDRAWABLE_STATUSES,
            "INTERVIEW_MODES": INTERVIEW_MODES,
            "ROLES": ROLES,
        }

    # --- error pages ---------------------------------------------------------------
    def error_page(code, title, text):
        return render_template("error.html", code=code, title=title, text=text), code

    @app.errorhandler(400)
    def bad_request(e):
        return error_page(400, "Geçersiz istek", getattr(e, "description", "") or "İstek işlenemedi.")

    @app.errorhandler(403)
    def forbidden(_e):
        return error_page(403, "Erişim engellendi", "Bu sayfaya veya kayda erişim yetkiniz yok.")

    @app.errorhandler(404)
    def not_found(_e):
        return error_page(404, "Sayfa bulunamadı", "Aradığınız sayfa veya kayıt mevcut değil.")

    @app.errorhandler(500)
    def server_error(_e):
        return error_page(500, "Beklenmeyen bir hata oluştu",
                          "İşleminiz tamamlanamadı. Lütfen biraz sonra tekrar deneyin.")

    @app.errorhandler(405)
    def method_not_allowed(_e):
        return error_page(405, "Geçersiz işlem", "Bu adres bu şekilde kullanılamaz.")

    @app.errorhandler(413)
    def too_large(_e):
        flash("Dosya çok büyük. En fazla 2 MB yükleyebilirsiniz.", "error")
        return redirect(request.referrer or url_for("main.index"))

    return app
