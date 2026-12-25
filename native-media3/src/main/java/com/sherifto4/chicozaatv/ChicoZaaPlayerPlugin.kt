
package com.sherifto4.chicozaatv

import android.content.Intent
import com.getcapacitor.Plugin
import com.getcapacitor.PluginCall
import com.getcapacitor.PluginMethod
import com.getcapacitor.annotation.CapacitorPlugin

@CapacitorPlugin(name = "ChicoZaaPlayer")
class ChicoZaaPlayerPlugin : Plugin() {

    @PluginMethod
    fun open(call: PluginCall) {
        val url = call.getString("url")?.trim()
        val streamKind = call.getString("kind")?.trim()?.lowercase() ?: "file"

        if (streamKind !in setOf("hls", "dash", "file")) {
            call.reject("نوع البث غير مدعوم")
            return
        }

        if (url.isNullOrEmpty() ||
            !(url.startsWith("https://") || url.startsWith("http://"))
        ) {
            call.reject("رابط الفيديو غير صالح")
            return
        }

        try {
            val intent = Intent(
                context,
                ChicoZaaPlayerActivity::class.java
            ).apply {
                putExtra(ChicoZaaPlayerActivity.EXTRA_URL, url)
                putExtra(ChicoZaaPlayerActivity.EXTRA_MIME_TYPE, streamKind)
            }

            context.startActivity(intent)
            call.resolve()

        } catch (error: Exception) {
            call.reject("تعذر تشغيل مشغل الفيديو", error)
        }
    }
}
