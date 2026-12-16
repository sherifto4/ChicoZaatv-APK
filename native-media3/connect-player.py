from pathlib import Path

PUBLIC = Path("android/app/src/main/assets/public")
INDEX = PUBLIC / "index.html"
BRIDGE = PUBLIC / "chicozaa-native-player.js"

if not INDEX.is_file():
    raise SystemExit(f"Missing generated Android page: {INDEX}")
if not BRIDGE.is_file():
    raise SystemExit(f"Missing native player bridge: {BRIDGE}")

html = INDEX.read_text(encoding="utf-8")

# The native-player integration now lives in www/index.html itself.
# This script only validates the copied Android page; it must not inject a
# second player hook or rewrite the original application UI.
required = (
    'src="./chicozaa-native-player.js"',
    "window.ChicoZaaNativePlayer.canPlay(url, kind)",
    "window.ChicoZaaNativePlayer.open(url, kind)",
    "legacyPlyr.style.display = 'none'",
    "if (kind === 'embed') {",
    "embedFrame.src = url;",
)
missing = [item for item in required if item not in html]
if missing:
    raise SystemExit("Native player integration validation failed: " + ", ".join(missing))

if "com.tdm.manager" in html or "openInTdm" in html or "ACTION_SEND" in html:
    raise SystemExit("Unexpected external-player handoff code detected.")

print("Native Media3 integration verified in the main application page.")
print("Android WebView copy is ready; no legacy UI injection was performed.")
