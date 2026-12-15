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


    @PluginMethod
    fun openInTdm(call: PluginCall) {
        val url = call.getString("url")?.trim()
        if (url.isNullOrEmpty() ||
            !(url.startsWith("https://") || url.startsWith("http://"))
        ) {
            call.reject("رابط الفيديو غير صالح")
            return
        }

        try {
            val intent = Intent(Intent.ACTION_SEND).apply {
                type = "text/plain"
                putExtra(Intent.EXTRA_TEXT, url)
                setPackage(TDM_PACKAGE)
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }
            context.startActivity(intent)
            call.resolve()
        } catch (error: Exception) {
            call.reject(
                "تعذر فتح TDM. تأكد من تثبيت التطبيق ودعم استقبال الروابط.",
                "TDM_UNAVAILABLE",
                error
            )
        }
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
        private const val TDM_PACKAGE = "com.tdm.manager"
        private const val START_TIMEOUT_MS = 20000L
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
        fun playbackStarted() {
            clearPendingCall()?.resolve()
        }

        @JvmStatic
        fun playbackFailed(message: String) {
            failPendingPlayback(message)
        }

        private fun failPendingPlayback(message: String) {
            clearPendingCall()?.reject(message)
        }
    }
}
