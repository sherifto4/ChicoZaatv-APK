package com.sherifto4.chicozaatv

import android.content.Intent
import android.net.Uri
import androidx.media3.common.MimeTypes
import com.getcapacitor.JSObject
import com.getcapacitor.Plugin
import com.getcapacitor.PluginCall
import com.getcapacitor.PluginMethod
import com.getcapacitor.annotation.CapacitorPlugin

@CapacitorPlugin(name = "ChicoZaaPlayer")
class ChicoZaaPlayerPlugin : Plugin() {

    @PluginMethod
    fun open(call: PluginCall) {
        ChicoZaaDiagnostics.install(context)
        val url = call.getString("url")?.trim()
        val streamKind = call.getString("kind")?.trim()?.lowercase() ?: "file"
        ChicoZaaDiagnostics.log(context, "OPEN_PLAYER", "Requested kind=$streamKind; urlPresent=${!url.isNullOrBlank()}")

        if (streamKind !in setOf("hls", "dash", "file", "embed")) {
            ChicoZaaDiagnostics.log(context, "OPEN_PLAYER_REJECTED", "Unsupported stream kind=$streamKind")
            call.reject("نوع البث غير مدعوم")
            return
        }

        if (url.isNullOrEmpty() || !(url.startsWith("https://") || url.startsWith("http://"))) {
            ChicoZaaDiagnostics.log(context, "OPEN_PLAYER_REJECTED", "Invalid or empty stream URL")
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
            ChicoZaaDiagnostics.log(context, "OPEN_PLAYER", "Player Activity launch requested successfully")
            call.resolve()
        } catch (error: Exception) {
            ChicoZaaDiagnostics.log(context, "OPEN_PLAYER_EXCEPTION", "Could not launch player Activity", error)
            call.reject("تعذر تشغيل مشغل الفيديو", error)
        }
    }

    @PluginMethod
    fun logEvent(call: PluginCall) {
        ChicoZaaDiagnostics.install(context)
        val source = call.getString("source")?.take(80) ?: "WEB"
        val message = call.getString("message")?.take(1000) ?: "Unspecified JavaScript error"
        ChicoZaaDiagnostics.log(context, source, message)
        call.resolve()
    }

    @PluginMethod
    fun hasDiagnostics(call: PluginCall) {
        ChicoZaaDiagnostics.install(context)
        call.resolve(JSObject().put("available", ChicoZaaDiagnostics.hasReport(context)))
    }

    @PluginMethod
    fun exportDiagnostics(call: PluginCall) {
        try {
            val uri = ChicoZaaDiagnostics.exportToDownloads(context)
            call.resolve(JSObject().put("uri", uri).put("fileName", "ChicoZaa-Diagnostics.txt"))
        } catch (error: Exception) {
            ChicoZaaDiagnostics.log(context, "EXPORT_EXCEPTION", "Could not export diagnostics", error)
            call.reject("تعذر حفظ تقرير الأخطاء في مجلد التنزيلات", error)
        }
    }
}
