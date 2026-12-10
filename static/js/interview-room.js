"use strict";

const room = document.querySelector("#interview-room");
const localVideo = document.querySelector("#local-video");
const remoteVideo = document.querySelector("#remote-video");
const statusText = document.querySelector("#video-status");
const joinButton = document.querySelector("#join-video");
const leaveButton = document.querySelector("#leave-video");
const microphoneButton = document.querySelector("#toggle-microphone");
const cameraButton = document.querySelector("#toggle-camera");
const isHost = room.dataset.role === "employer";
const iceServers = JSON.parse(room.dataset.iceServers);
const usesRelay = iceServers.some(server => server.urls.startsWith("turn"));
let session;

async function signal(action, call, fields = {}, keepalive = false) {
  const response = await fetch(room.dataset.endpoint, {
    method: "POST",
    headers: {"Content-Type": "application/json", "X-CSRF-Token": room.dataset.csrf},
    body: JSON.stringify({action, token: call.token, ...fields}),
    cache: "no-store",
    keepalive,
  });
  if (response.status === 409 || response.redirected) {
    throw new Error("Oturum kapandı. Mülakat durumunu kontrol edip sayfayı yenileyin.");
  }
  if (!response.ok) throw new Error("Görüşme sunucusuna bağlanılamadı. Tekrar katılmayı deneyin.");
  if (response.status !== 204) return response.json();
}

function leave(message = "Görüşmeden ayrıldınız.") {
  const call = session;
  if (!call) return;
  session = null;
  clearTimeout(call.timer);
  call.connection?.close();
  call.stream?.getTracks().forEach(track => track.stop());
  localVideo.srcObject = remoteVideo.srcObject = null;
  joinButton.disabled = false;
  joinButton.hidden = false;
  leaveButton.hidden = microphoneButton.hidden = cameraButton.hidden = true;
  statusText.textContent = message;
  if (call.joined) signal("leave", call, {}, true).catch(() => {});
}

function connectToPeer(call, peer) {
  call.connection?.close();
  remoteVideo.srcObject = null;
  call.connection = null;
  call.peer = peer;
  call.published = false;
  call.gatherStarted = null;
  if (!peer) {
    statusText.textContent = "Karşı tarafın katılması bekleniyor.";
    return;
  }

  const connection = new RTCPeerConnection({iceServers});
  call.connection = connection;
  call.stream.getTracks().forEach(track => connection.addTrack(track, call.stream));
  connection.ontrack = event => {
    if (call.connection === connection && session === call) remoteVideo.srcObject = event.streams[0];
  };
  connection.onconnectionstatechange = () => {
    if (call.connection !== connection || session !== call) return;
    if (connection.connectionState === "connected") statusText.textContent = "Görüşme bağlandı.";
    if (connection.connectionState === "disconnected") statusText.textContent = "Bağlantı kesildi. Yeniden bağlanılıyor…";
    if (connection.connectionState === "failed") leave("Görüntülü bağlantı kurulamadı. Tekrar katılmayı deneyin.");
  };
  statusText.textContent = "Görüntülü bağlantı kuruluyor…";
}

async function poll(call) {
  try {
    const state = await signal("poll", call);
    if (session !== call) return;
    if (state.peer !== call.peer) connectToPeer(call, state.peer);

    const connection = call.connection;
    if (connection) {
      if (state.sdp && !connection.remoteDescription) {
        await connection.setRemoteDescription({type: isHost ? "answer" : "offer", sdp: state.sdp});
      }
      if (!connection.localDescription && (isHost || connection.remoteDescription)) {
        const description = await (isHost ? connection.createOffer() : connection.createAnswer());
        await connection.setLocalDescription(description);
        call.gatherStarted = Date.now();
      }
      const localSdp = connection.localDescription?.sdp;
      // An unreachable ICE server can delay completion even with usable candidates.
      const gatherTimedOut = !usesRelay && call.gatherStarted !== null && Date.now() - call.gatherStarted >= 10000;
      const hasCandidate = localSdp?.includes("\na=candidate:");
      const readyToPublish = connection.iceGatheringState === "complete" || (gatherTimedOut && hasCandidate);
      if (!call.published && localSdp && readyToPublish) {
        if (session !== call) return;
        await signal("publish", call, {peer: call.peer, sdp: localSdp});
        call.published = true;
      }
    }
    if (session === call) call.timer = setTimeout(() => poll(call), 1000);
  } catch (error) {
    if (session === call) leave(error.message);
  }
}

joinButton.addEventListener("click", async () => {
  if (!navigator.mediaDevices?.getUserMedia || !window.RTCPeerConnection) {
    statusText.textContent = "Görüntülü görüşme için HTTPS üzerinden desteklenen bir tarayıcı kullanın.";
    return;
  }

  const call = {token: crypto.randomUUID(), peer: null};
  session = call;
  joinButton.disabled = true;
  statusText.textContent = "Kamera ve mikrofon izni bekleniyor…";
  try {
    call.stream = await navigator.mediaDevices.getUserMedia({video: true, audio: true});
  } catch {
    if (session === call) leave("Kamera ve mikrofona erişilemedi. Cihazları ve tarayıcı izinlerini kontrol edin.");
    return;
  }
  if (session !== call) {
    call.stream.getTracks().forEach(track => track.stop());
    return;
  }
  try {
    await signal("join", call);
    call.joined = true;
    if (session !== call) {
      signal("leave", call, {}, true).catch(() => {});
      return;
    }
    localVideo.srcObject = call.stream;
    microphoneButton.textContent = "Mikrofonu kapat";
    cameraButton.textContent = "Kamerayı kapat";
    leaveButton.hidden = microphoneButton.hidden = cameraButton.hidden = false;
    joinButton.hidden = true;
    statusText.textContent = "Karşı tarafın katılması bekleniyor.";
    poll(call);
  } catch (error) {
    if (session === call) leave(error.message);
  }
});

function toggleTrack(track, button, enableLabel, disableLabel) {
  if (!track) return;
  track.enabled = !track.enabled;
  button.textContent = track.enabled ? disableLabel : enableLabel;
}

microphoneButton.addEventListener("click", () => {
  toggleTrack(session?.stream.getAudioTracks()[0], microphoneButton, "Mikrofonu aç", "Mikrofonu kapat");
});
cameraButton.addEventListener("click", () => {
  toggleTrack(session?.stream.getVideoTracks()[0], cameraButton, "Kamerayı aç", "Kamerayı kapat");
});
leaveButton.addEventListener("click", () => leave());
window.addEventListener("pagehide", () => leave());
