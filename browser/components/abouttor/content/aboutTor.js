"use strict";

const input = document.getElementById("search-input");
document.getElementById("search-form").addEventListener("submit", event => {
  input.value = input.value.trim();
  if (
    meetLink.test(input.value) ||
    /^(?:https?:\/\/)?meet\.google\.com(?:[/:?#]|$)|\bbrume1\./i.test(input.value)
  ) {
    event.preventDefault();
    openMeeting(input.value);
    input.value = "";
  } else if (!input.value) {
    event.preventDefault();
    input.focus();
  }
});

const dialog = document.querySelector("dialog");
document.getElementById("about").addEventListener("click", () => {
  dialog.showModal();
});

window.addEventListener("InitialData", event => {
  managed = event.detail.torConnectEnabled;
  document.getElementById("meeting").disabled = !managed;
  if (!managed) {
    document.getElementById("note").hidden = true;
    document.getElementById("warning").hidden = false;
  } else {
    readMeetingCode();
  }
});

const meetLink =
  /^(?:(?:https:\/\/)?meet\.google\.com\/)?([a-z]{3}-[a-z]{4}-[a-z]{3})\/?(?:[?#]\S*)?$/i;
const pairingLink =
  /^http:\/\/[a-z2-7]{56}\.onion\/#brume1\.[A-Za-z0-9_-]{43}$/;
const meeting = document.getElementById("meeting-dialog");
const form = document.getElementById("meeting-form");
const code = document.getElementById("meeting-code");
const pair = document.getElementById("meeting-pair");
const error = document.getElementById("meeting-error");
let managed = false;

function readMeetingCode() {
  const match = /^#meeting=([a-z]{3}-[a-z]{4}-[a-z]{3})$/.exec(location.hash);
  if (managed && match) {
    history.replaceState(null, "", "about:tor");
    openMeeting(match[1]);
  }
}
window.addEventListener("hashchange", readMeetingCode);

function openMeeting(value = "") {
  if (/\bbrume1\./i.test(value)) {
    pair.value = value;
  } else {
    code.value = meetLink.exec(value)?.[1].toLowerCase() ?? value;
  }
  meeting.showModal();
  (code.value ? pair : code).focus();
}

function invalid(message, field) {
  error.textContent = message;
  error.hidden = false;
  field.focus();
}

document.getElementById("meeting").addEventListener("click", () => {
  openMeeting();
});
document.getElementById("meeting-cancel").addEventListener("click", () => {
  meeting.close();
});
function resetMeeting() {
  form.reset();
  error.hidden = true;
}
meeting.addEventListener("close", resetMeeting);
window.addEventListener("pagehide", resetMeeting);
form.addEventListener("submit", event => {
  event.preventDefault();
  const match = meetLink.exec(code.value.trim());
  const link = pair.value.trim();
  if (!managed) {
    invalid("Connect with Brume’s built-in Tor client first.", code);
  } else if (!match) {
    invalid("Enter a Meet code or an https://meet.google.com/ link.", code);
  } else if (!pairingLink.test(link)) {
    invalid("Paste the complete one-time link from your Brume helper.", pair);
  } else {
    resetMeeting();
    meeting.close();
    location.replace(link + "." + match[1].toLowerCase());
  }
});
