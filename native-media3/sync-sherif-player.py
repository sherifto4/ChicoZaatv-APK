from pathlib import Path
import re
import shutil

ROOT = Path("sherif-player-source/app/src/main")
TARGET = Path("android/app/src/main")
JAVA_SOURCE = ROOT / "java/com/sherifto/sherifplayer"
JAVA_TARGET = TARGET / "java/com/sherifto4/chicozaatv"
RES_SOURCE = ROOT / "res"
RES_TARGET = TARGET / "res"

if not (JAVA_SOURCE / "PlayerActivity.kt").is_file():
    raise SystemExit("Latest SHERIF_PLAYER PlayerActivity.kt was not found.")
if not (JAVA_SOURCE / "PlaybackService.kt").is_file():
    raise SystemExit("Latest SHERIF_PLAYER PlaybackService.kt was not found.")

JAVA_TARGET.mkdir(parents=True, exist_ok=True)
activity = (JAVA_SOURCE / "PlayerActivity.kt").read_text(encoding="utf-8")
activity = activity.replace("package com.sherifto.sherifplayer.player", "package com.sherifto4.chicozaatv", 1)
activity = activity.replace("com.sherifto.sherifplayer", "com.sherifto4.chicozaatv")
activity = activity.replace("class PlayerActivity :", "class ChicoZaaPlayerActivity :", 1)
activity = activity.replace(
    "    private val subtitlePicker = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri -> uri?.let(::addSubtitle) }",
    """    private val subtitlePicker = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri -> uri?.let(::addSubtitle) }
    // Pick a local video through Android DocumentsUI without broad storage access.
    private val localVideoPicker = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        uri?.let { selected ->
            try { contentResolver.takePersistableUriPermission(selected, Intent.FLAG_GRANT_READ_URI_PERMISSION) } catch (_: Exception) { }
            currentStreamKind = "file"
            selectedServerKey = ""
            playUri(selected, "file")
        }
    }""",
    1
)
activity = activity.replace(
    "        setupButtons()\n        setupReferenceControls()",
    """        setupButtons()
        findViewById<TextView>(R.id.playerOpenLocalButton).setOnClickListener {
            localVideoPicker.launch(arrayOf("video/*"))
        }
        setupChicoZaaServerButton(findViewById(R.id.playerServerButton))
        setupReferenceControls()""",
    1
)
activity = activity.replace(
    "        val mime = when {",
    """        val requestedKind = kindOverride ?: intent.getStringExtra("chicozaa_stream_kind") ?: "file"
        val detectedMime = contentResolver.getType(uri) ?: intent.type
        val mime = when {""",
    1
)
activity = activity.replace(
    "intent.type == MimeTypes.APPLICATION_MPD",
    "detectedMime == MimeTypes.APPLICATION_MPD",
    1
)
activity = activity.replace(
    "intent.type == MimeTypes.APPLICATION_M3U8",
    "detectedMime == MimeTypes.APPLICATION_M3U8",
    1
)
activity = activity.replace(
    "intent.type?.startsWith(\"audio/\") == true -> intent.type",
    "detectedMime?.startsWith(\"audio/\") == true -> detectedMime",
    1
)
activity = activity.replace(
    "intent.type?.startsWith(\"video/\") == true -> intent.type",
    "detectedMime?.startsWith(\"video/\") == true -> detectedMime",
    1
)
# Keep Embed playback inside the SHERIF PLAYER Activity rather than falling
# back to ChicoZaa's legacy HTML/Plyr player.
activity = activity.replace(
    "import android.widget.TextView",
    "import android.widget.TextView\nimport android.webkit.WebView\nimport android.webkit.WebViewClient\nimport android.webkit.WebChromeClient\nimport android.webkit.WebResourceRequest\nimport android.webkit.WebResourceError\nimport org.json.JSONArray",
    1
)
activity = activity.replace(
    "    private lateinit var playerView: PlayerView",
    "    private lateinit var playerView: PlayerView\n    private var embedWebView: WebView? = null\n    private var serverOptions: List<ChicoZaaServerOption> = emptyList()\n    private var selectedServerKey: String = \"\"\n    private var currentStreamKind: String = \"file\"\n    private var serverButton: TextView? = null\n    private var playbackErrorDialogShowing = false\n    private data class ChicoZaaServerOption(val key: String, val label: String, val url: String, val kind: String)",
    1
)
server_methods = """    private fun readChicoZaaServerOptions(): List<ChicoZaaServerOption> {
        val raw = intent.getStringExtra("chicozaa_servers_json") ?: return emptyList()
        return try {
            val array = JSONArray(raw)
            (0 until array.length()).mapNotNull { index ->
                val item = array.optJSONObject(index) ?: return@mapNotNull null
                val key = item.optString("key")
                val label = item.optString("label")
                val url = item.optString("url")
                val kind = item.optString("kind", "file")
                if (key !in setOf("url", "hd", "sd", "low", "backup1", "backup2")) return@mapNotNull null
                if (!(url.startsWith("https://") || url.startsWith("http://"))) return@mapNotNull null
                if (kind !in setOf("hls", "dash", "file", "embed")) return@mapNotNull null
                ChicoZaaServerOption(key, label.ifBlank { key }, url, kind)
            }
        } catch (_: Exception) {
            emptyList()
        }
    }

    private fun setupChicoZaaServerButton(button: TextView?) {
        serverButton = button
        if (button == null) return
        button.visibility = if (serverOptions.size > 1) View.VISIBLE else View.GONE
        button.text = serverOptions.firstOrNull { it.key == selectedServerKey }?.label ?: "السيرفر"
        button.setOnClickListener { showChicoZaaServerPicker() }
    }

    private fun showChicoZaaServerPicker() {
        if (serverOptions.isEmpty()) return
        val labels = serverOptions.map { option ->
            if (option.key == selectedServerKey) "✓  ${option.label}" else option.label
        }.toTypedArray()
        AlertDialog.Builder(this)
            .setTitle("اختيار سيرفر القناة")
            .setItems(labels) { _, index -> switchChicoZaaServer(serverOptions[index]) }
            .setNegativeButton("إلغاء", null)
            .show()
    }

    private fun switchChicoZaaServer(option: ChicoZaaServerOption) {
        if (option.key == selectedServerKey && option.kind == currentStreamKind) return
        if (embedWebView != null || option.kind == "embed") {
            val next = Intent(this, ChicoZaaPlayerActivity::class.java).apply {
                data = Uri.parse(option.url)
                putExtra("chicozaa_stream_kind", option.kind)
                putExtra("chicozaa_servers_json", intent.getStringExtra("chicozaa_servers_json") ?: "[]")
                putExtra("chicozaa_selected_server", option.key)
            }
            startActivity(next)
            finish()
            return
        }
        selectedServerKey = option.key
        currentStreamKind = option.kind
        serverButton?.text = option.label
        playUri(Uri.parse(option.url), option.kind)
    }

"""
embed_mode = """        if (currentStreamKind == "embed") {
            val embed = WebView(this).apply {
                settings.javaScriptEnabled = true
                settings.domStorageEnabled = true
                settings.mediaPlaybackRequiresUserGesture = false
                settings.loadsImagesAutomatically = true
                webViewClient = object : WebViewClient() {
                    override fun onReceivedError(view: WebView?, request: WebResourceRequest?, error: WebResourceError?) {
                        if (request?.isForMainFrame == true && !isFinishing) {
                            AlertDialog.Builder(this@ChicoZaaPlayerActivity)
                                .setTitle("تعذر فتح رابط Embed")
                                .setMessage(error?.description?.toString() ?: "تعذر تحميل صفحة الفيديو.")
                                .setPositiveButton("إعادة المحاولة") { _, _ -> view?.reload() }
                                .setNegativeButton("إبقاء المشغل مفتوحًا", null)
                                .show()
                        }
                    }
                }
                webChromeClient = WebChromeClient()
            }
            embedWebView = embed
            val root = android.widget.FrameLayout(this)
            root.addView(embed, android.widget.FrameLayout.LayoutParams(
                android.view.ViewGroup.LayoutParams.MATCH_PARENT,
                android.view.ViewGroup.LayoutParams.MATCH_PARENT
            ))
            val topBar = LinearLayout(this).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = Gravity.CENTER_VERTICAL
                setPadding(8, 0, 12, 0)
                setBackgroundColor(0xCC101014.toInt())
            }
            val back = Button(this).apply {
                text = "‹"
                setOnClickListener { finish() }
            }
            val title = TextView(this).apply {
                text = "SHERIF PLAYER"
                setTextColor(Color.WHITE)
                textSize = 15f
                gravity = Gravity.CENTER_VERTICAL
            }
            val server = Button(this).apply { text = "السيرفر" }
            topBar.addView(back, LinearLayout.LayoutParams(52, 52))
            topBar.addView(title, LinearLayout.LayoutParams(0, 52, 1f))
            topBar.addView(server, LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, 48
            ))
            root.addView(topBar, android.widget.FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, 56, Gravity.TOP
            ))
            setContentView(root)
            setupChicoZaaServerButton(server)
            val target = intent.dataString
            if (!target.isNullOrBlank()) embed.loadUrl(target)
            return
        }
        setContentView(R.layout.activity_player)"""
