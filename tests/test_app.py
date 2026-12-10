"""Automated tests for the KİBU backend.

Run with:  python -m pytest -v
Each section matches one requirement from the project brief.
"""

from io import BytesIO

from kibu import create_app
from conftest import (PASSWORD, create_job, db_one, login, logout, post, register)


# ---------------------------------------------------------------- 1. Registration
def test_register_seeker_creates_user_and_profile(app, client):
    response = register(client, "seeker", "new@example.com", "Mehmet Demir")
    assert response.status_code == 302
    assert response.location.endswith("/seeker/dashboard")
    user = db_one(app, "SELECT * FROM users WHERE email = ?", ("new@example.com",))
    assert user["role"] == "seeker"
    assert user["password_hash"] != PASSWORD             # never stored in plain text
    assert user["password_hash"].startswith(("scrypt:", "pbkdf2:"))
    profile = db_one(app, "SELECT * FROM seeker_profiles WHERE user_id = ?", (user["id"],))
    assert profile["full_name"] == "Mehmet Demir"


def test_register_employer_creates_company_profile(app, client):
    response = register(client, "employer", "hr@example.com", "Ada Lojistik")
    assert response.location.endswith("/employer/dashboard")
    row = db_one(app, """SELECT ep.company_name FROM employer_profiles ep
                         JOIN users u ON u.id = ep.user_id WHERE u.email = ?""", ("hr@example.com",))
    assert row["company_name"] == "Ada Lojistik"


def test_register_rejects_duplicate_email_and_weak_password(app, client, make_client):
    register(client, "seeker", "dup@example.com")
    other = make_client()
    response = register(other, "seeker", "DUP@example.com")       # case-insensitive
    assert response.status_code == 400
    assert "zaten bir hesap var" in response.get_data(as_text=True)

    weak = register(make_client(), "seeker", "weak@example.com", password="short")
    assert weak.status_code == 400
    assert db_one(app, "SELECT COUNT(*) AS n FROM users WHERE email = 'weak@example.com'")["n"] == 0


# ---------------------------------------------------------------- 2. Login / logout
def test_login_and_logout(client):
    register(client, "seeker", "login@example.com")
    logout(client)
    assert client.get("/seeker/dashboard").status_code == 302      # logged out -> redirect to login

    bad = login(client, "login@example.com", "WrongPass999")
    assert bad.status_code == 401
    assert "E-posta veya şifre hatalı" in bad.get_data(as_text=True)

    good = login(client, "login@example.com")
    assert good.status_code == 302
    assert client.get("/seeker/dashboard").status_code == 200

    logout(client)
    assert client.get("/seeker/dashboard").status_code == 302


def test_logout_requires_post(client):
    register(client)
    assert client.get("/logout").status_code == 405


# ---------------------------------------------------------------- 3. Job creation
def test_employer_creates_job_and_it_is_listed(app, employer, client):
    response = create_job(employer, title="Resepsiyon Görevlisi")
    assert response.status_code == 302
    job = db_one(app, "SELECT * FROM jobs WHERE title = ?", ("Resepsiyon Görevlisi",))
    assert job is not None and job["is_active"] == 1
    # Visible to everyone (even anonymous visitors) on the job list.
    assert "Resepsiyon Görevlisi" in client.get("/jobs").get_data(as_text=True)


def test_job_creation_validates_input(app, employer):
    response = create_job(employer, title="", location="Paris", description="kısa")
    assert response.status_code == 400
    assert db_one(app, "SELECT COUNT(*) AS n FROM jobs")["n"] == 0


def test_seeker_cannot_create_job(app, seeker):
    assert create_job(seeker).status_code == 403
    assert db_one(app, "SELECT COUNT(*) AS n FROM jobs")["n"] == 0


def test_employer_cannot_edit_another_employers_job(app, job_id, make_client):
    rival = make_client()
    register(rival, "employer", "rival@example.com", "Rakip Ltd")
    assert rival.get(f"/employer/jobs/{job_id}/edit").status_code == 403
    assert post(rival, f"/employer/jobs/{job_id}/toggle").status_code == 403
    assert db_one(app, "SELECT is_active FROM jobs WHERE id = ?", (job_id,))["is_active"] == 1


