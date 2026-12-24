# Brume on Windows

Brume runs on Windows 10 or later. Choose x86_64 for a 64-bit Intel or AMD
PC. Use i686 for a 32-bit PC. Check **Settings → System → About → System
type** if you are unsure.

## First launch

1. Check the SHA-256 of your download before opening it. In PowerShell, run
   `Get-FileHash .\Brume-1.0.0-windows-x86_64-portable.exe` with the name
   of your file. Compare the full hash with the matching `.sha256` file
   from a trusted source. Brume is unsigned. Windows may show an unknown
   publisher warning. Stop if Windows reports a threat or the hash differs.
2. Run the portable installer and choose a new, empty folder. It offers a
   Start menu shortcut for your account. If you have the ZIP, use **Extract
   All** and open the extracted `Brume` folder. Both packages contain the
   same app. Neither needs administrator rights.
3. Open **Brume.exe**. Allow time for Tor to connect. Choose **Check Tor**
   to verify the route for that request. Use **Ctrl+L** to search or enter
   an address. You can configure bridges from the connection screen.

## Your data

Keep `Brume.exe` together with the `Browser` folder. The profile and Tor
state live in `Browser\TorBrowser\Data`. Store the whole folder in a private,
writable location outside OneDrive and other synced folders. Close Brume
before moving the folder. Recreate any shortcuts after moving it.

Brume starts its own Tor client on the local computer using ports 9250
and 9251. It leaves Windows proxy settings alone. Run one copy at a time.
If a connection fails, check for another running copy before retrying.

Bing sees the search terms you submit and the Tor exit address. Signing in
or entering personal details may identify you. For sensitive browsing use
the [official Tor Browser](https://www.torproject.org/download/).

## Updating and removing Brume

**Updates are manual.** Check [Brume releases](https://github.com/culpen90/Brume/releases).
Quit Brume and unpack a verified new version into a fresh folder. Each copy
starts with a new profile. Export any bookmarks you need before removing
the old version. To uninstall, close Brume, remove any shortcuts and delete
the folder. This also deletes the profile inside it.

See [the build guide](Source/brume/README.md), [source notices](Browser/Brume-Sources.md)
and [component licenses](Browser/TorBrowser/Docs/Licenses/).