content_setup = re.compile(
    r"(?m)^(\s*)setContentView\((?:[A-Za-z0-9_.]+\.)?R\.layout\.activity_player\)\s*$"
)
content_matches = list(content_setup.finditer(activity))
if len(content_matches) != 1:
    raise SystemExit(
        "Could not safely locate SHERIF PLAYER Activity content setup "
        f"(found {len(content_matches)} matches)."
    )
content_match = content_matches[0]
indent = content_match.group(1)
embed_block = embed_mode.replace("\\n", "\n")
embed_block = "\n".join((indent + line[8:] if line.startswith("        ") else line) for line in embed_block.split("\n"))
activity = activity[:content_match.start()] + embed_block + activity[content_match.end():]
if "    override fun onStart() {" not in activity:
    raise SystemExit("Could not locate SHERIF PLAYER Activity lifecycle insertion point.")
# Adapt the upstream lifecycle methods in place. Do not inject duplicate overrides.
back_method = """    override fun onBackPressed() {
        val web = embedWebView
        if (web != null) {
            if (web.canGoBack()) web.goBack() else finish()
        } else if (isFullscreen) {
            toggleFullscreen()
        } else {
            super.onBackPressed()
        }
    }"""
if activity.count("    override fun onBackPressed() {") != 1:
    raise SystemExit("Expected exactly one upstream onBackPressed method.")
