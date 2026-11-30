VATSIM Stream Companion V3
Windows: install Python 3, stop the old Aircraft Spotlight server, extract this entire folder, run Start_Companion.bat. Keep the console and dashboard open. Dashboard: http://127.0.0.1:8766/control. Enter CID and optional ATIS airport, save. Use dashboard settings rather than individual overlay settings. OBS Browser Sources (Local File unchecked):
/header 1920 x 110
/vertical 1080 x 1920
/traffic 1200 x 140
/overlay 480 x 150 (existing spotlight URL)
All URLs start http://127.0.0.1:8766. Existing source positions unchanged. Custom OBS dock can use /control or /spotlight-control. Do not capture the dashboard on stream. Settings saved in settings.json. Spotlight starts hidden on restart. If certificate errors recur, check Windows clock and run py -3 -m pip install --upgrade certifi; browser fallback runs in dashboard spotlight controls. Certificate verification remains enabled. Airport database needs internet access. Traffic coverage and flight progress are estimates. No PTT, native plugin, or executable installer in V1. To revert, stop companion and restore previous source URLs/files.

V2: Windows PTT frequency glow, default F20. Configure F1–F24 or disable in dashboard. Hold PTT to test status. No input interception or microphone access. PTT indicates key state, not confirmed radio transmission.
Upgrade: stop V1, extract V2, copy your old settings.json into the new stream_companion folder if present, then run Start_Companion.bat. URLs and dimensions unchanged.

V3: Appearance & profiles in dashboard. Stop V2, extract into a new folder, copy settings.json from V2 if present, then launch. Appearance is saved separately in appearance.json. Save appearance applies changes to open overlays within about one second (traffic rotation/ATIS timing applies on next cycle). Reset defaults stages original appearance; click Save appearance to apply. Profiles save appearance only, not CID, airport or PTT binding. Import replaces appearance and profiles after confirmation. Export provides a JSON backup. Fonts must be installed on Windows; no font downloads included. Background opacity affects existing filled panels, not the transparent standalone traffic source. Layout geometry and branding gap are fixed; text scaling is deliberately limited. Preview is sample frequency data; overlay manager links open actual live sources. Keep V2 as backup.

MODULAR BUILD (Windows)
Copy your old settings.json and appearance.json beside spotlight.py before building.
Close the old companion. Double-click Build_Companion.bat (requires Python and internet).
Launch dist\VATSIM Stream Companion.exe. Keep dist\web beside the EXE.
Settings migrate on first launch if not already present in %LOCALAPPDATA%\VATSIM Stream Companion.
Existing settings in that directory take precedence. Back up that directory before upgrades.
For frontend-only updates, replace the relevant files in dist\web and refresh OBS/dashboard.
Backend changes require rebuilding. This version retains the console; no tray or updater yet.

DESKTOP TRAY UPDATE
Close the old companion, then run Build_Companion.bat on Windows.
Keep dist/web beside the new executable. Existing LOCALAPPDATA settings are reused.
The tray icon may appear under the Windows hidden icons arrow. Double-click to open dashboard; right-click for menu and Exit. Closing the browser does not stop the server.
Optional: create a shortcut to the EXE with --minimized appended to its target to suppress dashboard launch.
Startup errors appear in a message box; diagnostic log is in the settings folder.
Source-mode launch requires pip install pystray pillow certifi.
