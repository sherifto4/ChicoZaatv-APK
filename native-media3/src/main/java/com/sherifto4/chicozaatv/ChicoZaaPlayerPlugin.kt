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
        try {
            // Replace the failed native player without emitting the user-close event.
            ChicoZaaPlayerActivity.closeForServerSwitch()
            val intent = Intent(context, ChicoZaaPlayerActivity::class.java).apply {
                putExtra(ChicoZaaPlayerActivity.EXTRA_URL, url)
                putExtra(ChicoZaaPlayerActivity.EXTRA_KIND, kind)
            }
            context.startActivity(intent)
        } catch (error: Exception) {
            clearPendingCall()?.reject("تعذر فتح مشغل الفيديو: " + (error.message ?: ""))
        }
    }

    @PluginMethod
    fun switchStream(call: PluginCall) {
        val url = call.getString("url")?.trim()
        val kind = call.getString("kind")?.trim()?.lowercase() ?: "file"
        if (url.isNullOrEmpty() || !(url.startsWith("https://") || url.startsWith("http://"))) {
            call.reject("رابط الفيديو غير صالح")
            return
        }
        if (ChicoZaaPlayerActivity.switchActiveStream(url, kind)) {
            call.resolve()
        } else {
            call.reject("جلسة المشغل غير متاحة")
        }
    }

    companion object {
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
            // Report stream errors to the WebView so it can try the next
            // configured server. If none remain, the current player stays open.
            clearPendingCall()?.resolve()
            instance?.notifyListeners(
                "failed",
                com.getcapacitor.JSObject().put("message", message)
            )
        }
    }
}
