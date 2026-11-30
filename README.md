# vatsim-stream-companion
A customizable VATSIM streaming companion for OBS Studio.

## Windows desktop edition
Extract the release ZIP and launch the executable. Keep the web folder beside it. Microsoft Edge WebView2 Runtime is required. Close the dashboard to hide it; reopen it from the tray. Use Exit companion to stop the server. OBS browser-source URLs remain unchanged. To run from source, install dependencies with `python -m pip install -r requirements.txt`.

## Updates
The Windows packaged app checks public GitHub releases at startup and every six hours. Use Check for updates in the tray to check manually. Installation requires confirmation, briefly disconnects OBS, and preserves LocalAppData. Install into a writable folder. The update helper retains a backup in its temporary staging directory. SHA-256 checks detect corruption but are not independent code signing.
