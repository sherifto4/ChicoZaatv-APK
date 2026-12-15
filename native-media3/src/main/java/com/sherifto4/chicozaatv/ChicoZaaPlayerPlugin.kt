package com.sherifto4.chicozaatv

import android.content.Intent
import android.os.Handler
import android.os.Looper
import com.getcapacitor.Plugin
import com.getcapacitor.PluginCall
import com.getcapacitor.PluginMethod
import com.getcapacitor.annotation.CapacitorPlugin

@CapacitorPlugin(name = "ChicoZaaPlayer")
class ChicoZaaPlayerPlugin : Plugin() {

    override fun load() {
        instance = this
    }

    @PluginMethod
    fun open(call: PluginCall) {
        val url = call.getString("url")?.trim()
        val kind = call.getString("kind")?.trim()?.lowercase() ?: "file"

        if (url.isNullOrEmpty() ||
            !(url.startsWith("https://") || url.startsWith("http://"))
        ) {
            call.reject("رابط الفيديو غير صالح")
            return
        }

        if (pendingCall != null) {
            call.reject("مشغل فيديو آخر قيد التشغيل")
            return
        }

        pendingCall = call
        timeoutRunnable = Runnable {
            failPendingPlayback("انتهت مهلة بدء تشغيل الفيديو")
        }
        handler.postDelayed(timeoutRunnable!!, START_TIMEOUT_MS)

        try {
            val intent = Intent(context, ChicoZaaPlayerActivity::class.java).apply {
                putExtra(ChicoZaaPlayerActivity.EXTRA_URL, url)
                putExtra(ChicoZaaPlayerActivity.EXTRA_KIND, kind)
            }
            context.startActivity(intent)
        } catch (error: Exception) {
            failPendingPlayback("تعذر فتح مشغل الفيديو: " + (error.message ?: ""))
        }
    }

    companion object {
        private const val START_TIMEOUT_MS = 20000L
        @Volatile private var instance: ChicoZaaPlayerPlugin? = null
        private val handler = Handler(Looper.getMainLooper())

        @Volatile
        private var pendingCall: PluginCall? = null

        private var timeoutRunnable: Runnable? = null

        private fun clearPendingCall(): PluginCall? {
            timeoutRunnable?.let { handler.removeCallbacks(it) }
            timeoutRunnable = null
            val call = pendingCall
            pendingCall = null
            return call
        }

        @JvmStatic
        fun playbackClosed() {
            instance?.notifyListeners("closed", com.getcapacitor.JSObject())
        }

        @JvmStatic
        fun playbackStarted() {
            clearPendingCall()?.resolve()
        }

        @JvmStatic
        fun playbackFailed(message: String) {
            val call = clearPendingCall()
            if (call != null) {
                // Startup failed before Media3 became ready: let JavaScript try
                // the next configured server through the existing fallback path.
                call.reject(message)
            } else {
                // Playback failed after startup had already resolved open().
                instance?.notifyListeners(
                    "failed",
                    com.getcapacitor.JSObject().put("message", message)
                )
            }
        }

        private fun failPendingPlayback(message: String) {
            clearPendingCall()?.reject(message)
        }
    }
}
