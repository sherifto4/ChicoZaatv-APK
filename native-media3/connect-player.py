from pathlib import Path
import re

PUBLIC = Path("android/app/src/main/assets/public")
INDEX = PUBLIC / "index.html"
BRIDGE = PUBLIC / "chicozaa-native-player.js"

if not INDEX.is_file():
    raise SystemExit(f"Missing generated Android page: {INDEX}")
if not BRIDGE.is_file():
    raise SystemExit(f"Missing native player bridge: {BRIDGE}")

html = INDEX.read_text(encoding="utf-8")

# Remove Plyr from the generated Android app; it remains available only to web builds.
plyr_pattern = r'\s*<script src="https://cdn\.jsdelivr\.net/npm/plyr@[^"]+/dist/plyr\.min\.js"></script>'
html, removed = re.subn(plyr_pattern, "", html, count=1)
if removed != 1:
    raise SystemExit("Could not safely remove the legacy Plyr library from Android.")

initialize_marker = "            initializePlayer();"
if html.count(initialize_marker) != 1:
    raise SystemExit("Could not safely identify the legacy player initialization.")
native_initialize = """            // Android uses SHERIF PLAYER (Media3) exclusively for direct media.
            // Browser builds retain their existing web player.
            if (!(window.ChicoZaaNativePlayer &&
                  window.ChicoZaaNativePlayer.isAndroidNative())) {
                initializePlayer();
            }"""
html = html.replace(initialize_marker, native_initialize, 1)

play_stream_marker = "async function playStream(streamData) {"
if html.count(play_stream_marker) != 1:
    raise SystemExit("Could not safely identify playStream.")
native_play_stream = """async function playStream(streamData) {
            // On Android, do not reveal or initialize the legacy HTML player even briefly.
            // Keep the channel list underneath and open the original SHERIF PLAYER Activity.
            if (window.ChicoZaaNativePlayer && window.ChicoZaaNativePlayer.isAndroidNative()) {
                // Android has no HTML video player. Open SHERIF PLAYER directly,
                // before touching the legacy player container or its <video> element.
                currentSection = 'player';
                currentStream = streamData;
                attemptedServers = new Set();
                const lastWorkingServer = localStorage.getItem('lastWorkingServer_' + streamData.name) || 'url';
                const firstServer = lastWorkingServer in streamData && isValidUrl(streamData[lastWorkingServer])
                    ? lastWorkingServer
                    : serverOrder.find(key => streamData[key] && isValidUrl(streamData[key]));
                if (!firstServer) {
                    console.error('This channel has no valid configured stream URL.');
                    goBack();
                    return;
                }
                const url = streamData[firstServer];
                const kind = getStreamKind(url);
                try {
                    await window.ChicoZaaNativePlayer.open(url, kind, streamData, firstServer);
                    goBack();
                } catch (nativeError) {
                    console.error('SHERIF PLAYER could not be opened:', nativeError);
                    goBack();
                }
                return;
            }
"""
html = html.replace(play_stream_marker, native_play_stream, 1)

function_marker = "async function switchServer(serverKey, automatic = false)"
if html.count(function_marker) != 1:
    raise SystemExit("Could not safely identify switchServer.")
function_pos = html.index(function_marker)
script_open = html.rfind("<script", 0, function_pos)
if script_open < 0:
    raise SystemExit("Could not identify the application script.")

script_tag = '<script src="./chicozaa-native-player.js"></script>\n'
if "chicozaa-native-player.js" not in html:
    # This file is injected only into the generated Android asset, never the web source.
    # The marker makes native routing deterministic even on Capacitor builds whose
    # platform helper is not exposed early enough during page startup.
    html = html[:script_open] + '<script>window.__CHICOZAA_ANDROID_APP__ = true;</script>\n' + script_tag + html[script_open:]

# Remove the HTML5 video element itself from Android. Leaving controls on this
# element lets WebView render its own legacy playback UI when native routing fails.
html, video_removed = re.subn(
    r'<video\b(?=[^>]*\bid="player")[^>]*>\s*</video>',
    '',
    html,
    count=1,
    flags=re.I,
)
if video_removed != 1:
    raise SystemExit("Could not safely remove the legacy HTML5 video element from Android.")

# Remove the legacy Plyr stylesheet too; it is retained only for browser builds.
html, plyr_css_removed = re.subn(
    r'\s*<link rel="stylesheet" href="https://cdn\\.jsdelivr\\.net/npm/plyr@[^"]+/dist/plyr\\.css"\\s*/>',
    '',
    html,
    count=1,
)
if plyr_css_removed != 1:
    raise SystemExit("Could not safely remove the legacy Plyr stylesheet from Android.")

embed_marker = "            try {\n                if (kind === 'embed') {"
if html.count(embed_marker) != 1:
    raise SystemExit("Could not safely identify the original Embed section.")

native_hook = """            try {
                // Every selected channel opens inside the SHERIF PLAYER Activity.
                // Direct streams use Media3; Embed pages use the Activity-owned WebView.
                if (
                    window.ChicoZaaNativePlayer &&
                    window.ChicoZaaNativePlayer.canPlay(url, kind)
                ) {
                    try {
                        await window.ChicoZaaNativePlayer.open(url, kind, currentStream, serverKey);
                        hideSpinner();
                        // Restore the ChicoZaa channel list underneath the native Activity.
                        // This prevents a black WebView player overlay when the user presses Back.
                        goBack();
                        return;
                    } catch (nativeError) {
                        console.error('SHERIF PLAYER could not be opened:', nativeError);
                        hideSpinner();
                        goBack();
                        return;
                    }
                }

                // Fail closed on Android: never show ChicoZaa's legacy HTML/Plyr player.
                // If the native bridge is unavailable, return to the channel list instead.
                if (
                    window.ChicoZaaNativePlayer &&
                    window.ChicoZaaNativePlayer.isAndroidNative()
                ) {
                    console.error('SHERIF PLAYER bridge rejected this stream; legacy player is disabled on Android.');
                    hideSpinner();
                    goBack();
                    return;
                }

                if (kind === 'embed') {"""
html = html.replace(embed_marker, native_hook, 1)

if html.count("window.ChicoZaaNativePlayer.canPlay(url, kind)") != 1:
    raise SystemExit("Native player connection verification failed.")
if html.count("if (kind === 'embed') {") != 1 or "embedFrame.src = url;" not in html:
    raise SystemExit("Browser Embed fallback was not preserved.")
if "dist/plyr.min.js" in html:
    raise SystemExit("Legacy Plyr library is still included in the Android page.")
if "window.ChicoZaaNativePlayer.isAndroidNative()" not in html:
    raise SystemExit("Android legacy-player initialization guard is missing.")

INDEX.write_text(html, encoding="utf-8")
print("SHERIF PLAYER is the only native direct-media player.")
print("Legacy Plyr library and initialization removed from the Android build.")
print("Android Embed pages are routed into SHERIF PLAYER Activity WebView.")
print("Original www/index.html remains unchanged for web builds.")
