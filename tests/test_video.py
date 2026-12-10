"""Regression coverage for access and partner-bound video signaling."""

from datetime import datetime, timedelta
from uuid import uuid4

from conftest import csrf_token, db_one, post, register


def test_private_video_room(app, employer, seeker, application_id, make_client):
    scheduled = (datetime.now() + timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M")
    result = post(employer, f"/applications/{application_id}/interviews",
                  {"mode": "kibu_video", "scheduled_at": scheduled})
    assert result.status_code == 302
    interview = db_one(app, "SELECT * FROM interviews WHERE application_id = ?", (application_id,))
    assert (interview["mode"], interview["location"]) == ("online", "")
    room = f"/interviews/{interview['id']}/room"
    signal_url = f"{room}/signal"
    host_token, guest_token, new_guest_token = (str(uuid4()) for _ in range(3))

    def signal(client, action, token, **fields):
        return client.post(signal_url, json={"action": action, "token": token, **fields},
                           headers={"X-CSRF-Token": csrf_token(client)})

    assert signal(employer, "join", host_token).status_code == 409
    post(seeker, f"/interviews/{interview['id']}/respond", {"response": "accepted"})

    outsider = make_client()
    register(outsider, email="outsider@example.com")
    assert outsider.get(room).status_code == 403
    assert signal(outsider, "join", str(uuid4())).status_code == 403
    assert seeker.post(signal_url, json={"action": "join", "token": guest_token}).status_code == 400

    for client in (employer, seeker):
        page = client.get("/interviews").get_data(as_text=True)
        assert "İNTERVİEW" in page and room in page and "/messages" in page
        assert "Görüşmeye katıl" in client.get(room).get_data(as_text=True)

    assert signal(employer, "join", host_token).json["peer"] is None
    assert signal(seeker, "join", guest_token).json["peer"] == host_token
    offer = "v=0\r\ns=test\r\n"
    assert signal(employer, "publish", host_token, peer=guest_token, sdp=offer).status_code == 200
    assert signal(seeker, "poll", guest_token).json["sdp"] == offer
    assert signal(seeker, "join", new_guest_token).json["sdp"] is None
    assert signal(seeker, "poll", guest_token).status_code == 409
    assert signal(seeker, "leave", new_guest_token).status_code == 204
    assert signal(employer, "poll", host_token).json["peer"] is None

    post(employer, f"/interviews/{interview['id']}/cancel")
    assert signal(employer, "poll", host_token).status_code == 409
    assert "Bu görüşme odası kapalı." in seeker.get(room).get_data(as_text=True)
