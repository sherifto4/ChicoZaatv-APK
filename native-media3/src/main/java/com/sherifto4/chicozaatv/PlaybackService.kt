package com.sherifto4.chicozaatv

import android.content.Intent
import android.os.Bundle
import androidx.media3.common.AudioAttributes
import androidx.media3.common.C
import androidx.media3.common.util.UnstableApi
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.session.CommandButton
import androidx.media3.session.MediaSession
import androidx.media3.session.MediaSessionService
import androidx.media3.session.SessionCommand
import androidx.media3.session.SessionResult
import com.sherifto4.chicozaatv.R
import com.google.common.util.concurrent.Futures
import com.google.common.util.concurrent.ListenableFuture

/** Owns the single playback engine for foreground, notification and headset controls. */
@OptIn(UnstableApi::class)
class PlaybackService : MediaSessionService() {
    private var mediaSession: MediaSession? = null

    override fun onCreate() {
        super.onCreate()
        ChicoZaaDiagnostics.install(this)
        ChicoZaaDiagnostics.log(this, "PLAYBACK_SERVICE", "PlaybackService onCreate")
        val exoPlayer = ExoPlayer.Builder(this).build().apply {
            setAudioAttributes(AudioAttributes.Builder().setUsage(C.USAGE_MEDIA).setContentType(C.AUDIO_CONTENT_TYPE_MOVIE).build(), true)
            setHandleAudioBecomingNoisy(true)
        }

        val closeButton = CommandButton.Builder(CommandButton.ICON_UNDEFINED)
            .setCustomIconResId(R.drawable.ic_notification_close)
            .setDisplayName("إغلاق المشغل")
            .setSessionCommand(CLOSE_PLAYER_COMMAND)
            .setSlots(CommandButton.SLOT_FORWARD_SECONDARY, CommandButton.SLOT_OVERFLOW)
            .build()

        mediaSession = MediaSession.Builder(this, exoPlayer)
            .setCallback(ClosePlayerSessionCallback())
            .setMediaButtonPreferences(listOf(closeButton))
            .build()
    }

    override fun onGetSession(controllerInfo: MediaSession.ControllerInfo): MediaSession? = mediaSession

    private inner class ClosePlayerSessionCallback : MediaSession.Callback {
        override fun onConnect(
            session: MediaSession,
            controller: MediaSession.ControllerInfo
        ): MediaSession.ConnectionResult {
            val commands = MediaSession.ConnectionResult.DEFAULT_SESSION_COMMANDS
                .buildUpon()
                .add(CLOSE_PLAYER_COMMAND)
                .build()
            return MediaSession.ConnectionResult.AcceptedResultBuilder(session)
                .setAvailableSessionCommands(commands)
                .build()
        }

        override fun onCustomCommand(
            session: MediaSession,
            controller: MediaSession.ControllerInfo,
            customCommand: SessionCommand,
            args: Bundle
        ): ListenableFuture<SessionResult> {
            if (customCommand.customAction != CLOSE_PLAYER_ACTION) {
                return Futures.immediateFuture(SessionResult(SessionResult.RESULT_ERROR_NOT_SUPPORTED))
            }

            // Stop the shared player, clear its media item, close the player screen,
            // and let MediaSessionService remove its foreground media notification.
            session.player.pause()
            session.player.clearMediaItems()
            sendBroadcast(Intent(ACTION_CLOSE_PLAYER).setPackage(packageName))
            stopSelf()
            return Futures.immediateFuture(SessionResult(SessionResult.RESULT_SUCCESS))
        }
    }

    override fun onDestroy() {
        ChicoZaaDiagnostics.log(this, "PLAYBACK_SERVICE", "PlaybackService onDestroy")
        mediaSession?.let { session ->
            session.player.release()
            session.release()
        }
        mediaSession = null
        super.onDestroy()
    }

    companion object {
        const val ACTION_CLOSE_PLAYER = "com.sherifto4.chicozaatv.action.CLOSE_PLAYER"
        private const val CLOSE_PLAYER_ACTION = "com.sherifto4.chicozaatv.action.NOTIFICATION_CLOSE"
        private val CLOSE_PLAYER_COMMAND = SessionCommand(CLOSE_PLAYER_ACTION, Bundle.EMPTY)
    }
}
