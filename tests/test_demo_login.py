"""The local demo opens the same ready-made application for both roles."""

from conftest import db_one, post
from kibu.seed import seed_demo_data


def test_demo_login_is_local_and_reuses_application(app, client, make_client):
    with app.app_context():
        seed_demo_data()
    app.config["SEED_DEMO"] = True

    assert "Demo aday olarak gir" not in client.get("/login").get_data(as_text=True)
    assert post(client, "/login/demo", {"role": "seeker"}).status_code == 404

    app.debug = True
    assert post(client, "/login/demo", {"role": "seeker"},
                environ_overrides={"REMOTE_ADDR": "192.0.2.10"}).status_code == 404
    assert client.post("/login/demo", data={"role": "seeker"}).status_code == 400

    locations = []
    for role in ("seeker", "employer", "seeker"):
        browser = make_client()
        assert "Demo aday olarak gir" in browser.get("/login").get_data(as_text=True)
        result = post(browser, "/login/demo", {"role": role})
        assert result.status_code == 302
        assert result.location.startswith("/applications/")
        assert browser.get(result.location).status_code == 200
        locations.append(result.location)

    assert len(set(locations)) == 1
    assert db_one(app, "SELECT COUNT(*) AS n FROM applications")["n"] == 1
