
package com.sherifto4.chicozaatv

import android.content.Intent
import android.net.Uri
import androidx.media3.common.MimeTypes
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

        if (streamKind !in setOf("hls", "dash", "file", "embed")) {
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
            val mimeType = when (streamKind) {
                "hls" -> MimeTypes.APPLICATION_M3U8
                "dash" -> MimeTypes.APPLICATION_MPD
                else -> "video/*"
            }
            val intent = Intent(
                Intent.ACTION_VIEW,
                Uri.parse(url),
                context,
                ChicoZaaPlayerActivity::class.java
            ).apply {
                setDataAndType(Uri.parse(url), mimeType)
                putExtra("chicozaa_stream_kind", streamKind)
                putExtra("chicozaa_servers_json", call.getString("serversJson") ?: "[]")
                putExtra("chicozaa_selected_server", call.getString("selectedServer") ?: "")
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }

            context.startActivity(intent)
            call.resolve()

        } catch (error: Exception) {
            call.reject("تعذر تشغيل مشغل الفيديو", error)
        }
    }
}
