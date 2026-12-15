from pathlib import Path

PUBLIC = Path("android/app/src/main/assets/public")
INDEX = PUBLIC / "index.html"
BRIDGE = PUBLIC / "chicozaa-native-player.js"

if not INDEX.is_file():
    raise SystemExit(f"Missing generated Android page: {INDEX}")
if not BRIDGE.is_file():
    raise SystemExit(f"Missing native player bridge: {BRIDGE}")

html = INDEX.read_text(encoding="utf-8")

# Native Media3 owns direct media playback. Do not briefly expose the legacy
# Plyr controls while the native Activity is being opened. Embed playback keeps
# its original browser controls.
legacy_controls = "            showSpinner();\\n            showPlaybackControls();\\n\\n            const videoElement"
if html.count(legacy_controls) != 1:
    raise SystemExit("Could not safely locate legacy player controls.")
html = html.replace(
    legacy_controls,
    "            showSpinner();\\n\\n            const videoElement",
    1,
)
embed_controls = "                if (kind === 'embed') {\\n                    videoElement.style.display = 'none';"
if html.count(embed_controls) != 1:
    raise SystemExit("Could not safely locate Embed controls.")
html = html.replace(
    embed_controls,
    "                if (kind === 'embed') {\\n                    showPlaybackControls();\\n                    videoElement.style.display = 'none';",
    1,
)
function_marker = "async function switchServer(serverKey, automatic = false)"
if html.count(function_marker) != 1:
    raise SystemExit("Could not safely identify switchServer.")

function_pos = html.index(function_marker)
script_open = html.rfind("<script", 0, function_pos)
if script_open < 0:
    raise SystemExit("Could not identify the application script.")

script_tag = '<script src="./chicozaa-native-player.js"></script>\n'
if "chicozaa-native-player.js" not in html:
    html = html[:script_open] + script_tag + html[script_open:]

embed_marker = "            try {\n                if (kind === 'embed') {"
if html.count(embed_marker) != 1:
    raise SystemExit("Could not safely identify the original Embed section.")

native_hook = """            try {
                // Direct media links use ChicoZaa's own Media3 player.
                // Never launch an external app or expose the legacy HTML controls.
                if (
                    kind !== 'embed' &&
                    window.ChicoZaaNativePlayer &&
                    window.ChicoZaaNativePlayer.canPlay(url, kind)
                ) {
                    const plyrRoot = playerContainer.querySelector('.plyr');
                    videoElement.style.display = 'none';
                    if (plyrRoot) plyrRoot.style.display = 'none';
                    playerContainer.style.backgroundColor = '#000';
                    try {
                        await window.ChicoZaaNativePlayer.open(url, kind);
                        hideSpinner();
                        return;
                    } catch (nativeError) {
                        console.warn('ChicoZaa Media3 playback failed:', nativeError);
                        // Keep the old browser player hidden. Try the next configured
                        // server through the same Media3 path instead.
                        videoElement.style.display = 'none';
                        if (plyrRoot) plyrRoot.style.display = 'none';
                        hideSpinner();
                        failThisAttempt();
                        return;
                    }
                }

                if (kind === 'embed') {"""


html = html.replace(embed_marker, native_hook, 1)

if html.count("window.ChicoZaaNativePlayer.canPlay(url, kind)") != 1:
    raise SystemExit("Native player connection verification failed.")
if html.count("window.ChicoZaaNativePlayer.open(url, kind)") != 1:
    raise SystemExit("Native player stream type handoff verification failed.")
if html.count("if (kind === 'embed') {") != 1:
    raise SystemExit("Embed branch verification failed.")
if "embedFrame.src = url;" not in html:
    raise SystemExit("Original Embed implementation was not found.")

INDEX.write_text(html, encoding="utf-8")
print("Native player bridge connected successfully.")
print("Original www/index.html was not modified.")