# ---------------------------------------------------------------- 4. Search / retrieval
def test_job_search_and_filters(employer, client):
    create_job(employer, title="Barista", location="Gazimağusa", employment_type="part_time", tags="Kafe")
    create_job(employer, title="Muhasebe Uzmanı", location="Girne", employment_type="full_time", tags="Finans")

    text = client.get("/jobs?q=barista").get_data(as_text=True)
    assert "Barista" in text and "Muhasebe Uzmanı" not in text

    text = client.get("/jobs?location=Girne").get_data(as_text=True)
    assert "Muhasebe Uzmanı" in text and "Barista" not in text

    text = client.get("/jobs?type=part_time").get_data(as_text=True)
    assert "Barista" in text and "Muhasebe Uzmanı" not in text

    # Turkish-aware, case-insensitive search: "MUHASEBE" and "muhasebe" both match.
    assert "Muhasebe Uzmanı" in client.get("/jobs?q=MUHASEBE").get_data(as_text=True)


def test_job_detail_and_inactive_job_hidden(app, employer, client, job_id):
    assert client.get(f"/jobs/{job_id}").status_code == 200
    assert client.get("/jobs/99999").status_code == 404
    post(employer, f"/employer/jobs/{job_id}/toggle")            # unpublish
    assert client.get(f"/jobs/{job_id}").status_code == 404      # public cannot see it
    assert employer.get(f"/jobs/{job_id}").status_code == 200    # owner still can


def test_search_input_is_not_sql_injection(client, job_id):
    response = client.get("/jobs?q=' OR 1=1 --")
    assert response.status_code == 200
    assert "0 ilan bulundu" in response.get_data(as_text=True)


# ---------------------------------------------------------------- 5. Applications
def test_seeker_applies_to_job(app, seeker, job_id):
    response = post(seeker, f"/seeker/jobs/{job_id}/apply", {"note": "CV'm profilimde."})
    assert response.status_code == 302
    row = db_one(app, "SELECT * FROM applications WHERE job_id = ?", (job_id,))
    assert row["status"] == "pending"
    assert row["note"] == "CV'm profilimde."
    assert row["created_at"]
    assert "Junior Python Developer" in seeker.get("/applications").get_data(as_text=True)


def test_anonymous_and_employer_cannot_apply(app, client, employer, job_id):
    assert post(client, f"/seeker/jobs/{job_id}/apply").status_code == 302   # sent to login
    assert post(employer, f"/seeker/jobs/{job_id}/apply").status_code == 403
    assert db_one(app, "SELECT COUNT(*) AS n FROM applications")["n"] == 0


# ---------------------------------------------------------------- 6. Duplicate prevention
def test_duplicate_application_is_prevented(app, seeker, job_id):
    post(seeker, f"/seeker/jobs/{job_id}/apply")
    second = post(seeker, f"/seeker/jobs/{job_id}/apply", follow_redirects=True)
    assert "zaten başvurdunuz" in second.get_data(as_text=True)
    assert db_one(app, "SELECT COUNT(*) AS n FROM applications WHERE job_id = ?", (job_id,))["n"] == 1


# ---------------------------------------------------------------- 7. Employer reviews applicants
def test_employer_sees_and_updates_application(app, employer, seeker, application_id):
    listing = employer.get("/applications").get_data(as_text=True)
    assert "Ayşe Yılmaz" in listing
    assert employer.get(f"/applications/{application_id}").status_code == 200

    response = post(employer, f"/applications/{application_id}/status", {"status": "under_review"})
    assert response.status_code == 302
    assert db_one(app, "SELECT status FROM applications WHERE id = ?", (application_id,))["status"] == "under_review"
    # The applicant receives a notification and sees the new status.
    assert db_one(app, "SELECT COUNT(*) AS n FROM notifications WHERE message LIKE '%İnceleniyor%'")["n"] == 1
    assert "İnceleniyor" in seeker.get(f"/applications/{application_id}").get_data(as_text=True)


def test_invalid_status_is_rejected(app, employer, application_id):
    post(employer, f"/applications/{application_id}/status", {"status": "hired!!"})
    assert db_one(app, "SELECT status FROM applications WHERE id = ?", (application_id,))["status"] == "pending"


