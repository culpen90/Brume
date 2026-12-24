// Copyright (c) 2021, The Tor Project, Inc.

import { RemotePageChild } from "resource://gre/actors/RemotePageChild.sys.mjs";

/**
 * Actor child class for the about:torconnect page.
 * Most of the communication happens through RPM* calls, which do not go through
 * this class.
 */
export class TorConnectChild extends RemotePageChild {
  /**
   * Whether we have redirected the page (after bootstrapping) or not.
   *
   * @type {boolean}
   */
  #redirected = false;

  /**
   * If bootstrapping is complete, or TorConnect is disabled, we redirect the
   * page.
   */
  async #maybeRedirect() {
    if (await this.sendQuery("torconnect:should-show")) {
      // Enabled and not yet bootstrapped.
      return;
    }
    if (this.#redirected) {
      return;
    }
    this.#redirected = true;

    // URLSearchParams already decodes the outer redirect parameter. Preserve
    // escapes inside the destination, including Bing's encoded query.
    const redirect = new URLSearchParams(
      URL.parse(this.contentWindow.document.location.href)?.search
    ).get("redirect");

    // Fallback in error cases:
    let replaceURI = "about:tor";
    const url = URL.parse(
      redirect
        ? redirect
        : // NOTE: We expect no redirect when address is entered manually, or
          // about:torconnect is opened from preferences or urlbar.
          // Go to the home page.
          await this.sendQuery("torconnect:home-page")
    );

    if (url) {
      // Do not allow javascript URI. See tor-browser#41766
      if (
        ["about:", "file:", "https:", "http:"].includes(url.protocol) ||
        // Allow blank page. See tor-browser#42184.
        // Blank page's are given as a chrome URL rather than "about:blank".
        url.href === "chrome://browser/content/blanktab.html"
      ) {
        replaceURI = url.href;
      } else {
        console.error(`Scheme is not allowed "${redirect}"`);
      }
    } else {
      console.error(`Invalid redirect URL "${redirect}"`);
    }

    this.sendQuery("torconnect:redirect", replaceURI);
  }

  actorCreated() {
    super.actorCreated();
    // about:torconnect could need to be immediately redirected. E.g. if it is
    // reached after bootstrapping.
    this.#maybeRedirect();
  }

  receiveMessage(message) {
    super.receiveMessage(message);

    if (message.name === "torconnect:stage-change") {
      this.#maybeRedirect();
    }
  }
}
