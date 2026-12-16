package com.sherifto4.chicozaatv

import android.app.Activity
import android.content.Context
import android.media.AudioManager
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.GestureDetector
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.WindowManager
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.PopupMenu
import android.widget.SeekBar
import android.widget.TextView
import android.graphics.Color
import androidx.media3.common.C
import androidx.media3.common.MediaItem
import androidx.media3.common.MimeTypes
import androidx.media3.common.PlaybackException
import androidx.media3.common.PlaybackParameters
import androidx.media3.common.Player
import androidx.media3.common.TrackSelectionOverride
import androidx.media3.datasource.DefaultHttpDataSource
import androidx.media3.datasource.HttpDataSource
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.source.DefaultMediaSourceFactory
import androidx.media3.ui.AspectRatioFrameLayout
import androidx.media3.ui.PlayerView
import java.util.Locale
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min

class ChicoZaaPlayerActivity : Activity() {

    private var exoPlayer: ExoPlayer? = null
    private lateinit var playerView: PlayerView
    private lateinit var controls: LinearLayout
    private lateinit var topBar: LinearLayout
    private lateinit var seekBar: SeekBar
    private lateinit var timeLabel: TextView
    private lateinit var playButton: TextView
    private lateinit var lockButton: TextView
    private lateinit var centerControls: LinearLayout
    private lateinit var root: FrameLayout
    private val handler = Handler(Looper.getMainLooper())
    private val audioManager by lazy { getSystemService(Context.AUDIO_SERVICE) as AudioManager }
    private var controlsVisible = true
    private var locked = false
    private var dragging = false
    private var gestureStartY = 0f
    private var gestureStartX = 0f
    private var gestureMode = 0
    private var startVolume = 0
    private var startBrightness = 0.5f
    private var startupReady = false
    private var userRequestedClose = false
    private var formatFallbackIndex = 0