activity = re.sub(
    r"    override fun onBackPressed\(\) \{.*?\n    \}",
    lambda _: back_method,
    activity,
    count=1,
    flags=re.S,
)
if activity.count("    override fun onDestroy() {") != 1:
    raise SystemExit("Expected exactly one upstream onDestroy method.")
activity = activity.replace(
    "        playerView.player = null",
    """        embedWebView?.apply { stopLoading(); loadUrl("about:blank"); removeAllViews(); destroy() }
        embedWebView = null
        if (::playerView.isInitialized) playerView.player = null""",
    1,
)

activity = activity.replace(
    "                        show(detail)",
    "                        showPlaybackError(detail)",
    1,
)
activity = activity.replace(
    "    private fun show(message: String) {",
    """    private fun showPlaybackError(message: String) {
        show(message)
        if (playbackErrorDialogShowing || isFinishing) return
        playbackErrorDialogShowing = true
        AlertDialog.Builder(this)
            .setTitle("تعذر تشغيل الفيديو")
            .setMessage(message)
            .setPositiveButton("إعادة المحاولة") { _, _ ->
                playbackErrorDialogShowing = false
                currentUri?.let { playUri(it, currentStreamKind) }
            }
            .setNegativeButton("إبقاء المشغل مفتوحًا", null)
            .setOnDismissListener { playbackErrorDialogShowing = false }
            .show()
    }

    private fun show(message: String) {""",
    1,
)
activity = activity.replace(
    "        setupButtons()\n        setupReferenceControls()",
    "        setupButtons()\n        setupChicoZaaServerButton(findViewById(R.id.playerServerButton))\n        setupReferenceControls()",
    1,
)
activity = activity.replace(
    "incomingUri()?.let(::playUri)",
    "incomingUri()?.let { playUri(it, currentStreamKind) }",
    1,
)
activity = activity.replace(
    "    private fun playUri(uri: Uri) {",
    "    private fun playUri(uri: Uri, kindOverride: String? = null) {",
    1,
)
activity = activity.replace(
    '            path.endsWith(".m3u8") -> MimeTypes.APPLICATION_M3U8',
    '            requestedKind == "hls" || path.endsWith(".m3u8") || detectedMime == MimeTypes.APPLICATION_M3U8 -> MimeTypes.APPLICATION_M3U8',
    1,
)
activity = activity.replace(
    '            path.endsWith(".mpd") || detectedMime == MimeTypes.APPLICATION_MPD -> MimeTypes.APPLICATION_MPD',
    '            requestedKind == "dash" || path.endsWith(".mpd") || detectedMime == MimeTypes.APPLICATION_MPD -> MimeTypes.APPLICATION_MPD',
    1,
)
if "requestedKind == \"hls\"" not in activity or "requestedKind == \"dash\"" not in activity:
    raise SystemExit("SHERIF PLAYER stream-kind mapping is incomplete.")
