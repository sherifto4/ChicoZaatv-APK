package com.sherifto4.chicozaatv

import android.app.PictureInPictureParams
import android.content.ContentValues
import android.content.BroadcastReceiver
import android.content.Context
import android.content.IntentFilter
import android.media.AudioManager
import android.graphics.Bitmap
import android.graphics.Rect
import android.os.Handler
import android.os.Looper
import android.view.PixelCopy
import android.provider.MediaStore
import android.content.ComponentName
import android.content.Intent
import android.content.res.Configuration
import android.content.pm.ActivityInfo
import android.content.pm.PackageManager
import android.net.Uri
import android.graphics.Color
import android.os.Build
import android.os.Bundle
import android.util.Rational
import android.view.View
import android.view.ViewGroup
import android.view.MotionEvent
import android.view.Gravity
import android.widget.LinearLayout
import android.widget.SeekBar
import android.view.WindowManager
import androidx.core.content.ContextCompat
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import kotlin.math.min
import android.widget.Button
import android.widget.TextView
import android.webkit.WebView
import android.webkit.WebViewClient
import android.webkit.WebChromeClient
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.media3.common.C
import androidx.media3.common.MediaItem
import androidx.media3.common.MediaMetadata
import androidx.media3.common.MimeTypes
import androidx.media3.common.PlaybackException
import androidx.media3.common.PlaybackParameters
import androidx.media3.common.Player
import androidx.media3.common.TrackSelectionOverride
import androidx.media3.common.Tracks
import androidx.media3.session.MediaController
import androidx.media3.session.SessionToken
import androidx.media3.ui.AspectRatioFrameLayout
import androidx.media3.ui.CaptionStyleCompat
import androidx.media3.ui.PlayerView
import com.google.common.util.concurrent.ListenableFuture
import java.util.concurrent.Executor
import java.io.File