def test_other_employer_cannot_view_or_change_application(app, application_id, make_client):
    rival = make_client()
    register(rival, "employer", "rival@example.com", "Rakip Ltd")
    assert rival.get(f"/applications/{application_id}").status_code == 403
    assert post(rival, f"/applications/{application_id}/status", {"status": "rejected"}).status_code == 403
    assert "Ayşe Yılmaz" not in rival.get("/applications").get_data(as_text=True)
    assert db_one(app, "SELECT status FROM applications WHERE id = ?", (application_id,))["status"] == "pending"


def test_seeker_cannot_change_own_status(app, seeker, application_id):
    assert post(seeker, f"/applications/{application_id}/status", {"status": "accepted"}).status_code == 403


# ---------------------------------------------------------------- 8. Messaging
def test_messaging_between_seeker_and_employer(app, employer, seeker, application_id):
    post(seeker, f"/applications/{application_id}/messages", {"body": "Merhaba, mülakat ne zaman olur?"})
    msg = db_one(app, "SELECT * FROM messages WHERE application_id = ?", (application_id,))
    employer_id = db_one(app, "SELECT id FROM users WHERE email = 'employer@example.com'")["id"]
    assert msg["recipient_id"] == employer_id            # recipient computed by the server
    assert msg["is_read"] == 0

    page = employer.get(f"/messages?app={application_id}").get_data(as_text=True)
    assert "mülakat ne zaman olur?" in page
    assert db_one(app, "SELECT is_read FROM messages WHERE id = ?", (msg["id"],))["is_read"] == 1

    post(employer, f"/applications/{application_id}/messages", {"body": "Yarın 10:00 uygun mu?"})
    page = seeker.get(f"/messages?app={application_id}").get_data(as_text=True)
    chat = page[page.index('id="chat-body"'):]   # skip the conversation list preview
    # Chronological order: the first message appears before the reply.
    assert chat.index("mülakat ne zaman olur?") < chat.index("Yarın 10:00 uygun mu?")


def test_empty_message_is_rejected(app, seeker, application_id):
    post(seeker, f"/applications/{application_id}/messages", {"body": "   "})
    assert db_one(app, "SELECT COUNT(*) AS n FROM messages")["n"] == 0


def test_message_html_is_escaped(seeker, application_id):
    post(seeker, f"/applications/{application_id}/messages", {"body": "<script>alert(1)</script>"})
    page = seeker.get(f"/messages?app={application_id}").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page


def test_outsider_cannot_read_or_send_messages(app, seeker, application_id, make_client):
    post(seeker, f"/applications/{application_id}/messages", {"body": "Gizli mesaj"})
    outsider = make_client()
    register(outsider, "seeker", "outsider@example.com", "Başka Aday")
    assert outsider.get(f"/messages?app={application_id}").status_code == 403
    assert post(outsider, f"/applications/{application_id}/messages", {"body": "hack"}).status_code == 403
    assert "Gizli mesaj" not in outsider.get("/messages").get_data(as_text=True)
    assert db_one(app, "SELECT COUNT(*) AS n FROM messages")["n"] == 1


# ---------------------------------------------------------------- 9. Interview scheduling
def test_employer_schedules_interview_and_seeker_sees_it(app, employer, seeker, application_id):
    response = post(employer, f"/applications/{application_id}/interviews",
                    {"scheduled_at": "2030-03-15T14:30", "mode": "in_person",
                     "location": "Mavi Kıyı Otel, Girne", "notes": "Kimliğinizi getirin."})
    assert response.status_code == 302
    interview = db_one(app, "SELECT * FROM interviews WHERE application_id = ?", (application_id,))
    assert interview["scheduled_at"] == "2030-03-15 14:30"
    assert db_one(app, "SELECT status FROM applications WHERE id = ?", (application_id,))["status"] == "interview"

    page = seeker.get("/interviews").get_data(as_text=True)
    assert "Mavi Kıyı Otel, Girne" in page
    assert "Kimliğinizi getirin." in seeker.get(f"/applications/{application_id}").get_data(as_text=True)
    assert "mülakata davet" in seeker.get("/notifications").get_data(as_text=True)


