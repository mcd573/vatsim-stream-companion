# vatsim-stream-companion
A customizable VATSIM streaming companion for OBS Studio.

## Windows desktop edition
Extract the release ZIP and launch the executable. Keep the web folder beside it. Microsoft Edge WebView2 Runtime is required. Close the dashboard to hide it; reopen it from the tray. Use Exit companion to stop the server. OBS browser-source URLs remain unchanged. To run from source, install dependencies with `python -m pip install -r requirements.txt`.

## Updates
The Windows packaged app checks public GitHub releases at startup and every six hours. Use Check for updates in the tray to check manually. Installation requires confirmation, briefly disconnects OBS, and preserves LocalAppData. Install into a writable folder. The update helper retains a backup in its temporary staging directory. SHA-256 checks detect corruption but are not independent code signing.

### Mobile control (5.0)
Enable Mobile control in the desktop dashboard, select your private LAN IPv4 address, and open the displayed URL on a phone on the same trusted network. Enter the pairing code. Allow Windows Firewall access on private networks only if prompted. HTTP is unencrypted; never forward port 8767. Disable or rotate the code to revoke access. Access is off after restart. OBS URLs are unchanged.

Scan the desktop Mobile control QR code to open and pair automatically. The QR contains the current pairing credential; keep it off-stream and rotate it if exposed.

### Overlay Studio (5.1)
Open Header builder from the sidebar. Choose a preset, drag or resize widgets, edit properties, enable custom header and save. The existing 1920 × 110 OBS source is unchanged. Restore legacy header and save to revert. Refresh existing OBS browser sources once after installing 5.1 to enable future automatic version refresh.