class ChicoZaaPlayerActivity : AppCompatActivity() {
    private lateinit var playerView: PlayerView
    private var embedWebView: WebView? = null
    private lateinit var feedback: TextView
    private var controllerFuture: ListenableFuture<MediaController>? = null
    private var player: MediaController? = null
    private var locked = false
    private var currentSpeed = 1f
    private var currentUri: Uri? = null
    private var originalRequestedOrientation = ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED
    private var aspectIndex = 0
    private var isFullscreen = false
    private var isLandscape = false
    private var automaticOrientationEnabled = true
    private var automaticFullscreenApplied = false
    private var isMirrored = false
    private var nightMode = false
    private var toolsExpanded = true
    private lateinit var nightOverlay: View
    private var isMuted = false
    private var previousVolume = -1
    private var brightnessLevel = 50
    private var repeatMode = Player.REPEAT_MODE_OFF
    private var lastSafeScale = 1f
    private val audioManager by lazy { getSystemService(AUDIO_SERVICE) as AudioManager }
    private val gestureHandler = Handler(Looper.getMainLooper())
    private val controlsHandler = Handler(Looper.getMainLooper())
    private var controlsVisible = true
    private val hideControlsTask = Runnable { if (player?.isPlaying == true && !locked) setPlayerControlsVisible(false) }
    private val progressUpdateTask = object : Runnable {
        override fun run() {
            val controller = player
            val bar = findViewById<SeekBar?>(R.id.playerProgress)
            if (controller != null && bar != null && !bar.isPressed) {
                val duration = controller.duration.coerceAtLeast(0L)
                val position = controller.currentPosition.coerceAtLeast(0L)
                bar.max = 1000
                bar.progress = if (duration > 0L) ((position.toDouble() / duration) * 1000).toInt().coerceIn(0, 1000) else 0
                findViewById<TextView>(R.id.currentTimeText).text = format(position)
                findViewById<TextView>(R.id.totalTimeText).text = format(duration)
                findViewById<Button>(R.id.centerPlayButton).text = if (controller.isPlaying) "Ⅱ" else "▶"
            }
            controlsHandler.postDelayed(this, 500L)
        }
    }
    private var gestureStartX = 0f
    private var gestureStartY = 0f
    private var gestureStartPosition = 0L
    private var gestureStartVolume = 0
    private var gestureStartBrightness = 50
    private var gestureMode = 0
    private var gestureMoved = false
    private var gestureLongPressed = false
    private var lastGestureTap = 0L
    private var longPressTask: Runnable? = null
    private var selectedSubtitleUri: Uri? = null
    private var selectedSubtitleMime: String? = null
    private var subtitleOffsetMs = 0L
    private var subtitleSize = 0.055f
    private var subtitleColor = Color.WHITE
    private val playerMainExecutor: Executor by lazy { androidx.core.content.ContextCompat.getMainExecutor(this) }
    private val subtitlePicker = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri -> uri?.let(::addSubtitle) }

    private var closeReceiverRegistered = false
    private val closeFromNotificationReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context?, intent: Intent?) {
            if (intent?.action == PlaybackService.ACTION_CLOSE_PLAYER) finish()
        }
    }

    @Deprecated("Deprecated in Android API")
    override fun onBackPressed() {
        val web = embedWebView
        if (web != null && web.canGoBack()) web.goBack() else super.onBackPressed()
    }

    override fun onDestroy() {
        ChicoZaaDiagnostics.log(this, "PLAYER_ACTIVITY", "onDestroy; finishing=$isFinishing")
        embedWebView?.apply { stopLoading(); loadUrl("about:blank"); removeAllViews(); destroy() }
        embedWebView = null
        super.onDestroy()
    }

    override fun onStart() {
        super.onStart()
        if (!closeReceiverRegistered) {
            ContextCompat.registerReceiver(
                this,
                closeFromNotificationReceiver,
                IntentFilter(PlaybackService.ACTION_CLOSE_PLAYER),
                ContextCompat.RECEIVER_NOT_EXPORTED
            )
            closeReceiverRegistered = true
        }
    }

    override fun onStop() {
        if (closeReceiverRegistered) {
            unregisterReceiver(closeFromNotificationReceiver)
            closeReceiverRegistered = false
        }
        super.onStop()
    }


    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        ChicoZaaDiagnostics.install(this)
        ChicoZaaDiagnostics.log(this, "PLAYER_ACTIVITY", "onCreate; kind=${intent.getStringExtra("chicozaa_stream_kind") ?: "unknown"}")
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        window.decorView.layoutDirection = View.LAYOUT_DIRECTION_LTR
        if (intent.getStringExtra("chicozaa_stream_kind") == "embed") {
            val embed = WebView(this).apply {
                settings.javaScriptEnabled = true
                settings.domStorageEnabled = true
                settings.mediaPlaybackRequiresUserGesture = false
                settings.loadsImagesAutomatically = true
                webViewClient = WebViewClient()
                webChromeClient = WebChromeClient()
            }
            embedWebView = embed
            setContentView(embed)
            val target = intent.dataString
            if (!target.isNullOrBlank()) embed.loadUrl(target)
            return
        }
        setContentView(R.layout.activity_player)
        window.decorView.layoutDirection = View.LAYOUT_DIRECTION_LTR
        window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or View.SYSTEM_UI_FLAG_FULLSCREEN or View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
        window.setStatusBarColor(Color.BLACK)
        window.setNavigationBarColor(Color.BLACK)
        originalRequestedOrientation = requestedOrientation
        nightOverlay = View(this).apply {
            setBackgroundColor(0x26D9A45B)
            visibility = View.GONE
            isClickable = false
            isFocusable = false
        }
        (findViewById<android.widget.FrameLayout>(R.id.playerRoot)).addView(
            nightOverlay,
            1,
            android.widget.FrameLayout.LayoutParams(-1, -1)
        )
        playerView = findViewById(R.id.playerView)
        feedback = findViewById(com.sherifto4.chicozaatv.R.id.gestureFeedback)
        playerView.setResizeMode(AspectRatioFrameLayout.RESIZE_MODE_FIT)
        setupButtons()
        setupReferenceControls()
        applyReferenceScaling()
        controlsHandler.post(progressUpdateTask)
        findViewById<Button>(R.id.fullscreenExitButton).setOnClickListener { if (isFullscreen) toggleFullscreen() }
        findViewById<Button>(R.id.pipButton).visibility = if (Build.VERSION.SDK_INT >= 26 && packageManager.hasSystemFeature(PackageManager.FEATURE_PICTURE_IN_PICTURE)) View.VISIBLE else View.GONE
        setupGestures()
        playerView.controllerShowTimeoutMs = 10_000
        playerView.setControllerVisibilityListener(
            PlayerView.ControllerVisibilityListener { visibility ->
                if (visibility == View.VISIBLE) {
                    setOverlayVisibility(true)
                    scheduleControlsHide()
                } else {
                    setOverlayVisibility(false)
                }
            }
        )
        setOverlayVisibility(true)
        connectPlaybackSession()
    }

    private fun connectPlaybackSession() {
        val token = SessionToken(this, ComponentName(this, PlaybackService::class.java))
        val future = MediaController.Builder(this, token).buildAsync()
        controllerFuture = future
        future.addListener({
            try {
                val connected = future.get()
                player = connected
                playerView.player = connected
                applySubtitleStyle()
                connected.addListener(object : Player.Listener {
                    override fun onPlayerError(error: PlaybackException) {
                        ChicoZaaDiagnostics.log(this@ChicoZaaPlayerActivity, "MEDIA3_PLAYBACK_ERROR", "code=${error.errorCode}; name=${error.errorCodeName}", error)
                        val detail = when (error.errorCode) {
                            PlaybackException.ERROR_CODE_DECODER_INIT_FAILED,
                            PlaybackException.ERROR_CODE_DECODING_FAILED,
                            PlaybackException.ERROR_CODE_DECODING_FORMAT_UNSUPPORTED,
                            PlaybackException.ERROR_CODE_DECODING_FORMAT_EXCEEDS_CAPABILITIES ->
                                "ترميز الصوت أو الفيديو غير مدعوم من الجهاز أو من مفكك الترميز المتاح. جرّب ملفًا بترميز H.264/AAC أو ملفًا آخر."
                            PlaybackException.ERROR_CODE_IO_NETWORK_CONNECTION_FAILED,
                            PlaybackException.ERROR_CODE_IO_NETWORK_CONNECTION_TIMEOUT -> "تعذر الاتصال بمصدر البث. تحقق من الرابط والإنترنت."
                            else -> "تعذر تشغيل الوسائط (${error.errorCodeName}). قد يكون الملف تالفًا أو الرابط غير صالح."
                        }
                        show(detail)
                    }
                    override fun onTracksChanged(tracks: Tracks) {
                        updateTrackButtons(tracks)
                    }
                    override fun onVideoSizeChanged(videoSize: androidx.media3.common.VideoSize) {
                        if (videoSize.width > 0 && videoSize.height > 0) {
                            if (automaticOrientationEnabled) playerView.setResizeMode(AspectRatioFrameLayout.RESIZE_MODE_FIT)
                            // Enter fullscreen once per newly opened item, not on every track/size update.
                            automaticFullscreenApplied = true
                        }
                    }
                    override fun onIsPlayingChanged(isPlaying: Boolean) {
                        findViewById<Button>(R.id.centerPlayButton).text = if (isPlaying) "Ⅱ" else "▶"
                        if (isPlaying) scheduleControlsHide() else setPlayerControlsVisible(true)
                    }
                })
                incomingUri()?.let(::playUri)
            } catch (_: Exception) {
                show("تعذر الاتصال بخدمة تشغيل الوسائط")
            }
        }, playerMainExecutor)
    }

    private fun incomingUri(): Uri? {
        val directUrl = intent.getStringExtra(EXTRA_URL)
            ?.takeIf { it.startsWith("https://") || it.startsWith("http://") }
            ?.let(Uri::parse)
        if (directUrl != null) return directUrl
        return when (intent.action) {
            Intent.ACTION_SEND -> intent.getParcelableExtra<Uri>(Intent.EXTRA_STREAM)
            Intent.ACTION_VIEW -> intent.data
            else -> intent.data ?: intent.getParcelableExtra<Uri>(Intent.EXTRA_STREAM)
        } ?: intent.getStringExtra(Intent.EXTRA_TEXT)?.takeIf { it.startsWith("https://") || it.startsWith("http://") }?.let(Uri::parse)
    }

    private fun playUri(uri: Uri) {
        currentUri = uri
        // Re-enable automatic orientation for each new item; its dimensions decide the orientation.
        automaticOrientationEnabled = true
        automaticFullscreenApplied = false
        isLandscape = false
        aspectIndex = 0
        playerView.setResizeMode(AspectRatioFrameLayout.RESIZE_MODE_FIT)
        requestedOrientation = originalRequestedOrientation
        findViewById<TextView>(R.id.playerTitle).text = uri.lastPathSegment ?: "ChicoZaa"
        findViewById<TextView>(R.id.playerMediaTitle).text = uri.lastPathSegment ?: "ChicoZaa"
        val mimeLabel = contentResolver.getType(uri)?.substringAfter('/')?.uppercase().orEmpty()
        findViewById<TextView>(R.id.playerFormatBadge).apply { text = mimeLabel; visibility = if (mimeLabel.isBlank()) View.GONE else View.VISIBLE }
        findViewById<TextView>(R.id.playerMediaDetails).text = mimeLabel
        val favoriteButton = findViewById<Button>(R.id.playerFavoriteButton)
        val isFavorite = getSharedPreferences("sherif_library", MODE_PRIVATE)
            .getStringSet("favorites", emptySet()).orEmpty().contains(uri.toString())
        favoriteButton.text = if (isFavorite) "♥\nإعجاب" else "♡\nإعجاب"
        favoriteButton.setTextColor(Color.WHITE)
        favoriteButton.backgroundTintList = null
        favoriteButton.isSelected = isFavorite
        favoriteButton.textSize = 12f
        favoriteButton.isAllCaps = false
        updateFavoriteButton()
        val controller = player ?: return
        val path = (uri.lastPathSegment ?: uri.toString()).substringBefore('?').lowercase()
        val requestedKind = intent.getStringExtra(EXTRA_MIME_TYPE)
        val mime = when {
            requestedKind == "hls" || path.endsWith(".m3u8") -> MimeTypes.APPLICATION_M3U8
            requestedKind == "dash" || path.endsWith(".mpd") || intent.type == MimeTypes.APPLICATION_MPD -> MimeTypes.APPLICATION_MPD
            intent.type == MimeTypes.APPLICATION_M3U8 -> MimeTypes.APPLICATION_M3U8
            intent.type?.startsWith("audio/") == true -> intent.type
            intent.type?.startsWith("video/") == true -> intent.type
            else -> null
        }
        val item = MediaItem.Builder().setUri(uri).setMediaMetadata(MediaMetadata.Builder().setTitle(uri.lastPathSegment ?: "ChicoZaa").build()).apply { if (mime != null) setMimeType(mime) }.build()
        val preferences = getSharedPreferences("player_state", MODE_PRIVATE)
        val resumePosition = if (preferences.getBoolean("resume_enabled", true))
            preferences.getLong("position:$uri", 0L) else 0L
        controller.setMediaItem(item, resumePosition)
        controller.prepare()
        controller.playWhenReady = true
    }

    private fun setupButtons() {
        findViewById<Button>(R.id.qualityButton).setOnClickListener { showTracks(C.TRACK_TYPE_VIDEO, "جودة الفيديو") }
        findViewById<Button>(R.id.audioTrackButton).setOnClickListener { showTracks(C.TRACK_TYPE_AUDIO, "مسار الصوت") }
        findViewById<Button>(R.id.speedButton).setOnClickListener {
            val speeds = listOf(0.5f, 0.75f, 1f, 1.25f, 1.5f, 2f)
            currentSpeed = speeds[(speeds.indexOf(currentSpeed).coerceAtLeast(0) + 1) % speeds.size]
            player?.setPlaybackParameters(PlaybackParameters(currentSpeed))
            (it as Button).text = String.format(java.util.Locale.US, "%.2g×", currentSpeed)
        }
        findViewById<Button>(R.id.subtitleButton).setOnClickListener { subtitlePicker.launch(arrayOf("application/x-subrip", "text/vtt", "text/*")) }
        findViewById<Button>(R.id.subtitleSettingsButton).setOnClickListener { showPlaybackSettingsDialog() }
        findViewById<Button>(R.id.aspectButton).setOnClickListener {
            val modes = listOf(AspectRatioFrameLayout.RESIZE_MODE_FIT, AspectRatioFrameLayout.RESIZE_MODE_FILL, AspectRatioFrameLayout.RESIZE_MODE_ZOOM)
            val names = listOf("Fit", "Fill", "Zoom")
            aspectIndex = (aspectIndex + 1) % modes.size
            playerView.setResizeMode(modes[aspectIndex])
            (it as Button).text = "▣"
            show("نمط العرض: ${names[aspectIndex]}")
        }
        findViewById<Button>(R.id.lockButton).setOnClickListener { button ->
            locked = !locked
            controlsHandler.removeCallbacks(hideControlsTask)

            // While locked, hide every player control except this lock button.
            // The video-surface gesture listener already consumes all touches while locked.
            setOverlayVisibility(!locked)

            (button as Button).apply {
                text = if (locked) "🔒" else "🔓"
                contentDescription = if (locked) "فتح قفل لمس المشغل" else "قفل لمس المشغل"
                tooltipText = contentDescription
                isEnabled = true
                isClickable = true
            }

            if (!locked) {
                setOverlayVisibility(true)
                scheduleControlsHide()
            }
            show(if (locked) "تم قفل اللمس" else "تم فتح اللمس")
        }
        findViewById<Button>(R.id.fullscreenButton).setOnClickListener { toggleFullscreen() }
        findViewById<Button>(R.id.rotateButton).setOnClickListener {
            // A deliberate manual rotation takes priority until the next video is opened.
            automaticOrientationEnabled = false
            isLandscape = !isLandscape
            requestedOrientation = if (isLandscape) {
                ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE
            } else {
                ActivityInfo.SCREEN_ORIENTATION_PORTRAIT
            }
            show(if (isLandscape) "تدوير يدوي: أفقي" else "تدوير يدوي: طولي")
        }
        findViewById<Button>(R.id.pipButton).setOnClickListener { enterPip() }
        findViewById<Button>(R.id.rewindButton).setOnClickListener {
            player?.let { controller -> controller.seekTo((controller.currentPosition - 10_000L).coerceAtLeast(0L)); show("رجوع 10 ثوانٍ"); setPlayerControlsVisible(true) }
        }
        findViewById<Button>(R.id.forwardButton).setOnClickListener {
            player?.let { controller -> val end = controller.duration.takeIf { d -> d > 0L } ?: Long.MAX_VALUE; controller.seekTo((controller.currentPosition + 10_000L).coerceAtMost(end)); show("تقديم 10 ثوانٍ"); setPlayerControlsVisible(true) }
        }
        findViewById<Button>(R.id.brightnessButton).setOnClickListener { showBrightnessDialog() }
        findViewById<Button>(R.id.volumeButton).setOnClickListener { showVolumeDialog() }
        findViewById<Button>(R.id.muteButton).setOnClickListener { toggleMute(it as Button) }
        findViewById<Button>(R.id.mirrorButton).setOnClickListener {
            isMirrored = !isMirrored
            playerView.videoSurfaceView?.scaleX = if (isMirrored) -1f else 1f
            (it as Button).text = "⇄"
            show(if (isMirrored) "تم عكس الصورة" else "تم إلغاء عكس الصورة")
        }
        findViewById<Button>(R.id.screenshotButton).setOnClickListener { captureScreenshot(); scheduleControlsHide() }
        findViewById<Button>(R.id.nightButton).setOnClickListener { button ->
            nightMode = !nightMode
            nightOverlay.visibility = if (nightMode) View.VISIBLE else View.GONE
            (button as Button).text = if (nightMode) "☀" else "☾"
            show(if (nightMode) "تم تفعيل الوضع الليلي" else "تم إيقاف الوضع الليلي")
        }
        findViewById<Button>(R.id.moreButton).setOnClickListener { button ->
            toolsExpanded = !toolsExpanded
            val tools = findViewById<LinearLayout>(R.id.playerTools)
            // The original compact row keeps the first four tools visible and collapses the rest.
            for (i in 0 until tools.childCount - 1) {
                tools.getChildAt(i).visibility = if (toolsExpanded || i < 4) View.VISIBLE else View.GONE
            }
            (button as Button).text = if (toolsExpanded) "«" else "»"
            show(if (toolsExpanded) "عرض كل الأدوات" else "عرض الأدوات الأساسية")
        }
        findViewById<View>(R.id.playerBackButton).setOnClickListener { finish() }
        findViewById<View>(R.id.playerShareButton).setOnClickListener { shareCurrentVideo() }
        findViewById<View>(R.id.playerShareAction).setOnClickListener { shareCurrentVideo() }
        findViewById<View>(R.id.playerFavoriteButton).setOnClickListener { toggleCurrentFavorite(it as Button) }
        findViewById<View>(R.id.playerSaveButton).setOnClickListener { saveCurrentForLater() }
        findViewById<View>(R.id.playerDownloadButton).setOnClickListener { requestVideoCopy() }

        // Keep labels readable and restart the 10-second timeout whenever a control is touched.
        val tools = findViewById<LinearLayout>(R.id.playerTools)
        for (index in 0 until tools.childCount) {
            val item = tools.getChildAt(index)
            item.setOnTouchListener { _, event ->
                if (event.actionMasked == MotionEvent.ACTION_DOWN) scheduleControlsHide()
                false
            }
        }
        findViewById<View>(R.id.playerToolsContainer).setOnTouchListener { _, event ->
            if (event.actionMasked == MotionEvent.ACTION_DOWN) scheduleControlsHide()
            false
        }
    }

    private fun setOverlayVisibility(visible: Boolean) {
        controlsVisible = visible
        val normal = if (visible && !locked) View.VISIBLE else View.GONE
        findViewById<View>(R.id.playerTopBar).visibility = normal
        findViewById<View>(R.id.playerSettingsOverlay).visibility = normal
        findViewById<View>(R.id.centerPlaybackControls).visibility = normal
        findViewById<View>(R.id.progressControls).visibility = normal
        findViewById<View>(R.id.bottomRightControls).visibility = if (visible || locked) View.VISIBLE else View.GONE
        findViewById<View>(R.id.aspectButton).visibility = if (locked) View.GONE else View.VISIBLE
        findViewById<View>(R.id.playerDim).visibility = if (visible && !locked) View.VISIBLE else View.GONE
    }

    private fun setupReferenceControls() {
        listOf(R.id.rewindButton, R.id.forwardButton, R.id.centerPlayButton).forEach { controlId ->
            findViewById<View>(controlId).setOnTouchListener { view, event ->
                when (event.actionMasked) {
                    MotionEvent.ACTION_DOWN -> { view.animate().scaleX(0.93f).scaleY(0.93f).setDuration(70L).start(); scheduleControlsHide() }
                    MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> view.animate().scaleX(1f).scaleY(1f).setDuration(110L).start()
                }
                false
            }
        }
        findViewById<Button>(R.id.centerPlayButton).setOnClickListener { button ->
            player?.let { controller ->
                if (controller.isPlaying) {
                    controller.pause()
                    (button as Button).text = "▶"
                    show("إيقاف مؤقت")
                } else {
                    controller.play()
                    (button as Button).text = "Ⅱ"
                    show("استئناف التشغيل")
                }
            }
            button.animate().scaleX(0.94f).scaleY(0.94f).setDuration(75L).withEndAction {
                button.animate().scaleX(1f).scaleY(1f).setDuration(110L).start()
            }.start()
            setPlayerControlsVisible(true)
        }
        findViewById<SeekBar>(R.id.playerProgress).setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
            override fun onProgressChanged(bar: SeekBar?, value: Int, fromUser: Boolean) {
                if (fromUser) {
                    val duration = player?.duration ?: 0L
                    if (duration > 0L) findViewById<TextView>(R.id.currentTimeText).text = format(duration * value / 1000L)
                }
            }
            override fun onStartTrackingTouch(bar: SeekBar?) { controlsHandler.removeCallbacks(hideControlsTask) }
            override fun onStopTrackingTouch(bar: SeekBar?) {
                val duration = player?.duration ?: 0L
                if (duration > 0L) player?.seekTo(duration * (bar?.progress ?: 0) / 1000L)
                scheduleControlsHide()
            }
        })
    }

    private fun applyReferenceScaling() {
        val root = findViewById<View>(R.id.playerRoot)
        ViewCompat.setOnApplyWindowInsetsListener(root) { view, insets ->
            val safe = insets.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout())
            val density = resources.displayMetrics.density
            val safeWidthDp = (view.width - safe.left - safe.right).coerceAtLeast(1) / density
            val safeHeightDp = (view.height - safe.top - safe.bottom).coerceAtLeast(1) / density
            val scale = min(safeWidthDp / 800f, safeHeightDp / 360f).coerceIn(0.5f, 1.25f)
            val top = findViewById<View>(R.id.playerTopBar)
            val tools = findViewById<View>(R.id.playerSettingsOverlay)
            val center = findViewById<View>(R.id.centerPlaybackControls)
            val progress = findViewById<View>(R.id.progressControls)
            val bottom = findViewById<View>(R.id.bottomRightControls)
            listOf(top, tools, center, progress, bottom).forEach { it.scaleX = scale; it.scaleY = scale }
            top.pivotX = 0f; top.pivotY = 0f
            tools.pivotX = 0f; tools.pivotY = 0f
            center.pivotX = center.width / 2f; center.pivotY = center.height / 2f
            progress.pivotX = progress.width / 2f; progress.pivotY = progress.height.toFloat()
            bottom.pivotX = bottom.width.toFloat(); bottom.pivotY = bottom.height.toFloat()
            top.translationX = safe.left.toFloat(); tools.translationX = safe.left.toFloat()
            top.translationY = safe.top.toFloat(); tools.translationY = safe.top.toFloat()
            progress.translationX = safe.left.toFloat(); progress.translationY = -safe.bottom.toFloat()
            bottom.translationX = -safe.right.toFloat(); bottom.translationY = -safe.bottom.toFloat()
            insets
        }
        ViewCompat.requestApplyInsets(root)
    }

    private fun showPlaybackSettingsDialog() {
        val options = arrayOf("مسار الصوت", "الترجمة", "تكرار الفيديو", "إعدادات الترجمة")
        AlertDialog.Builder(this).setTitle("إعدادات المشاهدة").setItems(options) { _, which ->
            when (which) {
                0 -> showTracks(C.TRACK_TYPE_AUDIO, "مسار الصوت")
                1 -> {
                    val choices = arrayOf("اختيار ملف ترجمة SRT/VTT", "إيقاف الترجمة", "مسارات الترجمة المدمجة")
                    AlertDialog.Builder(this).setTitle("الترجمة").setItems(choices) { _, choice ->
                        when (choice) {
                            0 -> subtitlePicker.launch(arrayOf("application/x-subrip", "text/vtt", "text/*"))
                            1 -> {
                                selectedSubtitleUri = null
                                val params = player?.trackSelectionParameters?.buildUpon()
                                params?.setTrackTypeDisabled(C.TRACK_TYPE_TEXT, true)
                                if (params != null) player?.trackSelectionParameters = params.build()
                                show("تم إيقاف الترجمة")
                            }
                            2 -> showTracks(C.TRACK_TYPE_TEXT, "الترجمة المدمجة")
                        }
                    }.setNegativeButton("إلغاء", null).show()
                }
                2 -> {
                    repeatMode = when (repeatMode) {
                        Player.REPEAT_MODE_OFF -> Player.REPEAT_MODE_ONE
                        Player.REPEAT_MODE_ONE -> Player.REPEAT_MODE_ALL
                        else -> Player.REPEAT_MODE_OFF
                    }
                    player?.repeatMode = repeatMode
                    show(when (repeatMode) {
                        Player.REPEAT_MODE_ONE -> "تكرار الفيديو الحالي"
                        Player.REPEAT_MODE_ALL -> "تكرار قائمة التشغيل"
                        else -> "تم إيقاف التكرار"
                    })
                }
                3 -> showSubtitleSettings()
            }
        }.setNegativeButton("إغلاق", null).show()
    }

    private fun updateFavoriteButton() {
        val button = findViewById<Button>(R.id.playerFavoriteButton)
        val uri = currentUri
        val saved = uri != null && getSharedPreferences("sherif_library", MODE_PRIVATE)
            .getStringSet("favorites", emptySet())?.contains(uri.toString()) == true
        button.text = if (saved) "♥\nإعجاب" else "♡\nإعجاب"
        button.setBackgroundResource(if (saved) R.drawable.bg_category_selected else R.drawable.bg_category_normal)
        button.setTextColor(Color.WHITE)
        button.textSize = 12f
        button.isAllCaps = false
    }

    private fun setPlayerControlsVisible(visible: Boolean) {
        if (visible) {
            setOverlayVisibility(true)
            playerView.showController()
            scheduleControlsHide()
        } else {
            setOverlayVisibility(false)
            playerView.hideController()
        }
    }

    private fun scheduleControlsHide() {
        controlsHandler.removeCallbacks(hideControlsTask)
        if (player?.isPlaying == true && !locked) controlsHandler.postDelayed(hideControlsTask, 3_000L)
    }

    private fun showBrightnessDialog() {
        val panel = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(28, 16, 28, 8) }
        val label = TextView(this).apply { text = "مستوى السطوع: $brightnessLevel%"; textSize = 16f }
        val seek = SeekBar(this).apply { max = 100; progress = brightnessLevel }
        seek.setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
            override fun onProgressChanged(bar: SeekBar?, value: Int, fromUser: Boolean) {
                brightnessLevel = value.coerceAtLeast(1)
                label.text = "مستوى السطوع: $brightnessLevel%"
                window.attributes = window.attributes.apply { screenBrightness = brightnessLevel / 100f }
            }
            override fun onStartTrackingTouch(bar: SeekBar?) = Unit
            override fun onStopTrackingTouch(bar: SeekBar?) = Unit
        })
        panel.addView(label); panel.addView(seek)
        AlertDialog.Builder(this).setTitle("السطوع").setView(panel).setPositiveButton("تم", null)
            .setNeutralButton("سطوع الجهاز") { _, _ ->
                window.attributes = window.attributes.apply { screenBrightness = WindowManager.LayoutParams.BRIGHTNESS_OVERRIDE_NONE }
                brightnessLevel = 50
            }.show()
    }

    private fun showVolumeDialog() {
        val max = audioManager.getStreamMaxVolume(AudioManager.STREAM_MUSIC).coerceAtLeast(1)
        val panel = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(28, 16, 28, 8) }
        val label = TextView(this).apply { text = "مستوى الصوت"; textSize = 16f }
        val seek = SeekBar(this).apply {
            this.max = max
            progress = audioManager.getStreamVolume(AudioManager.STREAM_MUSIC)
        }
        seek.setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
            override fun onProgressChanged(bar: SeekBar?, value: Int, fromUser: Boolean) {
                audioManager.setStreamVolume(AudioManager.STREAM_MUSIC, value, 0)
                isMuted = value == 0
                findViewById<Button>(R.id.muteButton).text = if (isMuted) "×" else "◖))"
                label.text = "مستوى الصوت: ${value * 100 / max}%"
            }
            override fun onStartTrackingTouch(bar: SeekBar?) = Unit
            override fun onStopTrackingTouch(bar: SeekBar?) = Unit
        })
        panel.addView(label); panel.addView(seek)
        AlertDialog.Builder(this).setTitle("الصوت").setView(panel).setPositiveButton("تم", null).show()
    }

    private fun toggleMute(button: Button) {
        val current = audioManager.getStreamVolume(AudioManager.STREAM_MUSIC)
        if (!isMuted) {
            previousVolume = current.coerceAtLeast(1)
            audioManager.setStreamVolume(AudioManager.STREAM_MUSIC, 0, 0)
            isMuted = true
        } else {
            val max = audioManager.getStreamMaxVolume(AudioManager.STREAM_MUSIC)
            audioManager.setStreamVolume(AudioManager.STREAM_MUSIC, previousVolume.takeIf { it > 0 } ?: (max / 2).coerceAtLeast(1), 0)
            isMuted = false
        }
        button.text = if (isMuted) "×" else "◖))"
        show(if (isMuted) "تم كتم الصوت" else "تم تشغيل الصوت")
    }

    private fun captureScreenshot() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) {
            show("التقاط الشاشة يحتاج Android 8 أو أحدث")
            return
        }
        val bitmap = Bitmap.createBitmap(playerView.width.coerceAtLeast(1), playerView.height.coerceAtLeast(1), Bitmap.Config.ARGB_8888)
        val location = IntArray(2)
        playerView.getLocationInWindow(location)
        val rect = Rect(location[0], location[1], location[0] + playerView.width, location[1] + playerView.height)
        PixelCopy.request(window, rect, bitmap, { result ->
            if (result != PixelCopy.SUCCESS) {
                bitmap.recycle()
                show("تعذر التقاط صورة الفيديو")
                return@request
            }
            try {
                val values = ContentValues().apply {
                    put(MediaStore.Images.Media.DISPLAY_NAME, "SHERIF_PLAYER_${System.currentTimeMillis()}.png")
                    put(MediaStore.Images.Media.MIME_TYPE, "image/png")
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                        put(MediaStore.Images.Media.RELATIVE_PATH, "Pictures/ChicoZaa")
                        put(MediaStore.Images.Media.IS_PENDING, 1)
                    }
                }
                val uri = contentResolver.insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, values)
                    ?: throw IllegalStateException("تعذر إنشاء ملف الصورة")
                contentResolver.openOutputStream(uri)?.use { output ->
                    if (!bitmap.compress(Bitmap.CompressFormat.PNG, 100, output)) throw IllegalStateException("تعذر حفظ الصورة")
                } ?: throw IllegalStateException("تعذر فتح ملف الصورة")
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                    val done = ContentValues().apply { put(MediaStore.Images.Media.IS_PENDING, 0) }
                    contentResolver.update(uri, done, null, null)
                }
                show("تم حفظ الصورة في Pictures/ChicoZaa")
            } catch (error: Exception) {
                ChicoZaaDiagnostics.log(this, "MEDIA_SESSION_CONNECT_ERROR", "Could not connect MediaController", error)
                show("فشل حفظ الصورة: ${error.localizedMessage ?: "خطأ"}")
            } finally {
                bitmap.recycle()
            }
        }, Handler(Looper.getMainLooper()))
    }

    private fun savePlaybackPosition() {
        val controller = player ?: return
        val preferences = getSharedPreferences("player_state", MODE_PRIVATE)
        if (!preferences.getBoolean("resume_enabled", true)) return
        val uri = controller.currentMediaItem?.localConfiguration?.uri?.toString() ?: return
        val duration = controller.duration
        val position = if (duration > 0L && duration - controller.currentPosition < 1_500L) 0L else controller.currentPosition.coerceAtLeast(0L)
        getSharedPreferences("player_state", MODE_PRIVATE).edit().putLong("position:$uri", position).apply()
    }

    private fun setupGestures() {
        val surface = playerView.videoSurfaceView ?: return
        surface.setOnTouchListener { view, event ->
            when (event.actionMasked) {
                MotionEvent.ACTION_DOWN -> {
                    if (locked) return@setOnTouchListener true
                    gestureStartX = event.x
                    gestureStartY = event.y
                    gestureStartPosition = player?.currentPosition ?: 0L
                    gestureStartVolume = audioManager.getStreamVolume(AudioManager.STREAM_MUSIC)
                    gestureStartBrightness = brightnessLevel
                    gestureMode = 0
                    gestureMoved = false
                    gestureLongPressed = false
                    longPressTask = Runnable {
                        if (!gestureMoved && !locked) {
                            gestureLongPressed = true
                            player?.setPlaybackParameters(PlaybackParameters(2f))
                            show("تشغيل سريع 2x")
                        }
                    }.also { gestureHandler.postDelayed(it, 600L) }
                    true
                }
                MotionEvent.ACTION_MOVE -> {
                    if (locked) return@setOnTouchListener true
                    val dx = event.x - gestureStartX
                    val dy = event.y - gestureStartY
                    if (gestureMode == 0 && maxOf(kotlin.math.abs(dx), kotlin.math.abs(dy)) > 18f) {
                        gestureMode = if (kotlin.math.abs(dx) > kotlin.math.abs(dy)) 1 else if (gestureStartX > view.width / 2f) 2 else 3
                        gestureMoved = true
                        longPressTask?.let(gestureHandler::removeCallbacks)
                    }
                    when (gestureMode) {
                        1 -> {
                            val duration = player?.duration ?: 0L
                            val target = (gestureStartPosition + (dx / view.width.coerceAtLeast(1) * 90_000f).toLong()).coerceAtLeast(0L)
                            player?.seekTo(if (duration > 0L) target.coerceAtMost(duration) else target)
                            show("الموضع ${format(player?.currentPosition ?: 0L)}")
                        }
                        2 -> {
                            val max = audioManager.getStreamMaxVolume(AudioManager.STREAM_MUSIC).coerceAtLeast(1)
                            val value = (gestureStartVolume - dy / view.height.coerceAtLeast(1) * max).toInt().coerceIn(0, max)
                            audioManager.setStreamVolume(AudioManager.STREAM_MUSIC, value, 0)
                            isMuted = value == 0
                            show("الصوت ${value * 100 / max}%")
                        }
                        3 -> {
                            brightnessLevel = (gestureStartBrightness - dy / view.height.coerceAtLeast(1) * 100).toInt().coerceIn(5, 100)
                            window.attributes = window.attributes.apply { screenBrightness = brightnessLevel / 100f }
                            show("السطوع $brightnessLevel%")
                        }
                    }
                    true
                }
                MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                    longPressTask?.let(gestureHandler::removeCallbacks)
                    longPressTask = null
                    if (gestureLongPressed) {
                        player?.setPlaybackParameters(PlaybackParameters(currentSpeed))
                    } else if (!gestureMoved && !locked && event.actionMasked == MotionEvent.ACTION_UP) {
                        val now = android.os.SystemClock.elapsedRealtime()
                        if (now - lastGestureTap < 300L) {
                            val forward = event.x > view.width / 2f
                            val current = player?.currentPosition ?: 0L
                            val duration = player?.duration ?: 0L
                            val target = (current + if (forward) 10_000L else -10_000L).coerceAtLeast(0L)
                            player?.seekTo(if (duration > 0L) target.coerceAtMost(duration) else target)
                            show(if (forward) "+10 ثوانٍ" else "-10 ثوانٍ")
                            lastGestureTap = 0L
                        } else {
                            lastGestureTap = now
                            setPlayerControlsVisible(!controlsVisible)
                            if (controlsVisible) scheduleControlsHide()
                        }
                    }
                    gestureMode = 0
                    true
                }
                else -> true
            }
        }
    }

    private fun updateTrackButtons(tracks: Tracks) {
        val hasVideo = tracks.groups.any { it.type == C.TRACK_TYPE_VIDEO && it.isSupported }
        val hasAudio = tracks.groups.any { it.type == C.TRACK_TYPE_AUDIO && it.isSupported }
        findViewById<Button>(R.id.qualityButton).isEnabled = hasVideo
        findViewById<Button>(R.id.audioTrackButton).isEnabled = hasAudio
    }

    private fun showTracks(trackType: Int, title: String) {
        val controller = player ?: return
        val groups = controller.currentTracks.groups.filter { it.type == trackType && it.isSupported }
        if (groups.isEmpty()) {
            show(if (trackType == C.TRACK_TYPE_VIDEO) "لا توجد جودات أو مسارات فيديو بديلة متاحة لهذا المصدر" else "لا توجد مسارات صوت إضافية متاحة")
            return
        }
        val choices = mutableListOf<TrackChoice>()
        if (trackType == C.TRACK_TYPE_VIDEO) choices += TrackChoice("تلقائي (اختيار الجودة بواسطة المصدر)", null, null)
        groups.forEach { group ->
            for (index in 0 until group.length) {
                if (!group.isTrackSupported(index)) continue
                val format = group.getTrackFormat(index)
                val label = if (trackType == C.TRACK_TYPE_VIDEO) {
                    val resolution = if (format.height > 0) "${format.height}p" else "دقة غير محددة"
                    val fps = if (format.frameRate > 0) " • ${format.frameRate.toInt()} إطار/ث" else ""
                    val bitrate = if (format.bitrate > 0) " • ${format.bitrate / 1000} kbps" else ""
                    "$resolution$fps$bitrate"
                } else {
                    val language = format.language?.takeIf { it.isNotBlank() } ?: "لغة غير محددة"
                    val channels = if (format.channelCount > 0) " • ${format.channelCount} قناة" else ""
                    "$language$channels"
                }
                choices += TrackChoice(label, group, index)
            }
        }
        if (choices.isEmpty()) {
            show("لم يعثر المشغل على مسارات مدعومة لهذا النوع")
            return
        }
        val labels = choices.map { it.label }.toTypedArray()
        AlertDialog.Builder(this).setTitle(title).setItems(labels) { _, which ->
            val choice = choices[which]
            val builder = controller.trackSelectionParameters.buildUpon()
            if (choice.group == null) {
                builder.clearOverridesOfType(trackType)
            } else {
                val override = TrackSelectionOverride(choice.group.mediaTrackGroup, listOf(choice.trackIndex!!))
                builder.clearOverridesOfType(trackType).addOverride(override)
            }
            controller.trackSelectionParameters = builder.build()
        }.setNegativeButton("إلغاء", null).show()
    }

    private data class TrackChoice(val label: String, val group: Tracks.Group?, val trackIndex: Int?)

    private fun addSubtitle(uri: Uri) {
        val name = uri.lastPathSegment.orEmpty().substringBefore('?')
        val ext = name.substringAfterLast('.', "").lowercase()
        if (ext == "ass" || ext == "ssa") {
            show("ASS/SSA غير مدعومين مباشرةً. حوّل الملف إلى SRT أو VTT؛ وقد تفقد الأنماط والخطوط والتموضع والرسوم المتحركة.")
            return
        }
        val mime = when (ext) {
            "srt" -> MimeTypes.APPLICATION_SUBRIP
            "vtt" -> MimeTypes.TEXT_VTT
            else -> {
                show("صيغة الترجمة غير معروفة. اختر SRT أو VTT.")
                return
            }
        }
        if (player?.currentMediaItem == null) { show("شغّل فيديو أولًا ثم أضف الترجمة"); return }
        try { contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION) } catch (_: Exception) { }
        selectedSubtitleUri = uri
        selectedSubtitleMime = mime
        subtitleOffsetMs = 0L
        applyExternalSubtitle()
        show("تم تحميل الترجمة الخارجية")
    }

    private fun applyExternalSubtitle() {
        val original = selectedSubtitleUri ?: return
        val mime = selectedSubtitleMime ?: return
        val controller = player ?: return
        val current = controller.currentMediaItem ?: return
        try {
            val raw = contentResolver.openInputStream(original)?.bufferedReader(Charsets.UTF_8)?.use { it.readText() }
                ?: throw IllegalStateException("تعذر قراءة ملف الترجمة")
            val adjusted = shiftSubtitleTimestamps(raw, subtitleOffsetMs)
            val suffix = if (mime == MimeTypes.APPLICATION_SUBRIP) ".srt" else ".vtt"
            val output = File(cacheDir, "external_subtitle_${System.currentTimeMillis()}$suffix")
            output.writeText(adjusted, Charsets.UTF_8)
            val subtitle = MediaItem.SubtitleConfiguration.Builder(Uri.fromFile(output))
                .setMimeType(mime).setLanguage("und").setSelectionFlags(C.SELECTION_FLAG_DEFAULT).build()
            val position = controller.currentPosition
            val wasPlaying = controller.isPlaying
            controller.setMediaItem(current.buildUpon().setSubtitleConfigurations(listOf(subtitle)).build(), position)
            controller.prepare()
            controller.playWhenReady = wasPlaying
            applySubtitleStyle()
        } catch (e: Exception) { show("تعذر تحميل الترجمة: ${e.localizedMessage ?: "خطأ في قراءة الملف"}") }
    }

    private fun shiftSubtitleTimestamps(source: String, offsetMs: Long): String {
        if (offsetMs == 0L) return source
        val timestamp = Regex("""(?:(\d{2,}):)?(\d{2}):(\d{2})([,.])(\d{3})""")
        return timestamp.replace(source) { match ->
            val p = match.groupValues
            val hours = p[1].takeIf { it.isNotEmpty() }?.toLong() ?: 0L
            val minutes = p[2].toLong()
            val seconds = p[3].toLong()
            val total = ((hours*3600 + minutes*60 + seconds)*1000L + p[5].toLong() + offsetMs).coerceAtLeast(0L)
            val hh = total / 3_600_000
            val mm = (total / 60_000) % 60
            val ss = (total / 1_000) % 60
            val ms = total % 1_000
            if (p[1].isNotEmpty()) "%02d:%02d:%02d%s%03d".format(hh,mm,ss,p[4],ms)
            else "%02d:%02d%s%03d".format((total/60_000),ss,p[4],ms)
        }
    }

    private fun applySubtitleStyle() {
        val subtitleView = playerView.subtitleView ?: return
        subtitleView.setApplyEmbeddedStyles(false)
        subtitleView.setApplyEmbeddedFontSizes(false)
        subtitleView.setStyle(CaptionStyleCompat(subtitleColor, Color.TRANSPARENT, Color.TRANSPARENT, CaptionStyleCompat.EDGE_TYPE_OUTLINE, Color.BLACK, null))
        subtitleView.setFractionalTextSize(subtitleSize)
    }

    private fun showSubtitleSettings() {
        val panel = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(24, 12, 24, 4) }
        val preferences = getSharedPreferences("player_state", MODE_PRIVATE)
        val resumeSwitch = androidx.appcompat.widget.SwitchCompat(this).apply {
            text = "استكمال المشاهدة"
            textSize = 15f
            isChecked = preferences.getBoolean("resume_enabled", true)
            setOnCheckedChangeListener { _, enabled ->
                preferences.edit().putBoolean("resume_enabled", enabled).apply()
                if (!enabled) player?.currentMediaItem?.localConfiguration?.uri?.toString()?.let { uri ->
                    preferences.edit().remove("position:$uri").apply()
                }
                show(if (enabled) "تم تفعيل استكمال المشاهدة" else "تم إيقاف استكمال المشاهدة")
            }
        }
        val sizeLabel = TextView(this).apply { text = "حجم الترجمة"; textSize = 16f }
        val sizeSeek = SeekBar(this).apply { max = 100; progress = ((subtitleSize-0.03f)/0.07f*100).toInt().coerceIn(0,100) }
        val colorLabel = TextView(this).apply { text = "لون النص"; textSize = 16f; setPadding(0,16,0,4) }
        val colorRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER }
        listOf("أبيض" to Color.WHITE,"أصفر" to Color.YELLOW,"سماوي" to Color.CYAN,"أخضر" to Color.GREEN).forEach { (label,color) ->
            colorRow.addView(Button(this).apply { text=label; setTextColor(color); setOnClickListener { subtitleColor=color; applySubtitleStyle() } })
        }
        val offsetLabel = TextView(this).apply { text="توقيت الترجمة: ${subtitleOffsetMs} ms"; textSize=15f; setPadding(0,18,0,6) }
        val offsetRow = LinearLayout(this).apply { orientation=LinearLayout.HORIZONTAL; gravity=Gravity.CENTER }
        val minus=Button(this).apply { text="− 100 ms" }; val plus=Button(this).apply { text="+ 100 ms" }
        offsetRow.addView(minus,LinearLayout.LayoutParams(0,-2,1f)); offsetRow.addView(plus,LinearLayout.LayoutParams(0,-2,1f))
        minus.setOnClickListener { subtitleOffsetMs=(subtitleOffsetMs-100).coerceAtLeast(-10_000); offsetLabel.text="توقيت الترجمة: ${subtitleOffsetMs} ms"; applyExternalSubtitle() }
        plus.setOnClickListener { subtitleOffsetMs=(subtitleOffsetMs+100).coerceAtMost(10_000); offsetLabel.text="توقيت الترجمة: ${subtitleOffsetMs} ms"; applyExternalSubtitle() }
        sizeSeek.setOnSeekBarChangeListener(object: SeekBar.OnSeekBarChangeListener {
            override fun onProgressChanged(seekBar: SeekBar?,progress:Int,fromUser:Boolean) { subtitleSize=0.03f+(progress/100f*0.07f); applySubtitleStyle() }
            override fun onStartTrackingTouch(seekBar: SeekBar?) = Unit
            override fun onStopTrackingTouch(seekBar: SeekBar?) = Unit
        })
        panel.addView(resumeSwitch)
        panel.addView(sizeLabel); panel.addView(sizeSeek); panel.addView(colorLabel); panel.addView(colorRow); panel.addView(offsetLabel); panel.addView(offsetRow)
        AlertDialog.Builder(this).setTitle("إعدادات الترجمة").setView(panel).setPositiveButton("تم",null)
            .setNeutralButton("إعادة ضبط") { _,_ -> subtitleSize=0.055f; subtitleColor=Color.WHITE; subtitleOffsetMs=0L; applySubtitleStyle(); applyExternalSubtitle() }.show()
    }

    private fun shareCurrentVideo() {
        val uri = currentUri ?: return
        val send = Intent(Intent.ACTION_SEND).apply {
            type = contentResolver.getType(uri) ?: "video/*"
            putExtra(Intent.EXTRA_STREAM, uri)
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        }
        startActivity(Intent.createChooser(send, "مشاركة الفيديو"))
    }

    private fun toggleCurrentFavorite(button: Button) {
        val uri = currentUri ?: return
        val prefs = getSharedPreferences("sherif_library", MODE_PRIVATE)
        val values = prefs.getStringSet("favorites", emptySet())?.toMutableSet() ?: mutableSetOf()
        val key = uri.toString()
        val added = if (values.remove(key)) false else { values.add(key); true }
        prefs.edit().putStringSet("favorites", values.toSet()).apply()
        updateFavoriteButton()
        show(if (added) "أضيف إلى المفضلة" else "أزيل من المفضلة")
    }

    private fun saveCurrentForLater() {
        val uri = currentUri ?: return
        val prefs = getSharedPreferences("sherif_library", MODE_PRIVATE)
        val values = prefs.getStringSet("watch_later", emptySet())?.toMutableSet() ?: mutableSetOf()
        values.add(uri.toString())
        prefs.edit().putStringSet("watch_later", values).apply()
        show("تم الحفظ في المشاهدة لاحقًا")
    }

    private fun requestVideoCopy() {
        val uri = currentUri ?: return
        val create = Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = contentResolver.getType(uri) ?: "video/mp4"
            putExtra(Intent.EXTRA_TITLE, uri.lastPathSegment?.substringAfterLast('/') ?: "video.mp4")
        }
        startActivityForResult(create, 7401)
    }

    @Deprecated("Use the Activity Result API")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != 7401 || resultCode != RESULT_OK) return
        val source = currentUri ?: return
        val target = data?.data ?: return
        Thread {
            try {
                contentResolver.openInputStream(source)?.use { input ->
                    contentResolver.openOutputStream(target, "w")?.use { output -> input.copyTo(output) }
                        ?: throw IllegalStateException("تعذر فتح ملف الحفظ")
                } ?: throw IllegalStateException("تعذر قراءة الفيديو")
                runOnUiThread { show("تم حفظ نسخة من الفيديو") }
            } catch (error: Exception) {
                runOnUiThread { show("تعذر حفظ نسخة الفيديو") }
            }
        }.start()
    }
    private fun applyAutomaticVideoOrientation(videoSize: androidx.media3.common.VideoSize) {
        // Account for anamorphic pixels and encoded rotation metadata before choosing orientation.
        var ratio = (videoSize.width.toFloat() * videoSize.pixelWidthHeightRatio) /
            videoSize.height.toFloat()
        if (videoSize.unappliedRotationDegrees == 90 || videoSize.unappliedRotationDegrees == 270) {
            ratio = 1f / ratio
        }
        requestedOrientation = when {
            ratio < 0.98f -> ActivityInfo.SCREEN_ORIENTATION_PORTRAIT
            ratio > 1.02f -> ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE
            else -> originalRequestedOrientation
        }
        playerView.setResizeMode(AspectRatioFrameLayout.RESIZE_MODE_FIT)
    }

    private fun toggleFullscreen() {
        isFullscreen = !isFullscreen
        val videoFrame = findViewById<View>(R.id.videoFrame)
        val frameParams = videoFrame.layoutParams
        val playerParams = playerView.layoutParams
        val details = findViewById<View>(R.id.playerDetailsScroll)
        if (isFullscreen) {
            window.setFlags(WindowManager.LayoutParams.FLAG_FULLSCREEN, WindowManager.LayoutParams.FLAG_FULLSCREEN)
            window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or View.SYSTEM_UI_FLAG_FULLSCREEN or View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
            findViewById<View>(R.id.playerTopBar).visibility = View.GONE
            // Settings remain a floating layer over the video; they must not resize or push it.
            findViewById<View>(R.id.fullscreenExitButton).visibility = View.VISIBLE
            details.visibility = View.GONE
            frameParams.height = ViewGroup.LayoutParams.MATCH_PARENT
            playerParams.height = ViewGroup.LayoutParams.MATCH_PARENT
        } else {
            window.clearFlags(WindowManager.LayoutParams.FLAG_FULLSCREEN)
            window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_VISIBLE
            findViewById<View>(R.id.playerTopBar).visibility = View.VISIBLE
            findViewById<View>(R.id.playerSettingsOverlay).visibility = View.VISIBLE
            findViewById<View>(R.id.fullscreenExitButton).visibility = View.GONE
            details.visibility = View.VISIBLE
            frameParams.height = (230 * resources.displayMetrics.density).toInt()
            playerParams.height = ViewGroup.LayoutParams.MATCH_PARENT
        }
        videoFrame.layoutParams = frameParams
        playerView.layoutParams = playerParams
        show(if (isFullscreen) "تم تفعيل ملء الشاشة" else "تم إظهار تفاصيل الفيديو")
    }

    private fun enterPip() {
        if (Build.VERSION.SDK_INT < 26 ||
            !packageManager.hasSystemFeature(PackageManager.FEATURE_PICTURE_IN_PICTURE)) {
            show("ميزة صورة داخل صورة غير مدعومة على هذا الجهاز")
            return
        }
        if (currentUri == null || player == null) {
            show("افتح فيديو أولاً ثم اضغط زر النافذة العائمة")
            return
        }
        try {
            val videoFrame = findViewById<View>(R.id.videoFrame)
            val sourceRect = Rect()
            videoFrame.getGlobalVisibleRect(sourceRect)
            val width = videoFrame.width.coerceAtLeast(16)
            val height = videoFrame.height.coerceAtLeast(9)
            val ratio = (width.toFloat() / height.toFloat()).coerceIn(0.42f, 2.39f)
            val builder = PictureInPictureParams.Builder()
                .setAspectRatio(Rational((ratio * 1000).toInt(), 1000))
                .setSourceRectHint(sourceRect)
            if (Build.VERSION.SDK_INT >= 31) builder.setAutoEnterEnabled(false)
            val entered = enterPictureInPictureMode(builder.build())
            if (!entered) show("تعذر فتح النافذة العائمة. تأكد من تفعيل صورة داخل صورة للتطبيق من إعدادات الهاتف.")
        } catch (error: Exception) {
            show("تعذر فتح النافذة العائمة: ${error.localizedMessage ?: "خطأ غير معروف"}")
        }
    }

    @Suppress("DEPRECATION")
    override fun onPictureInPictureModeChanged(
        isInPictureInPictureMode: Boolean,
        newConfig: Configuration
    ) {
        super.onPictureInPictureModeChanged(isInPictureInPictureMode, newConfig)
        val videoFrame = findViewById<View>(R.id.videoFrame)
        val playerDetails = findViewById<View>(R.id.playerDetailsScroll)
        val topBar = findViewById<View>(R.id.playerTopBar)
        val settingsTitle = findViewById<View>(R.id.playerSettingsTitle)
        val settingsOverlay = findViewById<View>(R.id.playerSettingsOverlay)
        val tools = findViewById<View>(R.id.playerToolsContainer)
        val exitFullscreen = findViewById<View>(R.id.fullscreenExitButton)
        if (isInPictureInPictureMode) {
            topBar.visibility = View.GONE
            settingsTitle.visibility = View.GONE
            settingsOverlay.visibility = View.GONE
            tools.visibility = View.GONE
            playerDetails.visibility = View.GONE
            exitFullscreen.visibility = View.GONE
            videoFrame.layoutParams = videoFrame.layoutParams.apply {
                width = ViewGroup.LayoutParams.MATCH_PARENT
                height = ViewGroup.LayoutParams.MATCH_PARENT
            }
            playerView.layoutParams = playerView.layoutParams.apply {
                width = ViewGroup.LayoutParams.MATCH_PARENT
                height = ViewGroup.LayoutParams.MATCH_PARENT
            }
            playerView.useController = false
        } else {
            window.clearFlags(WindowManager.LayoutParams.FLAG_FULLSCREEN)
            window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_VISIBLE
            isFullscreen = false
            requestedOrientation = originalRequestedOrientation
            topBar.visibility = View.VISIBLE
            settingsTitle.visibility = View.VISIBLE
            settingsOverlay.visibility = View.VISIBLE
            tools.visibility = View.VISIBLE
            playerDetails.visibility = View.VISIBLE
            exitFullscreen.visibility = View.GONE
            videoFrame.layoutParams = videoFrame.layoutParams.apply {
                width = ViewGroup.LayoutParams.MATCH_PARENT
                height = (230 * resources.displayMetrics.density).toInt()
            }
            playerView.layoutParams = playerView.layoutParams.apply {
                width = ViewGroup.LayoutParams.MATCH_PARENT
                height = ViewGroup.LayoutParams.MATCH_PARENT
            }
            playerView.useController = true
            if (player?.isPlaying == true) scheduleControlsHide()
        }
    }


    private fun show(message: String) {
        feedback.text = message
        feedback.visibility = View.VISIBLE
        feedback.removeCallbacks(hideFeedback)
        feedback.postDelayed(hideFeedback, 1600)
    }

    private val hideFeedback = Runnable { feedback.visibility = View.GONE }
    private fun format(ms: Long) = "%02d:%02d".format(ms / 60000, (ms / 1000) % 60)

    @Deprecated("Deprecated in Android API; use the system back dispatcher in newer screens")
    override fun onBackPressed() {
        if (isFullscreen) toggleFullscreen() else super.onBackPressed()
    }
    override fun onUserLeaveHint() {
        // Do not pause here: Android calls this during PiP transitions as well.
        // Playback remains owned by PlaybackService while the activity enters PiP.
        savePlaybackPosition()
        super.onUserLeaveHint()
    }

    override fun onPause() {
        // Keep playback alive when Android places this activity in the supported PiP window.
        if (Build.VERSION.SDK_INT < 26 || !isInPictureInPictureMode) player?.pause()
        savePlaybackPosition()
        super.onPause()
    }

    override fun onDestroy() {
        savePlaybackPosition()
        controlsHandler.removeCallbacks(hideControlsTask)
        controlsHandler.removeCallbacks(progressUpdateTask)
        playerView.player = null
        controllerFuture?.let { MediaController.releaseFuture(it) }
        controllerFuture = null
        player = null
        requestedOrientation = originalRequestedOrientation
        super.onDestroy()
    }
    companion object {
        const val EXTRA_URL = "chicozaa_media_url"
        const val EXTRA_MIME_TYPE = "chicozaa_media_kind"
    }
}
