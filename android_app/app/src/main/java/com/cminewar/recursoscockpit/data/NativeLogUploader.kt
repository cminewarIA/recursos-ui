package com.cminewar.recursoscockpit.data

import android.content.Context
import android.os.Build
import android.provider.Settings
import android.util.Log
import com.cminewar.recursoscockpit.BuildConfig
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import java.io.File
import java.util.Locale

data class NativeLogUploadEntry(
    val seq: Long,
    val ts: Double,
    val level: String,
    val tag: String,
    val message: String
)

/**
 * Captura incremental de logcat propio del proceso, eventos internos y crashes previos
 * en clientes nativos Android / Android TV para subirlos al servidor Recursos Cockpit.
 */
object NativeLogUploader {
    private const val MAX_RING_ENTRIES = 600
    private const val CRASH_FILE_NAME = "last_crash.log"
    private val lock = Any()
    private val flushMutex = Mutex()
    private val ring = ArrayDeque<NativeLogUploadEntry>(MAX_RING_ENTRIES)
    private val seenLogcatKeys = ArrayDeque<String>(800)
    private val seenLogcatSet = HashSet<String>(800)

    private var nextSeq: Long = 1L
    private var lastUploadedSeq: Long = 0L
    private var crashHandlerInstalled = false
    private var lastLogcatHarvestAtMs: Long = 0L

    private val secretRegex = Regex(
        """(Bearer\s+)[A-Za-z0-9._\-]+""",
        RegexOption.IGNORE_CASE
    )

    private fun redact(msg: String): String {
        return secretRegex.replace(msg.replace("\r", "").trim(), "$1***").take(2200)
    }

    private fun normLevel(raw: String): String {
        return when (raw.trim().uppercase(Locale.ROOT)) {
            "V", "VERBOSE", "D", "DEBUG", "TRACE" -> "DEBUG"
            "W", "WARN", "WARNING" -> "WARN"
            "E", "ERROR", "F", "FATAL", "A", "ASSERT", "CRITICAL" -> "ERROR"
            else -> "INFO"
        }
    }

    fun installCrashHandler(context: Context) {
        synchronized(lock) {
            if (crashHandlerInstalled) return
            crashHandlerInstalled = true
            val appCtx = context.applicationContext
            val crashFile = File(appCtx.filesDir, CRASH_FILE_NAME)
            if (crashFile.isFile) {
                try {
                    val txt = crashFile.readText(Charsets.UTF_8).trim()
                    if (txt.isNotEmpty()) {
                        appendLocked("ERROR", "crash", "Cierre inesperado previo:\n${txt.take(2000)}", System.currentTimeMillis() / 1000.0)
                    }
                } catch (_: Exception) {
                }
            }
            val prevHandler = Thread.getDefaultUncaughtExceptionHandler()
            Thread.setDefaultUncaughtExceptionHandler { thread, throwable ->
                try {
                    val trace = Log.getStackTraceString(throwable)
                    File(appCtx.filesDir, CRASH_FILE_NAME).writeText(
                        "Thread: ${thread.name}\n$trace".take(4000),
                        Charsets.UTF_8
                    )
                } catch (_: Exception) {
                }
                prevHandler?.uncaughtException(thread, throwable)
            }
        }
        log(
            "INFO",
            "lifecycle",
            "App nativa Android iniciada (v${BuildConfig.VERSION_NAME}, ${Build.MANUFACTURER} ${Build.MODEL})"
        )
    }

    private fun appendLocked(level: String, tag: String, message: String, tsSec: Double) {
        val clean = redact(message)
        if (clean.isEmpty()) return
        val cleanTag = tag.replace(Regex("""[^a-zA-Z0-9._:/-]"""), "").take(48).ifBlank { "android" }
        val entry = NativeLogUploadEntry(
            seq = nextSeq++,
            ts = tsSec,
            level = normLevel(level),
            tag = cleanTag,
            message = clean
        )
        if (ring.size >= MAX_RING_ENTRIES) {
            ring.removeFirst()
        }
        ring.addLast(entry)
    }

    fun log(level: String = "INFO", tag: String = "app", message: String) {
        val nowSec = System.currentTimeMillis() / 1000.0
        synchronized(lock) {
            appendLocked(level, tag, message, nowSec)
        }
    }