def test_interview_validation(app, employer, application_id):
    past = post(employer, f"/applications/{application_id}/interviews",
                {"scheduled_at": "2001-01-01T10:00", "mode": "phone"})
    assert past.status_code == 400
    missing_place = post(employer, f"/applications/{application_id}/interviews",
                         {"scheduled_at": "2030-01-01T10:00", "mode": "in_person", "location": ""})
    assert missing_place.status_code == 400
    assert db_one(app, "SELECT COUNT(*) AS n FROM interviews")["n"] == 0


def test_only_job_owner_can_schedule_interview(app, seeker, application_id, make_client):
    data = {"scheduled_at": "2030-01-01T10:00", "mode": "phone"}
    assert post(seeker, f"/applications/{application_id}/interviews", data).status_code == 403
    rival = make_client()
    register(rival, "employer", "rival@example.com", "Rakip Ltd")
    assert post(rival, f"/applications/{application_id}/interviews", data).status_code == 403
    assert db_one(app, "SELECT COUNT(*) AS n FROM interviews")["n"] == 0


def test_cancel_interview(app, employer, application_id):
    post(employer, f"/applications/{application_id}/interviews",
         {"scheduled_at": "2030-01-01T10:00", "mode": "phone"})
    interview_id = db_one(app, "SELECT id FROM interviews")["id"]
    post(employer, f"/interviews/{interview_id}/cancel")
    assert db_one(app, "SELECT status FROM interviews WHERE id = ?", (interview_id,))["status"] == "cancelled"


# ---------------------------------------------------------------- 10. Unauthorized access
def test_private_pages_require_login(client):
    for url in ["/seeker/dashboard", "/employer/dashboard", "/applications", "/messages",
                "/interviews", "/profile", "/notifications", "/employer/jobs/new"]:
        response = client.get(url)
        assert response.status_code == 302, url
        assert "/login" in response.location


def test_role_pages_are_protected(seeker, employer):
    assert seeker.get("/employer/dashboard").status_code == 403
    assert seeker.get("/employer/jobs").status_code == 403
    assert employer.get("/seeker/dashboard").status_code == 403


def test_post_without_csrf_token_is_rejected(app, employer):
    response = employer.post("/employer/jobs/new", data={"title": "CSRF test"})
    assert response.status_code == 400
    assert db_one(app, "SELECT COUNT(*) AS n FROM jobs")["n"] == 0


def test_login_next_parameter_blocks_open_redirect(client):
    register(client, "seeker", "redir@example.com")
    logout(client)
    response = post(client, "/login", {"email": "redir@example.com", "password": PASSWORD,
                                       "next": "//evil.example.com"})
    assert response.location.endswith("/seeker/dashboard")


# ---------------------------------------------------------------- Profiles & CV upload
def test_profile_update(app, seeker):
    post(seeker, "/profile", {"full_name": "Ayşe Y.", "location": "Lefkoşa", "skills": "Python, SQL",
                              "bio": "Öğrenciyim.", "phone": "+90 548 123 45 67"})
    row = db_one(app, "SELECT * FROM seeker_profiles sp JOIN users u ON u.id = sp.user_id WHERE u.email = 'seeker@example.com'")
    assert row["skills"] == "Python, SQL" and row["location"] == "Lefkoşa"


def test_cv_upload_rules_and_download_permissions(app, seeker, employer, application_id, make_client):
    # Not a PDF -> rejected
    post(seeker, "/profile/cv", {"cv": (BytesIO(b"hello"), "cv.txt")}, content_type="multipart/form-data")
    assert db_one(app, "SELECT cv_stored_name FROM seeker_profiles")["cv_stored_name"] is None
    # Fake .pdf name but wrong content -> rejected
    post(seeker, "/profile/cv", {"cv": (BytesIO(b"MZ\x90\x00"), "cv.pdf")}, content_type="multipart/form-data")
    assert db_one(app, "SELECT cv_stored_name FROM seeker_profiles")["cv_stored_name"] is None
    # Real PDF header -> accepted, stored under a random name
    post(seeker, "/profile/cv", {"cv": (BytesIO(b"%PDF-1.4 demo"), "../../Ayşe CV.pdf")},
         content_type="multipart/form-data")
    row = db_one(app, "SELECT user_id, cv_stored_name, cv_original_name FROM seeker_profiles")
    assert row["cv_stored_name"].endswith(".pdf") and ".." not in row["cv_original_name"]

    assert seeker.get(f"/cv/{row['user_id']}").status_code == 200       # owner
    assert employer.get(f"/cv/{row['user_id']}").status_code == 200     # employer who received the application
    rival = make_client()
    register(rival, "employer", "rival@example.com", "Rakip Ltd")
    assert rival.get(f"/cv/{row['user_id']}").status_code == 403        # unrelated employer