if "WebView(this)" not in activity or "embedWebView" not in activity:
    raise SystemExit("SHERIF PLAYER Embed Activity adaptation failed.")
if "class ChicoZaaPlayerActivity :" not in activity or "package com.sherifto4.chicozaatv" not in activity:
    raise SystemExit("Could not safely adapt the upstream SHERIF PLAYER Activity.")
connect_marker = "    private fun connectPlaybackSession() {"
if activity.count(connect_marker) != 1:
    raise SystemExit("Could not locate SHERIF PLAYER playback-session method.")
activity = activity.replace(connect_marker, server_methods + connect_marker, 1)

on_create_marker = "        super.onCreate(savedInstanceState)"
if activity.count(on_create_marker) != 1:
    raise SystemExit("Could not locate SHERIF PLAYER onCreate entry.")
activity = activity.replace(
    on_create_marker,
    on_create_marker + """
        serverOptions = readChicoZaaServerOptions()
        selectedServerKey = intent.getStringExtra("chicozaa_selected_server") ?: ""
        currentStreamKind = intent.getStringExtra("chicozaa_stream_kind") ?: "file"
""",
    1,
)

if activity.count("    override fun onBackPressed() {") != 1:
    raise SystemExit("Merged player must contain exactly one Back handler.")
if activity.count("    override fun onDestroy() {") != 1:
    raise SystemExit("Merged player must contain exactly one lifecycle cleanup handler.")
for required_code in (
    "private fun switchChicoZaaServer(",
    "private fun showChicoZaaServerPicker(",
    "setupChicoZaaServerButton(findViewById(R.id.playerServerButton))",
    "if (::playerView.isInitialized) playerView.player = null",
):
    if required_code not in activity:
        raise SystemExit(f"SHERIF PLAYER integration check failed: {required_code}")

# Add diagnostic breadcrumbs after the upstream player source has been transformed.
activity = activity.replace(
    "        super.onCreate(savedInstanceState)",
    """        super.onCreate(savedInstanceState)
        ChicoZaaDiagnostics.install(this)
        ChicoZaaDiagnostics.log(this, "PLAYER_ACTIVITY", "onCreate; kind=" + (intent.getStringExtra("chicozaa_stream_kind") ?: "unknown"))""",
    1,
)
activity = activity.replace(
    "    override fun onDestroy() {",
    """    override fun onDestroy() {
        ChicoZaaDiagnostics.log(this, "PLAYER_ACTIVITY", "onDestroy; finishing=" + isFinishing)""",
    1,
)
if "onPlayerError" in activity:
    activity = re.sub(
        r"(override fun onPlayerError\(error: PlaybackException\)\s*\{)",
        r'''\1\n                        val httpError = generateSequence(error as Throwable?) { it.cause }\n                            .filterIsInstance<androidx.media3.datasource.HttpDataSource.InvalidResponseCodeException>()\n                            .firstOrNull()\n                        val failedUri = httpError?.dataSpec?.uri\n                        val safeRequest = failedUri?.let { uri -> uri.scheme.toString() + "://" + uri.host + (uri.path ?: "") } ?: "unknown"\n                        ChicoZaaDiagnostics.log(this@ChicoZaaPlayerActivity, "MEDIA3_PLAYBACK_ERROR", "code=" + error.errorCode + "; name=" + error.errorCodeName + "; message=" + error.message + "; httpStatus=" + (httpError?.responseCode ?: "n/a") + "; request=" + safeRequest, error)''' ,
        activity,
        count=1,
    )

