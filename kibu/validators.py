"""Server-side form validation.

Each validate_* function receives the submitted form (request.form) and
returns two things:
    data   -> cleaned values (stripped strings) ready to be saved
    errors -> {"field_name": "Turkish error message"}; empty dict = valid
The browser also validates (HTML attributes + main.js), but that is only for
user comfort. Anyone can bypass the browser, so THIS file is the real check.
"""

from datetime import datetime
import re

from .constants import EMPLOYER_STATUS_CHOICES, EMPLOYMENT_TYPES, INTERVIEW_MODES, LOCATIONS, ROLES

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^[0-9+() \-]{7,20}$")


def _clean(form, name):
    return (form.get(name) or "").strip()


def _length(errors, field, value, label, min_len=0, max_len=None):
    if min_len and len(value) < min_len:
        errors[field] = f"{label} en az {min_len} karakter olmalı."
    elif max_len and len(value) > max_len:
        errors[field] = f"{label} en fazla {max_len} karakter olabilir."


def validate_registration(form):
    data = {k: _clean(form, k) for k in ("role", "email", "full_name", "company_name", "location")}
    data["email"] = data["email"].lower()
    password = form.get("password") or ""
    confirm = form.get("password_confirm") or ""
    errors = {}

    if data["role"] not in ROLES:
        errors["role"] = "Lütfen hesap türünü seçin."
    if not EMAIL_RE.match(data["email"]) or len(data["email"]) > 120:
        errors["email"] = "Geçerli bir e-posta adresi girin."
    if _password_problem(password):
        errors["password"] = _password_problem(password)
    elif password != confirm:
        errors["password_confirm"] = "Şifreler eşleşmiyor."
    if data["location"] and data["location"] not in LOCATIONS:
        errors["location"] = "Listeden bir şehir seçin."

    if data["role"] == "employer":
        _length(errors, "company_name", data["company_name"], "Şirket adı", 2, 100)
    elif data["role"] == "seeker":
        _length(errors, "full_name", data["full_name"], "Ad soyad", 2, 80)

    data["password"] = password
    return data, errors


def validate_job(form):
    data = {k: _clean(form, k) for k in
            ("title", "company_name", "location", "employment_type", "salary", "description", "tags")}
    errors = {}
    _length(errors, "title", data["title"], "Pozisyon adı", 3, 100)
    _length(errors, "company_name", data["company_name"], "Şirket adı", 2, 100)
    if data["location"] not in LOCATIONS:
        errors["location"] = "Listeden bir şehir seçin."
    if data["employment_type"] not in EMPLOYMENT_TYPES:
        errors["employment_type"] = "Çalışma şeklini seçin."
    _length(errors, "salary", data["salary"], "Ücret bilgisi", 0, 60)
    _length(errors, "description", data["description"], "İş açıklaması", 20, 3000)
    _length(errors, "tags", data["tags"], "Etiketler", 0, 120)
    # Normalise tags: "a,  b ,,c" -> "a, b, c"
    data["tags"] = ", ".join(t.strip() for t in data["tags"].split(",") if t.strip())
    return data, errors


def validate_application(form):
    data = {"note": _clean(form, "note")}
    errors = {}
    _length(errors, "note", data["note"], "Not", 0, 1000)
    return data, errors


def validate_status(form):
    """Employers may only choose from EMPLOYER_STATUS_CHOICES ('withdrawn' is the applicant's)."""
    status = _clean(form, "status")
    errors = {} if status in EMPLOYER_STATUS_CHOICES else {"status": "Geçersiz başvuru durumu."}
    return {"status": status}, errors


def _password_problem(password):
    if len(password) < 8 or not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "Şifre en az 8 karakter olmalı, harf ve rakam içermeli."
    return None


def validate_password_change(form):
    """Checks only the shape of the new password; the route verifies the current one."""
    current = form.get("current_password") or ""
    new = form.get("new_password") or ""
    confirm = form.get("new_password_confirm") or ""
    errors = {}
    if not current:
        errors["current_password"] = "Mevcut şifrenizi girin."
    problem = _password_problem(new)
    if problem:
        errors["new_password"] = problem
    elif new != confirm:
        errors["new_password_confirm"] = "Şifreler eşleşmiyor."
    elif new == current:
        errors["new_password"] = "Yeni şifre eskisiyle aynı olamaz."
    return {"current_password": current, "new_password": new}, errors


def validate_interview_response(form):
    response = _clean(form, "response")
    errors = {} if response in ("accepted", "declined") else {"response": "Geçersiz yanıt."}
    return {"response": response}, errors


def validate_message(form):
    body = _clean(form, "body")
    errors = {}
    if not body:
        errors["body"] = "Boş mesaj gönderilemez."
    elif len(body) > 2000:
        errors["body"] = "Mesaj en fazla 2000 karakter olabilir."
    return {"body": body}, errors


def validate_interview(form, now=None):
    data = {k: _clean(form, k) for k in ("scheduled_at", "mode", "location", "notes")}
    errors = {}
    now = now or datetime.now()
    try:
        # <input type="datetime-local"> sends "2026-12-05T14:30"
        when = datetime.strptime(data["scheduled_at"], "%Y-%m-%dT%H:%M")
        if when <= now:
            errors["scheduled_at"] = "Mülakat tarihi gelecekte bir zaman olmalı."
        data["scheduled_at"] = when.strftime("%Y-%m-%d %H:%M")
    except ValueError:
        errors["scheduled_at"] = "Geçerli bir tarih ve saat seçin."
    if data["mode"] == "kibu_video":
        # Existing online interviews carry a meeting location; built-in rooms do not.
        data["mode"], data["location"] = "online", ""
    elif data["mode"] not in INTERVIEW_MODES:
        errors["mode"] = "Mülakat türünü seçin."
    elif data["mode"] in ("in_person", "online") and not data["location"]:
        errors["location"] = "Yüz yüze için adres, online için bağlantı girin."
    _length(errors, "location", data["location"], "Adres / bağlantı", 0, 200)
    _length(errors, "notes", data["notes"], "Not", 0, 500)
    return data, errors


def validate_seeker_profile(form):
    data = {k: _clean(form, k) for k in ("full_name", "location", "skills", "bio", "phone")}
    errors = {}
    _length(errors, "full_name", data["full_name"], "Ad soyad", 2, 80)
    if data["location"] and data["location"] not in LOCATIONS:
        errors["location"] = "Listeden bir şehir seçin."
    _length(errors, "skills", data["skills"], "Yetenekler", 0, 300)
    _length(errors, "bio", data["bio"], "Hakkımda", 0, 1000)
    if data["phone"] and not PHONE_RE.match(data["phone"]):
        errors["phone"] = "Telefon yalnızca rakam, boşluk, +, - ve parantez içerebilir."
    return data, errors


def validate_employer_profile(form):
    data = {k: _clean(form, k) for k in ("company_name", "location", "description", "phone", "website")}
    errors = {}
    _length(errors, "company_name", data["company_name"], "Şirket adı", 2, 100)
    if data["location"] and data["location"] not in LOCATIONS:
        errors["location"] = "Listeden bir şehir seçin."
    _length(errors, "description", data["description"], "Şirket açıklaması", 0, 1500)
    if data["phone"] and not PHONE_RE.match(data["phone"]):
        errors["phone"] = "Telefon yalnızca rakam, boşluk, +, - ve parantez içerebilir."
    if data["website"] and not re.match(r"^https?://[^\s<>\"']+$", data["website"]):
        errors["website"] = "Web sitesi http:// veya https:// ile başlamalı."
    _length(errors, "website", data["website"], "Web sitesi", 0, 150)
    return data, errors
