# Brume on Linux

Extract the archive into a new writable directory in your home folder.
Use the x86_64 build for 64-bit Intel or AMD and aarch64 for ARM64.
Check your machine with `uname -m`. Brume needs a graphical Linux session,
GTK 3, Bash and GNU coreutils. Run it as a regular user, without sudo.

From the extracted `brume` directory, run `./start-brume`. Allow a few minutes
for the first Tor connection. Choose **Check Tor** on the start page to check
the route for that request. Use **Ctrl+L** to enter a search or address.

For the Meeting Mode preview, extract `Browser/Brume-Meeting-Helper.zip` on a
computer you control with Docker Compose and Python 3. Read the instructions
in the extracted folder, then run `python3 start.py` there. In Brume, select
**Meeting Mode** and use your private pairing link. The helper starts its own
Tor connection without bridges and supports listening and typing only.

Run `./start-brume --register-app` to add Brume to your applications menu.
If you move the folder, run that command again. To remove the shortcut,
run `./start-brume --unregister-app`. Registration is optional and applies
only to the current user. For startup diagnostics use `./start-brume --verbose`.
Keep its output private.

## Data and updates

The entire folder is portable. The profile and Tor state live under
`Browser/TorBrowser/Data/`. Keep this folder private. Always launch with
`start-brume` so the browser uses the portable environment. To uninstall,
remove the menu shortcut, quit Brume and delete the extracted directory.
Deleting it also deletes its profile.

**Updates are manual.** Check [Brume releases](https://github.com/culpen90/Brume/releases)
regularly. For an update, quit Brume and extract the verified new package into
a fresh folder. Register the new copy if you use the menu shortcut. The new
copy starts with a new profile. Keep the previous folder until you have
exported any bookmarks you need.

Bing sees search terms and the Tor exit address. Signing in or submitting
identifying information can reveal who you are. An exit may encounter a
verification page. Brume is an independent fork. For sensitive browsing,
use the [official Tor Browser](https://www.torproject.org/download/).

See [sources and notices](Browser/Brume-Sources.md) and
[component licenses](Browser/TorBrowser/Docs/Licenses/).
