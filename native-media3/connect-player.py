from pathlib import Path

PUBLIC = Path("android/app/src/main/assets/public")
INDEX = PUBLIC / "index.html"
BRIDGE = PUBLIC / "chicozaa-native-player.js"

if not INDEX.is_file():
    raise SystemExit(f"Missing generated Android page: {INDEX}")
if not BRIDGE.is_file():
    raise SystemExit(f"Missing native player bridge: {BRIDGE}")

html = INDEX.read_text(encoding="utf-8")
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
                // Send direct video/stream URLs to TDM, matching its documented
                // Android share-link integration. Embed URLs remain in ChicoZaa.
                if (
                    kind !== 'embed' &&
                    window.ChicoZaaNativePlayer &&
                    typeof window.ChicoZaaNativePlayer.openInTdm === 'function'
                ) {
                    try {
                        await window.ChicoZaaNativePlayer.openInTdm(url);
                        hideSpinner();
                        return;
                    } catch (tdmError) {
                        console.warn(
                            'TDM handoff unavailable; using the built-in player:',
                            tdmError
                        );
                    }
                }

                // Keep the web player hidden while the native player starts.
                if (
                    kind !== 'embed' &&
                    window.ChicoZaaNativePlayer &&
                    window.ChicoZaaNativePlayer.canPlay(url, kind)
                ) {
                    const previousVideoDisplay = videoElement.style.display;
                    const plyrRoot = playerContainer.querySelector('.plyr');
                    const previousPlyrDisplay = plyrRoot ? plyrRoot.style.display : '';
                    videoElement.style.display = 'none';
                    if (plyrRoot) plyrRoot.style.display = 'none';
                    playerContainer.style.backgroundColor = '#000';
                    try {
                        await window.ChicoZaaNativePlayer.open(url, kind);
                        hideSpinner();
                        return;
                    } catch (nativeError) {
                        videoElement.style.display = previousVideoDisplay || 'block';
                        if (plyrRoot) plyrRoot.style.display = previousPlyrDisplay;
                        console.warn(
                            'Native player failed; using the original player:',
                            nativeError
                        );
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