diagnostics_source = Path("native-media3/src/main/java/com/sherifto4/chicozaatv/ChicoZaaDiagnostics.kt")
if not diagnostics_source.is_file():
    raise SystemExit("ChicoZaaDiagnostics.kt source is missing.")
shutil.copy2(diagnostics_source, JAVA_TARGET / "ChicoZaaDiagnostics.kt")

# Keep the integrated screen focused on playback only: no server picker or local-app button.
activity = activity.replace("import org.json.JSONArray\\n", "")
activity = re.sub(r"\\n\\s*    private val localVideoPicker = registerForActivityResult\\(ActivityResultContracts.OpenDocument\\(\\)\\) \\{ uri ->[\\s\\S]*?\\n    \\}", "", activity, count=1)
activity = re.sub(r"\\n\\s*    private var serverOptions: List<ChicoZaaServerOption> = emptyList\\(\\)[\\s\\S]*?private data class ChicoZaaServerOption\\([^\\n]+\\)", "\\n    private var currentStreamKind: String = \\"file\\"\\n    private var playbackErrorDialogShowing = false", activity, count=1)
activity = re.sub(r"\\n\\s*    private fun readChicoZaaServerOptions\\(\\): List<ChicoZaaServerOption> \\{[\\s\\S]*?\\n    private fun connectPlaybackSession\\(\\)", "\\n    private fun connectPlaybackSession()", activity, count=1)
activity = re.sub(r"\\n\\s*findViewById<TextView>\\(R.id.playerOpenLocalButton\\)\\.setOnClickListener \\{[\\s\\S]*?\\n        \\}", "", activity, count=1)
activity = re.sub(r"\\n\\s*setupChicoZaaServerButton\\(findViewById\\(R.id.playerServerButton\\)\\)", "", activity)
activity = re.sub(r"\\n\\s*val server = Button\\(this\\)\\.apply \\{ text = \\"السيرفر\\" \\}\\n", "\\n", activity, count=1)
activity = re.sub(r"\\n\\s*topBar\\.addView\\(server, LinearLayout\\.LayoutParams\\([\\s\\S]*?\\n            \\)\\)", "", activity, count=1)
activity = re.sub(r"\\n\\s*setupChicoZaaServerButton\\(server\\)", "", activity, count=1)
activity = re.sub(r"\\n\\s*serverOptions = readChicoZaaServerOptions\\(\\)\\n\\s*selectedServerKey = intent\\.getStringExtra\\(\\"chicozaa_selected_server\\"\\) \\?: \\"\\"\\n", "\\n", activity, count=1)
for removed in ("playerOpenLocalButton", "localVideoPicker", "playerServerButton", "setupChicoZaaServerButton", "showChicoZaaServerPicker", "readChicoZaaServerOptions", "switchChicoZaaServer", "ChicoZaaServerOption", "selectedServerKey", "serverOptions", "JSONArray"):
    if removed in activity:
        raise SystemExit("Player-only cleanup left reference: " + removed)

(JAVA_TARGET / "ChicoZaaPlayerActivity.kt").write_text(activity, encoding="utf-8")

service = (JAVA_SOURCE / "PlaybackService.kt").read_text(encoding="utf-8")
service = service.replace("package com.sherifto.sherifplayer.player", "package com.sherifto4.chicozaatv", 1)
service = service.replace("com.sherifto.sherifplayer", "com.sherifto4.chicozaatv")
# Keep the upstream SHERIF PLAYER PlaybackService network stack unchanged.
# The standalone app's working manual-link flow uses ExoPlayer.Builder(this).build().
service = service.replace(
    "        super.onCreate()",
    """        super.onCreate()
        ChicoZaaDiagnostics.install(this)
        ChicoZaaDiagnostics.log(this, "PLAYBACK_SERVICE", "PlaybackService onCreate")""",
    1,
)
service = service.replace(
    "    override fun onDestroy() {",
    """    override fun onDestroy() {
        ChicoZaaDiagnostics.log(this, "PLAYBACK_SERVICE", "PlaybackService onDestroy")""",
    1,
)
(JAVA_TARGET / "PlaybackService.kt").write_text(service, encoding="utf-8")

