"""Jinja2 helpers: date formatting, initials, and the role-based menu."""

from datetime import datetime

from flask import url_for

from .constants import APPLICATION_STATUSES, EMPLOYMENT_TYPES, INTERVIEW_MODES, INTERVIEW_RESPONSES

TR_MONTHS = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]

# Soft background colours used for company/candidate avatars (from the prototype).
AVATAR_COLORS = ["#e8f0ff", "#eeeaff", "#fff0e5", "#ffedf5", "#ecfaf2", "#eaf8f6"]


def _parse(value):
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(value, fmt)
        except (TypeError, ValueError):
            continue
    return None


def format_datetime(value):
    d = _parse(value)
    return f"{d.day} {TR_MONTHS[d.month - 1]} {d.year}, {d:%H:%M}" if d else (value or "")


def format_date(value):
    d = _parse(value)
    return f"{d.day} {TR_MONTHS[d.month - 1]}" if d else (value or "")


def format_time(value):
    d = _parse(value)
    return f"{d:%H:%M}" if d else ""


def initials(name):
    parts = [p for p in (name or "").split() if p]
    return ("".join(p[0] for p in parts[:2]) or "?").upper()


def avatar_color(key):
    return AVATAR_COLORS[sum(map(ord, str(key))) % len(AVATAR_COLORS)]


def register_template_filters(app):
    app.jinja_env.filters.update(
        dt=format_datetime,
        date_short=format_date,
        time_only=format_time,
        initials=initials,
        avatar_color=avatar_color,
        status_label=lambda s: APPLICATION_STATUSES.get(s, (s, "blue"))[0],
        status_color=lambda s: APPLICATION_STATUSES.get(s, (s, "blue"))[1],
        employment_label=lambda t: EMPLOYMENT_TYPES.get(t, t),
        interview_mode_label=lambda m: INTERVIEW_MODES.get(m, m),
        response_label=lambda r: INTERVIEW_RESPONSES.get(r, (r, ""))[0],
        response_color=lambda r: INTERVIEW_RESPONSES.get(r, (r, ""))[1],
        tag_list=lambda tags: [t.strip() for t in (tags or "").split(",") if t.strip()],
    )


def navigation_for(user, unread_messages=0):
    """Menu items for the sidebar (desktop) and bottom tab bar (mobile).

    Each item: endpoint, icon, label, badge, active-endpoints, mobile(bool).
    """
    def item(endpoint, icon, label, match=None, badge=0, mobile=True, short=None):
        return {"url": url_for(endpoint), "icon": icon, "label": label, "short": short or label,
                "match": match or [endpoint], "badge": badge, "mobile": mobile}

    if user is None:
        return [
            item("main.index", "home", "Ana sayfa"),
            item("main.jobs", "briefcase", "İş ilanları", ["main.jobs", "main.job_detail"], short="İlanlar"),
            item("main.about", "spark", "Nasıl çalışır?", short="Hakkında"),
            item("auth.login", "user", "Giriş yap", ["auth.login", "auth.register"], short="Giriş"),
        ]
    if user["role"] == "seeker":
        return [
            item("seeker.dashboard", "home", "Ana sayfa"),
            item("main.jobs", "briefcase", "İş ilanları", ["main.jobs", "main.job_detail"], short="İlanlar"),
            item("applications.list_applications", "clipboard", "Başvurularım",
                 ["applications.list_applications", "applications.detail"], short="Başvurular"),
            item("applications.interviews", "video", "İNTERVİEW",
                 ["applications.interviews", "video.room"]),
            item("messages.inbox", "message", "Mesajlar", badge=unread_messages),
            item("profile.edit", "user", "Profilim", short="Profil"),
            item("main.about", "spark", "Nasıl çalışır?", mobile=False),
        ]
    return [
        item("employer.dashboard", "home", "Genel bakış", short="Panel"),
        item("employer.my_jobs", "briefcase", "İlanlarım",
             ["employer.my_jobs", "employer.new_job", "employer.edit_job"], short="İlanlar"),
        item("applications.list_applications", "users", "Başvurular",
             ["applications.list_applications", "applications.detail"]),
        item("applications.interviews", "video", "İNTERVİEW",
                 ["applications.interviews", "video.room"]),
        item("messages.inbox", "message", "Mesajlar", badge=unread_messages),
        item("profile.edit", "user", "Şirket profili", short="Profil"),
        item("main.about", "spark", "Nasıl çalışır?", mobile=False),
    ]
