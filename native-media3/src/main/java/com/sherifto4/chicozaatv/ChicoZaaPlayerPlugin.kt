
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
            }

            context.startActivity(intent)
            call.resolve()

        } catch (error: Exception) {
            call.reject("تعذر تشغيل مشغل الفيديو", error)
        }
    }
}