def test_cv_too_large_is_rejected(app, seeker):
    big = BytesIO(b"%PDF-" + b"0" * (3 * 1024 * 1024))
    response = post(seeker, "/profile/cv", {"cv": (big, "big.pdf")}, content_type="multipart/form-data")
    assert response.status_code in (302, 413)
    assert db_one(app, "SELECT cv_stored_name FROM seeker_profiles")["cv_stored_name"] is None


# ---------------------------------------------------------------- Persistence
def test_data_survives_app_restart(tmp_path):
    config = {"TESTING": True, "SECRET_KEY": "k", "DATABASE": str(tmp_path / "persist.sqlite3"),
              "UPLOAD_FOLDER": str(tmp_path), "SEED_DEMO": False}
    first = create_app(config)
    c = first.test_client()
    register(c, "employer", "persist@example.com", "Kalıcı Ltd")
    create_job(c, title="Kalıcı İlan")

    second = create_app(config)          # simulates stopping and starting Flask
    text = second.test_client().get("/jobs").get_data(as_text=True)
    assert "Kalıcı İlan" in text
    assert login(second.test_client(), "persist@example.com").status_code == 302


def test_demo_seed_runs_on_empty_database(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "k", "DATABASE": str(tmp_path / "seed.sqlite3"),
                      "UPLOAD_FOLDER": str(tmp_path)})
    text = app.test_client().get("/jobs").get_data(as_text=True)
    assert "Misafir İlişkileri Görevlisi" in text


# ---------------------------------------------------------------- Withdrawing an application
def test_seeker_withdraws_application(app, seeker, employer, application_id):
    post(employer, f"/applications/{application_id}/interviews",
         {"scheduled_at": "2030-01-01T10:00", "mode": "phone"})
    response = post(seeker, f"/applications/{application_id}/withdraw")
    assert response.status_code == 302
    assert db_one(app, "SELECT status FROM applications WHERE id = ?", (application_id,))["status"] == "withdrawn"
    # Open interviews are cancelled together with the withdrawal.
    assert db_one(app, "SELECT status FROM interviews")["status"] == "cancelled"
    # The employer is notified and can no longer change the status.
    assert "geri çekti" in employer.get("/notifications").get_data(as_text=True)
    post(employer, f"/applications/{application_id}/status", {"status": "accepted"})
    assert db_one(app, "SELECT status FROM applications WHERE id = ?", (application_id,))["status"] == "withdrawn"


def test_withdraw_rules(app, seeker, employer, application_id, make_client):
    # Only the applicant can withdraw.
    assert post(employer, f"/applications/{application_id}/withdraw").status_code == 403
    outsider = make_client()
    register(outsider, "seeker", "outsider@example.com", "Başka Aday")
    assert post(outsider, f"/applications/{application_id}/withdraw").status_code == 403
    # A decided application cannot be withdrawn.
    post(employer, f"/applications/{application_id}/status", {"status": "accepted"})
    post(seeker, f"/applications/{application_id}/withdraw")
    assert db_one(app, "SELECT status FROM applications WHERE id = ?", (application_id,))["status"] == "accepted"


def test_employer_cannot_set_withdrawn_status(app, employer, application_id):
    post(employer, f"/applications/{application_id}/status", {"status": "withdrawn"})
    assert db_one(app, "SELECT status FROM applications WHERE id = ?", (application_id,))["status"] == "pending"


