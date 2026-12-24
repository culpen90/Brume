"use strict";

const input = document.getElementById("search-input");
document.getElementById("search-form").addEventListener("submit", event => {
  input.value = input.value.trim();
  if (!input.value) {
    event.preventDefault();
    input.focus();
  }
});

const dialog = document.querySelector("dialog");
document.getElementById("about").addEventListener("click", () => {
  dialog.showModal();
});

window.addEventListener("InitialData", event => {
  if (!event.detail.torConnectEnabled) {
    document.getElementById("note").hidden = true;
    document.getElementById("warning").hidden = false;
  }
});
