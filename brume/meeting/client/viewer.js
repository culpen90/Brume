"use strict";

const get = id => document.getElementById(id);
const frame = get("frame");
const footer = document.querySelector("footer");
let pairing = /^#brume1\.([A-Za-z0-9_-]{43})(?:\.([a-z]{3}-[a-z]{4}-[a-z]{3}))?$/.exec(location.hash);
history.replaceState(null, "", "/");

let connection;
let audio;
let playingUntil = 0;
let muted = false;
let ended = false;
let heartbeat;
let preview;
let received;

function notice(title, message) {
  get("intro").hidden = true;
  get("notice").hidden = false;
  get("heading").textContent = title;
  get("details").textContent = message;
}

function send(message) {
  if (connection?.readyState === WebSocket.OPEN) {
    connection.send(JSON.stringify(message));
  }
}

function end(reason = 0) {
  if (ended) {
    return;
  }
  ended = true;
  pairing = null;
  clearInterval(heartbeat);
  send(["end"]);
  connection?.close();
  audio?.close();
  if (preview) {
    URL.revokeObjectURL(preview);
  }
  frame.removeAttribute("src");
  get("display").hidden = true;
  footer.hidden = true;
  get("end").hidden = true;
  get("text").value = "";
  get("code").value = "";
  get("status").textContent = "Disconnected";
  if (!reason) {
    notice("Session ended", "Close this tab. To join again, start your helper and use a new pairing link.");
  } else if (reason === 1008) {
    notice("Pairing failed", "This link is invalid, expired or already used. Copy a fresh link from your own helper.");
  } else if (reason === 4408) {
    notice("Session timed out", "The connection stalled or the session reached its time limit. Start a new session on your computer.");
  } else if (reason === 1011) {
    notice("Guest window closed", "The helper could not keep the temporary browser running. Start a new session on your computer.");
  } else {
    notice("Connection closed", "Brume lost contact with the helper. Check Tor and start a new session on your computer.");
  }
}

function sound(buffer) {
  if (muted || !audio || buffer.byteLength !== 1281 || audio.state !== "running") {
    return;
  }
  const samples = new DataView(buffer, 1);
  const clip = audio.createBuffer(1, 640, 16000);
  const data = clip.getChannelData(0);
  for (let i = 0; i < data.length; i++) {
    data[i] = samples.getInt16(i * 2, true) / 32768;
  }
  const now = audio.currentTime;
  if (playingUntil > now + 0.35) {
    return;
  }
  const player = audio.createBufferSource();
  player.buffer = clip;
  player.connect(audio.destination);
  playingUntil = Math.max(now + 0.04, playingUntil);
  player.start(playingUntil);
  playingUntil += clip.duration;
}

function receive(event) {
  if (ended) {
    return;
  }
  received = Date.now();
  const data = event.data;
  if (typeof data === "string") {
    if (data === "ready") {
      get("status").textContent = "Guest window";
      notice("Loading Google Meet", "The helper is connected. Waiting for Google Meet to load over Tor.");
    }
    return;
  }
  const tag = new Uint8Array(data)[0];
  if (tag === 65) {
    sound(data);
  } else if (tag === 86 && data.byteLength <= 1024 * 1024) {
    if (preview) {
      URL.revokeObjectURL(preview);
    }
    preview = URL.createObjectURL(new Blob([data.slice(1)], { type: "image/webp" }));
    frame.src = preview;
    get("notice").hidden = true;
    get("display").hidden = false;
    footer.hidden = false;
    send(["ack"]);
  }
}

get("join").addEventListener("submit", event => {
  event.preventDefault();
  const field = get("code");
  const match = /^(?:(?:https:\/\/)?meet\.google\.com\/)?([a-z]{3}-[a-z]{4}-[a-z]{3})\/?(?:[?#]\S*)?$/i.exec(field.value.trim());
  if (!match || !pairing || ended || connection) {
    field.setCustomValidity("Enter a valid Meet link or code.");
    field.reportValidity();
    return;
  }
  field.value = "";
  get("status").textContent = "Connecting";
  get("end").hidden = false;
  notice("Opening guest window", "Connecting through Tor. Slower circuits may take a little longer.");
  try {
    audio = new AudioContext();
    audio.resume().catch(() => end(1011));
    connection = new WebSocket("ws://" + location.host + "/session");
    connection.binaryType = "arraybuffer";
    connection.onopen = () => {
      if (ended) {
        return;
      }
      send({ key: pairing[1], code: match[1].toLowerCase() });
      received = Date.now();
      pairing = null;
    };
    connection.onmessage = receive;
    connection.onclose = event => end(event.code);
    received = Date.now();
    heartbeat = setInterval(() => {
      const limit = connection.readyState === WebSocket.CONNECTING ? 90000 : 20000;
      if (Date.now() - received > limit) {
        end(4408);
      } else {
        send(["ping"]);
      }
    }, 2000);
  } catch {
    end(1006);
  }
});

get("code").addEventListener("input", event => event.target.setCustomValidity(""));
get("end").onclick = () => end();
window.addEventListener("pagehide", () => end());
get("sound").onclick = () => {
  muted = !muted;
  if (muted) {
    audio.suspend();
  } else {
    audio.resume();
  }
  get("sound").textContent = muted ? "Hear audio" : "Mute audio";
  get("sound").setAttribute("aria-pressed", String(muted));
};
get("zoom").onclick = () => {
  const zoomed = get("display").classList.toggle("zoomed");
  get("zoom").textContent = zoomed ? "Fit" : "Zoom";
  get("zoom").setAttribute("aria-pressed", String(zoomed));
};
function pointer(event, type) {
  const rect = frame.getBoundingClientRect();
  const x = Math.floor((event.clientX - rect.left) * 1024 / rect.width);
  const y = Math.floor((event.clientY - rect.top) * 640 / rect.height);
  if (x >= 0 && y >= 0 && x < 1024 && y < 640) {
    send([type, x, y]);
  }
}
frame.onclick = event => {
  frame.focus({ preventScroll: true });
  pointer(event, "click");
};
frame.addEventListener("wheel", event => {
  if (!get("display").classList.contains("zoomed")) {
    event.preventDefault();
    pointer(event, event.deltaY < 0 ? "up" : "down");
  }
}, { passive: false });
frame.onkeydown = event => {
  if (event.altKey || event.ctrlKey || event.metaKey || event.key === "Tab") {
    return;
  }
  if (/^[ -~]$/.test(event.key) || ["Enter", "Escape", "Backspace", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(event.key)) {
    event.preventDefault();
    send(["key", event.key]);
  }
};
get("enter").onclick = () => send(["key", "Enter"]);
get("erase").onclick = () => send(["key", "Backspace"]);
get("type").onsubmit = event => {
  event.preventDefault();
  const text = get("text");
  send(["text", text.value]);
  text.value = "";
};
if (!pairing || !/^[a-z2-7]{56}\.onion$/.test(location.hostname)) {
  end(1008);
} else {
  get("code").value = pairing[2] || "";
  get("intro").hidden = false;
}