    private val hideControls = Runnable { if (!locked) setControlsVisible(false) }
    private val startupTimeout = Runnable {
        if (!startupReady) {
            ChicoZaaPlayerPlugin.playbackFailed("انتهت مهلة تحميل الفيديو")
            if (::timeLabel.isInitialized) timeLabel.text = "انتهت مهلة التحميل — اضغط خروج للرجوع"
            if (::controls.isInitialized) setControlsVisible(true)
        }
    }
    private val updateProgress = object : Runnable {
        override fun run() {
            val p = exoPlayer
            if (p != null && !dragging) {
                val duration = p.duration.coerceAtLeast(0L)
                val position = p.currentPosition.coerceAtLeast(0L)
                seekBar.progress = if (duration > 0) ((position * 1000L) / duration).toInt() else 0
                timeLabel.text = "${formatTime(position)} / ${if (duration > 0) formatTime(duration) else "LIVE"}"
            }
            handler.postDelayed(this, 500)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        activeInstance = this
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        @Suppress("DEPRECATION")
        window.decorView.systemUiVisibility = (
            View.SYSTEM_UI_FLAG_FULLSCREEN or View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or
                View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY or View.SYSTEM_UI_FLAG_LAYOUT_STABLE or
                View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN or View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
            )

        val url = intent.getStringExtra(EXTRA_URL)
        val kind = intent.getStringExtra(EXTRA_KIND) ?: "file"
        buildPlayerUi()
        if (url.isNullOrBlank()) {
            ChicoZaaPlayerPlugin.playbackFailed("رابط الفيديو فارغ")
            timeLabel.text = "رابط الفيديو غير متاح — اضغط خروج للرجوع"
            setControlsVisible(true)
            return
        }

        try {
            val httpFactory = DefaultHttpDataSource.Factory()
                .setUserAgent("Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36")
                .setDefaultRequestProperties(
                    mapOf(
                        "Accept" to "*/*",
                        "Accept-Language" to "en-US,en;q=0.9",
                        "Connection" to "keep-alive"
                    )
                )
                .setAllowCrossProtocolRedirects(true)
                .setConnectTimeoutMs(30000)
                .setReadTimeoutMs(60000)
            val mediaSourceFactory = DefaultMediaSourceFactory(this).setDataSourceFactory(httpFactory)
            val player = ExoPlayer.Builder(this).setMediaSourceFactory(mediaSourceFactory).build()
            exoPlayer = player
            playerView.player = player
            player.addListener(object : Player.Listener {
                override fun onPlaybackStateChanged(playbackState: Int) {
                    if (playbackState == Player.STATE_READY) {
                        startupReady = true
                        handler.removeCallbacks(startupTimeout)
                        ChicoZaaPlayerPlugin.playbackStarted()
                        updatePlayButton()
                        scheduleHide()
                    }
                    if (playbackState == Player.STATE_BUFFERING) {
                        timeLabel.text = "جارٍ التحميل..."
                    }
                }
                override fun onIsPlayingChanged(isPlaying: Boolean) = updatePlayButton()
                override fun onPlayerError(error: PlaybackException) {
                    // Some live providers publish HLS/DASH manifests without a file
                    // extension. Retry those unknown URLs with adaptive MIME types.
                    val fallbackMime = when (formatFallbackIndex) {
                        0 -> MimeTypes.APPLICATION_M3U8
                        1 -> MimeTypes.APPLICATION_MPD
                        else -> null
                    }
                    if (kind.equals("file", ignoreCase = true) &&
                        fallbackMime != null &&
                        !hasRecognizedMediaExtension(url) &&
                        formatFallbackIndex < 2
                    ) {
                        formatFallbackIndex++
                        timeLabel.text = if (fallbackMime == MimeTypes.APPLICATION_M3U8)
                            "إعادة المحاولة بصيغة HLS..." else "إعادة المحاولة بصيغة DASH..."
                        player.stop()
                        val retryItem = MediaItem.Builder()
                            .setUri(url)
                            .setMimeType(fallbackMime)
                            .build()
                        player.setMediaItem(retryItem)
                        player.prepare()
                        player.playWhenReady = true
                        return
                    }

                    val causes = generateSequence(error as Throwable?) { cause -> cause.cause }
                    val rootCause = causes.lastOrNull()
                    val httpCode = causes
                        .filterIsInstance<HttpDataSource.InvalidResponseCodeException>()
                        .firstOrNull()?.responseCode
                    val details = buildString {
                        append(error.errorCodeName)
                        if (httpCode != null) append(" | HTTP ").append(httpCode)
                        if (!rootCause?.message.isNullOrBlank()) append(" | ").append(rootCause?.message)
                    }
                    val message = "تعذر تشغيل الفيديو: $details"
                    ChicoZaaPlayerPlugin.playbackFailed(message)
                    player.playWhenReady = false
                    timeLabel.text = "فشل التشغيل: $details"
                    setControlsVisible(true)
                }
            })

            loadStream(url, kind)
            handler.post(updateProgress)
        } catch (error: Exception) {
            val message = "تعذر تجهيز الفيديو: ${error.message ?: "خطأ غير معروف"}"
            ChicoZaaPlayerPlugin.playbackFailed(message)
            if (::timeLabel.isInitialized) timeLabel.text = "تعذر تجهيز الفيديو — اضغط خروج للرجوع"
            if (::controls.isInitialized) setControlsVisible(true)
        }
    }

    private fun loadStream(url: String, kind: String) {
        val player = exoPlayer ?: return
        startupReady = false
        formatFallbackIndex = 0
        handler.removeCallbacks(startupTimeout)
        timeLabel.text = "جارٍ الاتصال بالسيرفر..."
        player.playWhenReady = false
        val item = MediaItem.Builder().setUri(url).apply {
            resolveMimeType(url, kind)?.let { setMimeType(it) }
        }.build()
        player.setMediaItem(item, true)
        player.prepare()
        player.playWhenReady = true
        handler.postDelayed(startupTimeout, 45000)
        setControlsVisible(false)
    }

    private fun buildPlayerUi() {
        root = FrameLayout(this).apply { setBackgroundColor(Color.BLACK) }
        playerView = PlayerView(this).apply {
            useController = false
            resizeMode = AspectRatioFrameLayout.RESIZE_MODE_FIT
            setShowBuffering(PlayerView.SHOW_BUFFERING_ALWAYS)
            layoutParams = FrameLayout.LayoutParams(-1, -1)
        }
        root.addView(playerView)

        topBar = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(10), dp(8), dp(10), dp(8))
            setBackgroundColor(0xB8000000.toInt())
        }
        val titleRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }
        val back = makeButton("‹", 30).apply { setOnClickListener { closePlayer() } }
        val title = TextView(this).apply {
            text = "ChicoZaa"
            setTextColor(Color.WHITE)
            textSize = 17f
            setTypeface(null, android.graphics.Typeface.BOLD)
            setPadding(dp(10), 0, 0, 0)
            layoutParams = LinearLayout.LayoutParams(0, -2, 1f)
        }
        val settings = makeButton("⚙", 23).apply { setOnClickListener { showSettingsMenu(this) } }
        titleRow.addView(back)
        titleRow.addView(title)
        titleRow.addView(settings)
        topBar.addView(titleRow)

        val toolsScroll = android.widget.HorizontalScrollView(this).apply {
            isHorizontalScrollBarEnabled = false
            overScrollMode = View.OVER_SCROLL_NEVER
        }
        val toolsRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, dp(5), 0, 0)
        }
        toolsRow.addView(toolButton("1×", "السرعة") { showSpeedMenu(it) })
        toolsRow.addView(toolButton("☀", "السطوع") {
            val lp = window.attributes
            val current = lp.screenBrightness.takeIf { it >= 0f } ?: 0.5f
            lp.screenBrightness = if (current < 0.8f) 1f else 0.5f
            window.attributes = lp
            scheduleHide()
        })
        toolsRow.addView(toolButton("🔊", "الصوت") {
            val p = exoPlayer
            if (p != null) {
                p.volume = if (p.volume > 0f) 0f else 1f
                it.text = if (p.volume > 0f) "🔊" else "🔇"
            }
            scheduleHide()
        })
        toolsRow.addView(toolButton("🔇", "كتم") {
            exoPlayer?.volume = 0f
            scheduleHide()
        })
        toolsRow.addView(toolButton("▣", "تدوير") {
            requestedOrientation = if (resources.configuration.orientation == android.content.res.Configuration.ORIENTATION_LANDSCAPE)
                android.content.pm.ActivityInfo.SCREEN_ORIENTATION_PORTRAIT
            else android.content.pm.ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE
            scheduleHide()
        })
        toolsRow.addView(toolButton("▭", "ملاءمة") {
            playerView.resizeMode = when (playerView.resizeMode) {
                AspectRatioFrameLayout.RESIZE_MODE_FIT -> AspectRatioFrameLayout.RESIZE_MODE_ZOOM
                AspectRatioFrameLayout.RESIZE_MODE_ZOOM -> AspectRatioFrameLayout.RESIZE_MODE_FILL
                else -> AspectRatioFrameLayout.RESIZE_MODE_FIT
            }
            scheduleHide()
        })
        toolsRow.addView(toolButton("☾", "ليلي") {
            val lp = window.attributes
            val current = lp.screenBrightness.takeIf { it >= 0f } ?: 0.5f
            lp.screenBrightness = if (current > 0.25f) 0.18f else 0.5f
            window.attributes = lp
            scheduleHide()
        })
        toolsRow.addView(toolButton("⇄", "عكس") {
            playerView.scaleX = if (playerView.scaleX < 0f) 1f else -1f
            scheduleHide()
        })
        toolsRow.addView(toolButton("⚙", "الإعدادات") { showSettingsMenu(it) })
        toolsScroll.addView(toolsRow)
        topBar.addView(toolsScroll)
        root.addView(topBar, FrameLayout.LayoutParams(-1, -2, Gravity.TOP))

        controls = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(14), dp(8), dp(14), dp(12))
            setBackgroundColor(0xB8000000.toInt())
        }
        seekBar = SeekBar(this).apply {
            max = 1000
            progressTintList = android.content.res.ColorStateList.valueOf(0xFF18B6C9.toInt())
            thumbTintList = android.content.res.ColorStateList.valueOf(0xFF18B6C9.toInt())
            setPadding(0, 0, 0, 0)
            setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                override fun onStartTrackingTouch(seekBar: SeekBar?) {
                    dragging = true
                    handler.removeCallbacks(hideControls)
                }
                override fun onStopTrackingTouch(seekBar: SeekBar?) {
                    val p = exoPlayer
                    if (p != null && p.duration > 0) p.seekTo(p.duration * this@ChicoZaaPlayerActivity.seekBar.progress / 1000L)
                    dragging = false
                    scheduleHide()
                }
                override fun onProgressChanged(seekBar: SeekBar?, progress: Int, fromUser: Boolean) {
                    if (fromUser) {
                        val p = exoPlayer
                        if (p != null && p.duration > 0) timeLabel.text = "\${formatTime(p.duration * progress / 1000L)} / \${formatTime(p.duration)}"
                    }
                }
            })
        }
        controls.addView(seekBar, LinearLayout.LayoutParams(-1, dp(30)))
        val infoRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }
        timeLabel = TextView(this).apply {
            text = "00:00 / LIVE"
            setTextColor(Color.WHITE)
            textSize = 12f
            setPadding(dp(4), 0, dp(8), 0)
            layoutParams = LinearLayout.LayoutParams(0, -2, 1f)
        }
        val speedButton = makeButton("1×", 16).apply { setOnClickListener { showSpeedMenu(this) } }
        infoRow.addView(timeLabel)
        infoRow.addView(speedButton)
        controls.addView(infoRow)
        root.addView(controls, FrameLayout.LayoutParams(-1, -2, Gravity.BOTTOM))

        lockButton = makeButton("🔓", 17).apply {
            setOnClickListener {
                locked = !locked
                text = if (locked) "🔒" else "🔓"
                setControlsVisible(!locked)
            }
        }
        root.addView(lockButton, FrameLayout.LayoutParams(dp(48), dp(48), Gravity.END or Gravity.CENTER_VERTICAL))

        centerControls = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER
            setPadding(dp(12), dp(8), dp(12), dp(8))
            background = roundedBackground(0x66000000, dp(36))
        }
        val rewind = makeButton("↶10", 21).apply { setOnClickListener { seekBy(-10000) } }
        playButton = makeButton("▶", 30).apply {
            setOnClickListener {
                exoPlayer?.let { if (it.isPlaying) it.pause() else it.play() }
                updatePlayButton()
                scheduleHide()
            }
        }
        val forward = makeButton("10↷", 21).apply { setOnClickListener { seekBy(10000) } }
        centerControls.addView(rewind)
        centerControls.addView(playButton)
        centerControls.addView(forward)
        root.addView(centerControls, FrameLayout.LayoutParams(-2, -2, Gravity.CENTER))

        setContentView(root)
        setControlsVisible(true)

        val detector = GestureDetector(this, object : GestureDetector.SimpleOnGestureListener() {
            override fun onSingleTapConfirmed(e: MotionEvent): Boolean {
                if (!locked) setControlsVisible(!controlsVisible)
                return true
            }
            override fun onDoubleTap(e: MotionEvent): Boolean {
                if (!locked) {
                    val width = playerView.width.toFloat()
                    seekBy(if (e.x < width / 2f) -10000 else 10000)
                    setControlsVisible(true)
                    scheduleHide()
                }
                return true
            }
        })
        playerView.setOnTouchListener { _, event ->
            detector.onTouchEvent(event)
            when (event.action) {
                MotionEvent.ACTION_DOWN -> {
                    gestureStartX = event.x
                    gestureStartY = event.y
                    gestureMode = 0
                    startVolume = audioManager.getStreamVolume(AudioManager.STREAM_MUSIC)
                    startBrightness = window.attributes.screenBrightness.takeIf { it >= 0f } ?: 0.5f
                }
                MotionEvent.ACTION_MOVE -> {
                    val dx = event.x - gestureStartX
                    val dy = event.y - gestureStartY
                    if (gestureMode == 0 && abs(dy) > dp(18) && abs(dy) > abs(dx) * 1.25f) {
                        gestureMode = if (gestureStartX < playerView.width / 2f) 1 else 2
                    }
                    if (gestureMode != 0) {
                        val fraction = (-dy / max(1f, playerView.height.toFloat())).coerceIn(-1f, 1f)
                        if (gestureMode == 1) {
                            val maxVolume = audioManager.getStreamMaxVolume(AudioManager.STREAM_MUSIC)
                            audioManager.setStreamVolume(AudioManager.STREAM_MUSIC, (startVolume + fraction * maxVolume).toInt().coerceIn(0, maxVolume), 0)
                        } else {
                            val lp = window.attributes
                            lp.screenBrightness = (startBrightness + fraction).coerceIn(0.02f, 1f)
                            window.attributes = lp
                        }
                    }
                }
            }
            true
        }
    }

    private fun roundedBackground(color: Int, radius: Int): android.graphics.drawable.GradientDrawable {
        return android.graphics.drawable.GradientDrawable().apply {
            setColor(color)
            cornerRadius = radius.toFloat()
        }
    }

    private fun toolButton(symbol: String, caption: String, action: (TextView) -> Unit): LinearLayout {
        return LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            setPadding(dp(5), dp(2), dp(5), dp(2))
            val icon = TextView(this@ChicoZaaPlayerActivity).apply {
                text = symbol
                textSize = 19f
                setTextColor(Color.WHITE)
                gravity = Gravity.CENTER
                background = android.graphics.drawable.GradientDrawable().apply {
                    shape = android.graphics.drawable.GradientDrawable.OVAL
                    setColor(0x665F6368)
                }
                layoutParams = LinearLayout.LayoutParams(dp(42), dp(42))
                isClickable = true
                setOnClickListener { action(this) }
            }
            val label = TextView(this@ChicoZaaPlayerActivity).apply {
                text = caption
                textSize = 10f
                setTextColor(Color.WHITE)
                gravity = Gravity.CENTER
                setPadding(0, dp(2), 0, 0)
            }
            addView(icon)
            addView(label)
        }
    }

    private fun showSettingsMenu(anchor: View) {
        val menu = PopupMenu(this, anchor)
        menu.menu.add("جودة الفيديو").setOnMenuItemClickListener { showTrackMenu(C.TRACK_TYPE_VIDEO); true }
        menu.menu.add("مسار الصوت").setOnMenuItemClickListener { showTrackMenu(C.TRACK_TYPE_AUDIO); true }
        menu.menu.add("الترجمة").setOnMenuItemClickListener { showTrackMenu(C.TRACK_TYPE_TEXT); true }
        menu.menu.add("إيقاف الترجمة").setOnMenuItemClickListener {
            exoPlayer?.let { p -> p.trackSelectionParameters = p.trackSelectionParameters.buildUpon().setTrackTypeDisabled(C.TRACK_TYPE_TEXT, true).build() }
            true
        }
        menu.menu.add("ملء الشاشة").setOnMenuItemClickListener {
            playerView.resizeMode = if (playerView.resizeMode == AspectRatioFrameLayout.RESIZE_MODE_ZOOM) AspectRatioFrameLayout.RESIZE_MODE_FIT else AspectRatioFrameLayout.RESIZE_MODE_ZOOM
            true
        }
        menu.show()
        scheduleHide()
    }

    private fun showTrackMenu(type: Int) {
        val p = exoPlayer ?: return
        val menu = PopupMenu(this, if (::controls.isInitialized) controls else playerView)
        var found = false
        for (group in p.currentTracks.groups) {
            if (group.type != type) continue
            for (i in 0 until group.length) {
                if (!group.isTrackSupported(i)) continue
                found = true
                val format = group.getTrackFormat(i)
                val label = when (type) {
                    C.TRACK_TYPE_VIDEO -> if (format.height > 0) "${format.height}p" else (format.label ?: "Video ${i + 1}")
                    C.TRACK_TYPE_AUDIO -> format.label ?: format.language ?: "Audio ${i + 1}"
                    else -> format.label ?: format.language ?: "Subtitle ${i + 1}"
                }
                menu.menu.add(label).setOnMenuItemClickListener {
                    val params = p.trackSelectionParameters.buildUpon()
                        .setTrackTypeDisabled(type, false)
                        .setOverrideForType(TrackSelectionOverride(group.mediaTrackGroup, listOf(i)))
                        .build()
                    p.trackSelectionParameters = params
                    true
                }
            }
        }
        if (!found) menu.menu.add(if (type == C.TRACK_TYPE_AUDIO) "لا توجد مسارات صوت إضافية" else "لا توجد ترجمة مدمجة").isEnabled = false
        menu.show()
        scheduleHide()
    }

    private fun showSpeedMenu(anchor: View) {
        val menu = PopupMenu(this, anchor)
        listOf(0.5f, 0.75f, 1f, 1.25f, 1.5f, 1.75f, 2f).forEach { rate ->
            menu.menu.add("${rate}×").setOnMenuItemClickListener {
                exoPlayer?.setPlaybackParameters(PlaybackParameters(rate))
                true
            }
        }
        menu.show()
        scheduleHide()
    }

    private fun makeButton(label: String, size: Int): TextView {
        return TextView(this).apply {
            text = label
            textSize = size.toFloat()
            setTextColor(Color.WHITE)
            gravity = Gravity.CENTER
            minWidth = dp(44)
            minHeight = dp(44)
            setPadding(dp(5), dp(3), dp(5), dp(3))
            background = android.graphics.drawable.GradientDrawable().apply {
                shape = android.graphics.drawable.GradientDrawable.OVAL
                setColor(0x665F6368)
            }
            isClickable = true
            isFocusable = true
        }
    }

    private fun updatePlayButton() {
        if (::playButton.isInitialized) playButton.text = if (exoPlayer?.isPlaying == true) "Ⅱ" else "▶"
    }

    private fun seekBy(delta: Long) {
        exoPlayer?.let { p -> if (p.duration > 0) p.seekTo((p.currentPosition + delta).coerceIn(0L, p.duration)) }
        scheduleHide()
    }

    private fun setControlsVisible(visible: Boolean) {
        controlsVisible = visible
        if (::controls.isInitialized) controls.visibility = if (visible && !locked) View.VISIBLE else View.GONE
        if (::topBar.isInitialized) topBar.visibility = if (visible && !locked) View.VISIBLE else View.GONE
        if (::lockButton.isInitialized) lockButton.visibility = if (visible || locked) View.VISIBLE else View.GONE
        if (::centerControls.isInitialized) centerControls.visibility = if (visible && !locked) View.VISIBLE else View.GONE
        if (visible && !locked) scheduleHide() else handler.removeCallbacks(hideControls)
    }

    private fun scheduleHide() {
        handler.removeCallbacks(hideControls)
        if (!locked) handler.postDelayed(hideControls, 3000)
    }

    private fun formatTime(ms: Long): String {
        val seconds = (ms / 1000L).coerceAtLeast(0)
        return String.format(Locale.US, "%02d:%02d", seconds / 60, seconds % 60)
    }

    private fun dp(value: Int): Int = (value * resources.displayMetrics.density).toInt()

    private fun hasRecognizedMediaExtension(url: String): Boolean {
        val path = Uri.parse(url).path.orEmpty().lowercase(Locale.ROOT)
        return listOf(
            ".m3u8", ".mpd", ".mp4", ".m4v", ".mov", ".webm",
            ".ogv", ".ogg", ".mp3", ".m4a", ".aac", ".ts", ".ism", ".isml"
        ).any { path.endsWith(it) }
    }

    private fun resolveMimeType(url: String, kind: String): String? {
        val normalizedKind = kind.lowercase(Locale.ROOT)
        if (normalizedKind == "hls") return MimeTypes.APPLICATION_M3U8
        if (normalizedKind == "dash") return MimeTypes.APPLICATION_MPD
        val path = Uri.parse(url).path.orEmpty().lowercase(Locale.ROOT)
        return when {
            path.endsWith(".m3u8") -> MimeTypes.APPLICATION_M3U8
            path.endsWith(".mpd") -> MimeTypes.APPLICATION_MPD
            path.endsWith(".ism") || path.endsWith(".isml") -> MimeTypes.APPLICATION_SS
            else -> null
        }
    }

    private fun closePlayer() {
        userRequestedClose = true
        finish()
    }

    @Deprecated("Deprecated in Android")
    override fun onBackPressed() {
        closePlayer()
    }

    override fun onDestroy() {
        if (activeInstance === this) activeInstance = null
        if (userRequestedClose) ChicoZaaPlayerPlugin.playbackClosed()
        handler.removeCallbacksAndMessages(null)
        playerView.player = null
        exoPlayer?.release()
        exoPlayer = null
        super.onDestroy()
    }

    companion object {
        @Volatile private var activeInstance: ChicoZaaPlayerActivity? = null

        @JvmStatic
        fun switchActiveStream(url: String, kind: String): Boolean {
            val current = activeInstance ?: return false
            current.runOnUiThread { current.loadStream(url, kind) }
            return true
        }

        const val EXTRA_URL = "chicozaa_media_url"
        const val EXTRA_KIND = "chicozaa_media_kind"
    }
}