# ---------------------------------------------------------------- Interview response
def test_seeker_responds_to_interview(app, seeker, employer, application_id):
    post(employer, f"/applications/{application_id}/interviews",
         {"scheduled_at": "2030-01-01T10:00", "mode": "phone"})
    interview_id = db_one(app, "SELECT id FROM interviews")["id"]

    post(seeker, f"/interviews/{interview_id}/respond", {"response": "accepted"})
    assert db_one(app, "SELECT applicant_response FROM interviews")["applicant_response"] == "accepted"
    assert "onayladı" in employer.get("/notifications").get_data(as_text=True)
    assert "Aday onayladı" in employer.get(f"/applications/{application_id}").get_data(as_text=True)

    post(seeker, f"/interviews/{interview_id}/respond", {"response": "declined"})
    assert db_one(app, "SELECT applicant_response FROM interviews")["applicant_response"] == "declined"

    # Invalid answers and other users are rejected.
    post(seeker, f"/interviews/{interview_id}/respond", {"response": "maybe"})
    assert db_one(app, "SELECT applicant_response FROM interviews")["applicant_response"] == "declined"
    assert post(employer, f"/interviews/{interview_id}/respond", {"response": "accepted"}).status_code == 403


def test_cannot_respond_to_cancelled_interview(app, seeker, employer, application_id):
    post(employer, f"/applications/{application_id}/interviews",
         {"scheduled_at": "2030-01-01T10:00", "mode": "phone"})
    interview_id = db_one(app, "SELECT id FROM interviews")["id"]
    post(employer, f"/interviews/{interview_id}/cancel")
    post(seeker, f"/interviews/{interview_id}/respond", {"response": "accepted"})
    assert db_one(app, "SELECT applicant_response FROM interviews")["applicant_response"] == "pending"


# ---------------------------------------------------------------- Password change
def test_change_password(client):
    register(client, "seeker", "pw@example.com")
    # Wrong current password -> unchanged
    post(client, "/profile/password", {"current_password": "Wrong1234", "new_password": "NewPass456",
                                       "new_password_confirm": "NewPass456"})
    logout(client)
    assert login(client, "pw@example.com").status_code == 302
    # Correct current password -> changed
    post(client, "/profile/password", {"current_password": PASSWORD, "new_password": "NewPass456",
                                       "new_password_confirm": "NewPass456"})
    logout(client)
    assert login(client, "pw@example.com").status_code == 401
    assert login(client, "pw@example.com", "NewPass456").status_code == 302


def test_change_password_validation(app, client):
    register(client, "seeker", "pw2@example.com")
    before = db_one(app, "SELECT password_hash FROM users WHERE email = 'pw2@example.com'")["password_hash"]
    post(client, "/profile/password", {"current_password": PASSWORD, "new_password": "short",
                                       "new_password_confirm": "short"})
    post(client, "/profile/password", {"current_password": PASSWORD, "new_password": "NewPass456",
                                       "new_password_confirm": "Different789"})
    after = db_one(app, "SELECT password_hash FROM users WHERE email = 'pw2@example.com'")["password_hash"]
    assert before == after


# ---------------------------------------------------------------- Company page & pagination
def test_company_page(app, client, employer, job_id):
    employer_id = db_one(app, "SELECT employer_id FROM jobs WHERE id = ?", (job_id,))["employer_id"]
    page = client.get(f"/companies/{employer_id}").get_data(as_text=True)
    assert "Deniz Yazılım" in page and "Junior Python Developer" in page
    assert client.get("/companies/99999").status_code == 404


def test_job_list_pagination(employer, client):
    for n in range(12):
        create_job(employer, title=f"Pozisyon {n:02d}")
    first = client.get("/jobs").get_data(as_text=True)
    assert "12 ilan bulundu" in first and "Sayfa 1 / 2" in first
    assert "Pozisyon 11" in first and "Pozisyon 00" not in first     # newest first
    second = client.get("/jobs?page=2").get_data(as_text=True)
    assert "Pozisyon 00" in second and "Sayfa 2 / 2" in second
    assert client.get("/jobs?page=abc").status_code == 200           # bad input -> page 1


def test_friendly_error_pages(client):
    response = client.get("/logout")
    assert response.status_code == 405
    assert "Geçersiz işlem" in response.get_data(as_text=True)
