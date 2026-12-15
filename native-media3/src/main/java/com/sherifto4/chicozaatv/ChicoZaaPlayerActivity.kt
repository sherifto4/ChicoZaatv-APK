package com.sherifto4.chicozaatv

import android.app.Activity
import android.net.Uri
import android.os.Bundle
import android.view.View
import android.widget.FrameLayout
import androidx.media3.common.MediaItem
import androidx.media3.common.MimeTypes
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player
import androidx.media3.datasource.DefaultHttpDataSource
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.source.DefaultMediaSourceFactory
import androidx.media3.ui.PlayerView
import java.util.Locale

class ChicoZaaPlayerActivity : Activity() {

    private var exoPlayer: ExoPlayer? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        window.decorView.systemUiVisibility =
            (
                View.SYSTEM_UI_FLAG_FULLSCREEN or
                View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or
                View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY or
                View.SYSTEM_UI_FLAG_LAYOUT_STABLE
            )

        val url = intent.getStringExtra(EXTRA_URL)
        val kind = intent.getStringExtra(EXTRA_KIND) ?: "file"

        if (url.isNullOrBlank()) {
            ChicoZaaPlayerPlugin.playbackFailed("رابط الفيديو فارغ")
            finish()
            return
        }

        val playerView = PlayerView(this).apply {
            useController = true
            controllerShowTimeoutMs = 3000
            setShowBuffering(PlayerView.SHOW_BUFFERING_ALWAYS)
            layoutParams = FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT
            )
        }
        setContentView(playerView)

        try {
            val httpFactory = DefaultHttpDataSource.Factory()
                .setUserAgent(
                    "Mozilla/5.0 (Linux; Android) AppleWebKit/537.36 " +
                        "(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36"
                )
                .setAllowCrossProtocolRedirects(true)
                .setConnectTimeoutMs(15000)
                .setReadTimeoutMs(30000)

            val mediaSourceFactory = DefaultMediaSourceFactory(this)
                .setDataSourceFactory(httpFactory)

            val player = ExoPlayer.Builder(this)
                .setMediaSourceFactory(mediaSourceFactory)
                .build()

            exoPlayer = player
            playerView.player = player

            player.addListener(object : Player.Listener {
                override fun onPlaybackStateChanged(playbackState: Int) {
                    if (playbackState == Player.STATE_READY) {
                        ChicoZaaPlayerPlugin.playbackStarted()
                    }
                }

                override fun onPlayerError(error: PlaybackException) {
                    ChicoZaaPlayerPlugin.playbackFailed(
                        "تعذر تشغيل الفيديو: " +
                            (error.message ?: "خطأ غير معروف")
                    )
                    finish()
                }
            })

            val mediaItemBuilder = MediaItem.Builder().setUri(url)
            val mimeType = resolveMimeType(url, kind)
            if (mimeType != null) mediaItemBuilder.setMimeType(mimeType)

            player.setMediaItem(mediaItemBuilder.build())
            player.prepare()
            player.playWhenReady = true
        } catch (error: Exception) {
            ChicoZaaPlayerPlugin.playbackFailed(
                "تعذر تجهيز الفيديو: " + (error.message ?: "خطأ غير معروف")
            )
            finish()
        }
    }

    private fun resolveMimeType(url: String, kind: String): String? {
        val normalizedKind = kind.lowercase(Locale.ROOT)
        if (normalizedKind == "hls") return MimeTypes.APPLICATION_M3U8
        if (normalizedKind == "dash") return MimeTypes.APPLICATION_MPD

        val path = Uri.parse(url).path.orEmpty().lowercase(Locale.ROOT)
        return when {
            path.endsWith(".m3u8") -> MimeTypes.APPLICATION_M3U8
            path.endsWith(".mpd") -> MimeTypes.APPLICATION_MPD
            path.endsWith(".ism") || path.endsWith(".isml") ->
                MimeTypes.APPLICATION_SS
            else -> null
        }
    }

    override fun onStop() {
        super.onStop()
        exoPlayer?.release()
        exoPlayer = null
    }

    companion object {
        const val EXTRA_URL = "chicozaa_media_url"
        const val EXTRA_KIND = "chicozaa_media_kind"
    }
}
