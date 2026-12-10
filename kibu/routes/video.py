"""Private, two-participant WebRTC rooms for scheduled KİBU interviews."""

from datetime import datetime, timedelta
import os
import re
from time import time

from flask import Blueprint, abort, g, jsonify, make_response, render_template, request

from ..db import get_db, query_one
from ..security import login_required
from ..services import get_application_for_user, other_participant_id

bp = Blueprint("video", __name__)
PRESENCE_SECONDS = 20


def video_window(interview, application_status=None):
    if application_status is None:
        application_status = interview["application_status"]
    if (interview["mode"] != "online" or interview["location"]
            or interview["status"] != "scheduled"
            or application_status in ("withdrawn", "rejected")):
        return "closed"
    if interview["applicant_response"] != "accepted":
        return "unconfirmed"
    scheduled = datetime.strptime(interview["scheduled_at"][:16], "%Y-%m-%d %H:%M")
    now = datetime.now()
    if now < scheduled - timedelta(minutes=15):
        return "early"
    return "open" if now <= scheduled + timedelta(hours=2) else "closed"


def room_participants(interview_id):
    interview = query_one("SELECT * FROM interviews WHERE id = ?", (interview_id,))
    if interview is None:
        abort(404)
    application = get_application_for_user(interview["application_id"], g.user)
    if interview["mode"] != "online" or interview["location"]:
        abort(404)
    return interview, application


@bp.get("/interviews/<int:interview_id>/room")
@login_required
def room(interview_id):
    interview, application = room_participants(interview_id)
    stun_url = os.environ.get("KIBU_STUN_URL", "stun:stun.l.google.com:19302")
    ice_servers = [{"urls": stun_url}] if stun_url else []
    if os.environ.get("KIBU_TURN_URL"):
        ice_servers.append({
            "urls": os.environ["KIBU_TURN_URL"],
            "username": os.environ.get("KIBU_TURN_USERNAME", ""),
            "credential": os.environ.get("KIBU_TURN_CREDENTIAL", ""),
        })
    window = video_window(interview, application["status"])
    response = make_response(render_template("interview_room.html", interview=interview,
                                             application=application, window=window, ice_servers=ice_servers))
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.post("/interviews/<int:interview_id>/room/signal")
@login_required
def signal(interview_id):
    interview, application = room_participants(interview_id)
    if video_window(interview, application["status"]) != "open":
        abort(409)

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        abort(400)
    action, token = data.get("action"), data.get("token")
    if action not in ("join", "poll", "publish", "leave") or not valid_token(token):
        abort(400)
    peer_token, sdp = data.get("peer"), data.get("sdp")
    if action == "publish" and (
        not valid_token(peer_token) or not isinstance(sdp, str)
        or not sdp.startswith("v=0") or len(sdp) > 64_000
    ):
        abort(400)

    now = int(time())
    user = (interview_id, g.user["id"])
    other = (interview_id, other_participant_id(application, g.user))
    db = get_db()
    with db:
        db.execute("DELETE FROM interview_video_peers WHERE seen_at < ?", (now - PRESENCE_SECONDS,))
        if action == "join":
            db.execute(
                """INSERT INTO interview_video_peers (interview_id, user_id, token, seen_at)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT (interview_id, user_id) DO UPDATE
                   SET token = excluded.token, seen_at = excluded.seen_at, peer_token = NULL, sdp = NULL""",
                (*user, token, now),
            )
        elif action == "leave":
            db.execute("DELETE FROM interview_video_peers WHERE interview_id = ? AND user_id = ? AND token = ?",
                       (*user, token))
            return "", 204
        else:
            updated = db.execute(
                "UPDATE interview_video_peers SET seen_at = ? WHERE interview_id = ? AND user_id = ? AND token = ?",
                (now, *user, token),
            )
            if not updated.rowcount:
                abort(409)
        peer = db.execute(
            "SELECT token, peer_token, sdp FROM interview_video_peers WHERE interview_id = ? AND user_id = ?",
            other,
        ).fetchone()
        if action == "publish" and peer and peer["token"] == peer_token:
            db.execute(
                "UPDATE interview_video_peers SET peer_token = ?, sdp = ? WHERE interview_id = ? AND user_id = ?",
                (peer_token, sdp, *user),
            )

    result = jsonify(
        peer=peer["token"] if peer else None,
        sdp=peer["sdp"] if peer and peer["peer_token"] == token else None,
    )
    result.headers["Cache-Control"] = "no-store"
    return result


def valid_token(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f-]{36}", value)