(RES_TARGET / "layout").mkdir(parents=True, exist_ok=True)
shutil.copy2(RES_SOURCE / "layout/activity_player.xml", RES_TARGET / "layout/activity_player.xml")
player_layout = RES_TARGET / "layout/activity_player.xml"
player_xml = player_layout.read_text(encoding="utf-8")
if "playerServerButton" not in player_xml:
    title_pos = player_xml.find('android:id="@+id/playerTitle"')
    if title_pos < 0:
        raise SystemExit("Could not locate SHERIF PLAYER top-bar title for server control.")
    title_end = player_xml.find(">", title_pos)
    if title_end < 0:
        raise SystemExit("Could not locate SHERIF PLAYER title tag end.")
    server_button = '<TextView android:id="@+id/playerServerButton" android:layout_width="wrap_content" android:layout_height="34dp" android:gravity="center" android:paddingStart="10dp" android:paddingEnd="10dp" android:text="السيرفر" android:textColor="#FFFFFF" android:textSize="12sp" android:background="@drawable/bg_category_normal" android:visibility="gone"/>'
    player_xml = player_xml[:title_end + 1] + server_button + player_xml[title_end + 1:]
if "playerOpenLocalButton" not in player_xml:
    title_pos = player_xml.find('android:id="@+id/playerTitle"')
    title_end = player_xml.find(">", title_pos)
    if title_pos < 0 or title_end < 0:
        raise SystemExit("Could not locate SHERIF PLAYER title for local file picker.")
    local_button = '<TextView android:id="@+id/playerOpenLocalButton" android:layout_width="wrap_content" android:layout_height="34dp" android:gravity="center" android:paddingStart="10dp" android:paddingEnd="10dp" android:text="فتح ملف" android:textColor="#FFFFFF" android:textSize="12sp" android:background="@drawable/bg_category_normal" android:clickable="true" android:focusable="true"/>'
    player_xml = player_xml[:title_end + 1] + local_button + player_xml[title_end + 1:]
player_layout.write_text(player_xml, encoding="utf-8")
(RES_TARGET / "drawable").mkdir(parents=True, exist_ok=True)
# Copy the exact upstream player styles and every drawable used by the native
# player screen/service. Do not recreate or approximate the original layout.
(RES_TARGET / "values").mkdir(parents=True, exist_ok=True)
upstream_styles = (RES_SOURCE / "values/styles.xml").read_text(encoding="utf-8")
# AppTheme already belongs to Capacitor/ChicoZaa. Import only the original
# SHERIF PLAYER control styles to avoid a duplicate Android resource name.
app_theme_start = upstream_styles.find('<style name="AppTheme"')
if app_theme_start < 0:
    raise SystemExit("Could not find upstream AppTheme style.")
app_theme_end = upstream_styles.find("</style>", app_theme_start)
if app_theme_end < 0:
    raise SystemExit("Could not find the end of upstream AppTheme style.")
upstream_styles = (
    upstream_styles[:app_theme_start] +
    upstream_styles[app_theme_end + len("</style>"):]
)
(RES_TARGET / "values/sherif_player_styles.xml").write_text(
    upstream_styles,
    encoding="utf-8"
)

for name in (
    "bg_category_normal.xml",
    "bg_category_selected.xml",
    "bg_player_glass_control.xml",
    "bg_reference_tool_circle.xml",
    "ic_notification_close.xml",
):
    source = RES_SOURCE / "drawable" / name
    if not source.is_file():
        raise SystemExit(f"Missing upstream SHERIF PLAYER drawable: {source}")
    shutil.copy2(source, RES_TARGET / "drawable" / name)

required = (
    RES_TARGET / "layout" / "activity_player.xml",
    RES_TARGET / "values" / "sherif_player_styles.xml",
    RES_TARGET / "drawable" / "bg_category_normal.xml",
    RES_TARGET / "drawable" / "bg_category_selected.xml",
    RES_TARGET / "drawable" / "bg_player_glass_control.xml",
    RES_TARGET / "drawable" / "bg_reference_tool_circle.xml",
    RES_TARGET / "drawable" / "ic_notification_close.xml",
)
for resource in required:
    if not resource.is_file():
        raise SystemExit(f"SHERIF PLAYER integration is incomplete; missing {resource}")

print("Synced complete original SHERIF PLAYER Activity, service, layout, styles and drawable resources.")