    private fun harvestOwnProcessLogcat() {
        val nowMs = System.currentTimeMillis()
        if (nowMs - lastLogcatHarvestAtMs < 3000L) return
        lastLogcatHarvestAtMs = nowMs
        try {
            val pid = android.os.Process.myPid()
            val proc = ProcessBuilder("logcat", "-d", "-v", "epoch", "-t", "120", "--pid=$pid")
                .redirectErrorStream(true)
                .start()
            val lines = proc.inputStream.bufferedReader(Charsets.UTF_8).use { it.readLines() }
            proc.waitFor()
            val rx = Regex("""^\s*(\d+\.\d+)\s+\d+\s+\d+\s+([VDIWEFA])\s+([^:]+):\s*(.*)$""")
            synchronized(lock) {
                for (rawLine in lines) {
                    val m = rx.matchEntire(rawLine) ?: continue
                    val tsVal = m.groupValues[1].toDoubleOrNull() ?: (nowMs / 1000.0)
                    val lvlChar = m.groupValues[2]
                    val tagStr = m.groupValues[3].trim()
                    val msgStr = m.groupValues[4].trim()
                    if (msgStr.isEmpty()) continue
                    if (lvlChar == "V") continue
                    val dedupKey = "${m.groupValues[1]}|$lvlChar|$tagStr|${msgStr.hashCode()}"
                    if (!seenLogcatSet.add(dedupKey)) continue
                    seenLogcatKeys.addLast(dedupKey)
                    if (seenLogcatKeys.size > 750) {
                        val oldest = seenLogcatKeys.removeFirst()
                        seenLogcatSet.remove(oldest)
                    }
                    appendLocked(lvlChar, tagStr, msgStr, tsVal)
                }
            }
        } catch (_: Exception) {
            // Ignorar si el dispositivo restringe logcat en tiempo de ejecución; el ring interno sigue funcionando
        }
    }

    private fun resolveDeviceId(context: Context): String {
        return try {
            val aid = Settings.Secure.getString(context.contentResolver, Settings.Secure.ANDROID_ID) ?: ""
            if (aid.isNotBlank()) "and_${aid.take(16)}" else ""
        } catch (_: Exception) {
            ""
        }
    }

    suspend fun flushNow(
        context: Context,
        apiService: ApiService,
        baseUrl: String,
        includeRecent: Boolean = false
    ): Pair<Boolean, Int> = withContext(Dispatchers.IO) {
        val cleanUrl = baseUrl.trim().trimEnd('/')
        if (cleanUrl.isEmpty()) return@withContext Pair(false, 0)

        flushMutex.withLock {
            harvestOwnProcessLogcat()

            val batch = synchronized(lock) {
                val pending = ring.filter { it.seq > lastUploadedSeq }
                if (pending.isNotEmpty()) {
                    pending.take(100)
                } else if (includeRecent && ring.isNotEmpty()) {
                    ring.toList().takeLast(60)
                } else {
                    emptyList()
                }
            }
            if (batch.isEmpty()) {
                return@withContext Pair(true, 0)
            }

            val platform = if (apiService.isTelevisionDevice()) "android_tv" else "android"
            val deviceName = "${Build.MANUFACTURER} ${Build.MODEL}".trim().ifBlank { "Android" }
            val devId = resolveDeviceId(context)
            val entriesPayload = batch.map { item ->
                mapOf(
                    "ts" to item.ts,
                    "level" to item.level,
                    "tag" to item.tag,
                    "message" to item.message
                )
            }
            val payload = mutableMapOf<String, Any?>(
                "platform" to platform,
                "app_version" to BuildConfig.VERSION_NAME,
                "device_name" to deviceName,
                "entries" to entriesPayload
            )
            if (devId.isNotBlank()) {
                payload["device_id"] = devId
            }

            val (resObj, code) = apiService.apiPostJson(cleanUrl, "/api/native-logs/ingest", payload, timeoutMs = 8000L)
            if (code in 200..299 && resObj?.optBoolean("ok", true) != false) {
                val maxSeq = batch.maxOf { it.seq }
                synchronized(lock) {
                    if (maxSeq > lastUploadedSeq) {
                        lastUploadedSeq = maxSeq
                    }
                }
                try {
                    val crashFile = File(context.applicationContext.filesDir, CRASH_FILE_NAME)
                    if (crashFile.isFile) {
                        crashFile.delete()
                    }
                } catch (_: Exception) {
                }
                val inserted = resObj?.optInt("inserted", batch.size) ?: batch.size
                return@withContext Pair(true, inserted)
            }
            return@withContext Pair(false, 0)
        }
    }
}
