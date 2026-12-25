package com.sherifto4.chicozaatv

import android.content.ContentValues
import android.content.Context
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import android.util.Log
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** Minimal crash and player diagnostics, stored locally and exportable by the user. */
object ChicoZaaDiagnostics {
    private const val TAG = "ChicoZaaDiagnostics"
    private const val FILE_NAME = "ChicoZaa-Diagnostics.txt"
    @Volatile private var installed = false

    @Synchronized
    fun install(context: Context) {
        if (installed) return
        installed = true
        val appContext = context.applicationContext
        val previous = Thread.getDefaultUncaughtExceptionHandler()
        Thread.setDefaultUncaughtExceptionHandler { thread, error ->
            log(appContext, "FATAL_CRASH", "Uncaught exception on thread ${thread.name}", error)
            previous?.uncaughtException(thread, error)
        }
        log(appContext, "DIAGNOSTICS", "Crash logger installed; Android ${Build.VERSION.RELEASE} (SDK ${Build.VERSION.SDK_INT})")
    }

    @Synchronized
    fun log(context: Context, source: String, message: String, error: Throwable? = null) {
        val stamp = SimpleDateFormat("yyyy-MM-dd HH:mm:ss.SSS Z", Locale.US).format(Date())
        val file = File(context.getExternalFilesDir(null) ?: context.filesDir, FILE_NAME)
        try {
            file.parentFile?.mkdirs()
            file.appendText("\n[$stamp] [$source] $message\n", Charsets.UTF_8)
            error?.let {
                file.appendText(Log.getStackTraceString(it) + "\n", Charsets.UTF_8)
            }
        } catch (writeError: Exception) {
            Log.e(TAG, "Could not write diagnostics file", writeError)
        }
        if (error != null) Log.e(TAG, "[$source] $message", error) else Log.e(TAG, "[$source] $message")
    }

    fun hasReport(context: Context): Boolean = reportFile(context).exists() && reportFile(context).length() > 0L

    fun exportToDownloads(context: Context): String {
        val source = reportFile(context)
        if (!source.exists() || source.length() == 0L) {
            log(context, "EXPORT", "User requested diagnostics export; no previous report existed")
        }
        val resolver = context.contentResolver
        val values = ContentValues().apply {
            put(MediaStore.MediaColumns.DISPLAY_NAME, FILE_NAME)
            put(MediaStore.MediaColumns.MIME_TYPE, "text/plain")
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS)
                put(MediaStore.MediaColumns.IS_PENDING, 1)
            }
        }
        val collection = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            MediaStore.Downloads.EXTERNAL_CONTENT_URI
        } else {
            MediaStore.Files.getContentUri("external")
        }
        val uri = resolver.insert(collection, values) ?: error("تعذر إنشاء ملف التقرير في التنزيلات")
        try {
            resolver.openOutputStream(uri)?.use { output ->
                val input = reportFile(context).inputStream()
                input.use { it.copyTo(output) }
            } ?: error("تعذر كتابة ملف التقرير")
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                val ready = ContentValues().apply { put(MediaStore.MediaColumns.IS_PENDING, 0) }
                resolver.update(uri, ready, null, null)
            }
            return uri.toString()
        } catch (error: Exception) {
            resolver.delete(uri, null, null)
            throw error
        }
    }

    private fun reportFile(context: Context): File =
        File(context.getExternalFilesDir(null) ?: context.filesDir, FILE_NAME)
}
