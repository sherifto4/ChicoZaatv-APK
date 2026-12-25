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
native_initialize = """            // Android is identified by the build marker, not by whether the bridge loaded.
            // This prevents a missing bridge from silently initializing the removed HTML player.
            if (!(window.__CHICOZAA_ANDROID_APP__ === true ||
                  (window.ChicoZaaNativePlayer &&
                   window.ChicoZaaNativePlayer.isAndroidNative()))) {
                initializePlayer();
            }"""
html = html.replace(initialize_marker, native_initialize, 1)

play_stream_marker = "async function playStream(streamData) {"
if html.count(play_stream_marker) != 1:
    raise SystemExit("Could not safely identify playStream.")
native_play_stream = """async function playStream(streamData) {
            // Android is identified independently from the JS plugin bridge.
            // Never fall through to the removed HTML player on Android.
            if (window.__CHICOZAA_ANDROID_APP__ === true ||
                (window.ChicoZaaNativePlayer && window.ChicoZaaNativePlayer.isAndroidNative())) {
                const reportNativeLaunchError = (message) => {
                    console.error('[ChicoZaa native player]', message);
                    let notice = document.getElementById('chicozaa-native-launch-error');
                    if (!notice) {
                        notice = document.createElement('div');
                        notice.id = 'chicozaa-native-launch-error';
                        notice.style.cssText = 'position:fixed;z-index:2147483647;left:16px;right:16px;top:18%;padding:16px;border:1px solid #ff5252;border-radius:14px;background:#171717;color:#fff;text-align:center;font: bold 14px/1.6 sans-serif;box-shadow:0 8px 30px #000b';
                        document.body.appendChild(notice);
                    }
                    notice.textContent = message;
                    notice.style.display = 'block';
                };
                if (!window.ChicoZaaNativePlayer) {
                    reportNativeLaunchError('تعذر تحميل جسر SHERIF PLAYER داخل التطبيق. أعد فتح التطبيق وأرسل تقرير الأخطاء.');
                    return;
                }
                if (!streamData || typeof streamData !== 'object') {
                    reportNativeLaunchError('بيانات القناة غير صالحة.');
                    return;
                }
                const lastWorkingServer = localStorage.getItem('lastWorkingServer_' + (streamData.name || '')) || 'url';
                const firstServer = lastWorkingServer in streamData && isValidUrl(streamData[lastWorkingServer])
                    ? lastWorkingServer
                    : serverOrder.find(key => streamData[key] && isValidUrl(streamData[key]));
                if (!firstServer) {
                    reportNativeLaunchError('القناة لا تحتوي على رابط بث صالح في بياناتها.');
                    return;
                }
                const url = streamData[firstServer];
                const kind = getStreamKind(url);
                try {
                    await window.ChicoZaaNativePlayer.open(url, kind, streamData, firstServer);
                } catch (nativeError) {
                    reportNativeLaunchError('تعذر فتح المشغل: ' + (nativeError && nativeError.message ? nativeError.message : String(nativeError)));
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
    r'\s*<link rel="stylesheet" href="https://cdn\.jsdelivr\.net/npm/plyr@[^"]+/dist/plyr\.css"\s*/>',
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
                        // Keep the channel list intact beneath the native Activity.
                        return;
                    } catch (nativeError) {
                        console.error('SHERIF PLAYER could not be opened:', nativeError);
                        hideSpinner();
                        return;
                    }
                }

                // Fail closed on Android: never show ChicoZaa's legacy HTML/Plyr player.
                // If the native bridge is unavailable, return to the channel list instead.
                if (
                    window.__CHICOZAA_ANDROID_APP__ === true ||
                    (window.ChicoZaaNativePlayer && window.ChicoZaaNativePlayer.isAndroidNative())
                ) {
                    const message = 'تعذر فتح SHERIF PLAYER. لن يتم تشغيل المشغل القديم على Android.';
                    console.error(message, { url: url, kind: kind });
                    if (window.ChicoZaaNativePlayer && window.ChicoZaaNativePlayer.showError) {
                        window.ChicoZaaNativePlayer.showError(message);
                    }
                    hideSpinner();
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
