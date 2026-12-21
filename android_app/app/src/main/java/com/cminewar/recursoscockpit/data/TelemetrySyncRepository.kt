package com.cminewar.recursoscockpit.data

import android.content.Context
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.time.Instant
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.TimeUnit
import kotlin.math.abs
import kotlin.math.min
import kotlin.random.Random

/**
 * Contrato canónico compartido v1.0 entre la app Android y el Widget.
 * - Clave de caché: (schema_version, host_id, bucket_profile)
 * - Política stale-while-revalidate + ETag / 304 Not Modified
 * - Deduplicación de peticiones concurrentes por host_id
 * - Backoff exponencial con jitter ante errores de red / 429 / 5xx
 * - Umbral delta >= 1.5% o cambio de connection_state antes de redibujar widget
 */
enum class TelemetryLinkState(val wire: String) {
    LIVE("live"),
    STALE("stale"),
    OFFLINE("offline")
}

data class SeriesPointV1(val t: Double, val v: Double)

data class TelemetryMetricV1(
    val valuePct: Double?,
    val unit: String,
    val tempC: Double?,
    val usedBytes: Long?,
    val totalBytes: Long?,
    val cacheBytes: Long?,
    val rxBps: Long?,
    val txBps: Long?,
    val iface: String?,
    val state: String?,
    val series: List<SeriesPointV1>
)

data class TelemetrySnapshotV1(
    val schemaVersion: String,
    val hostId: String,
    val hostname: String,
    val timestampUtc: String,
    val seq: Long,
    val ttlMs: Long,
    val connectionState: TelemetryLinkState,
    val bucketProfile: String,
    val hardwareAvgPct: Double,
    val hardwareTempC: Double?,
    val networkRxBps: Long,
    val networkTxBps: Long,
    val networkLinkUp: Boolean,
    val networkLatencyMs: Double?,
    val metrics: Map<String, TelemetryMetricV1>,
    val etag: String?,
    val savedAtEpochMs: Long
) {
    fun resolveState(nowMs: Long = System.currentTimeMillis(), failed: Boolean = false): TelemetryLinkState {
        if (failed) return TelemetryLinkState.OFFLINE
        val parsedTsMs = try {
            Instant.parse(timestampUtc).toEpochMilli()
        } catch (_: Exception) {
            savedAtEpochMs
        }
        // Si fue revalidado por 304 Not Modified, usar savedAtEpochMs para no marcarlo STALE al instante
        val effectiveTsMs = maxOf(parsedTsMs, savedAtEpochMs)
        return if ((nowMs - effectiveTsMs) > ttlMs) TelemetryLinkState.STALE else TelemetryLinkState.LIVE
    }

    /** Umbral mínimo >= 1.5% o cambio de red/temperatura/latencia/estado antes de redibujar el widget. */
    fun exceedsWidgetDelta(previous: TelemetrySnapshotV1?): Boolean {
        if (previous == null) return true
        if (previous.connectionState != connectionState) return true
        if (abs(hardwareAvgPct - previous.hardwareAvgPct) >= 1.5) return true
        val cpuNow = metrics["cpu"]?.valuePct ?: 0.0
        val cpuPrev = previous.metrics["cpu"]?.valuePct ?: 0.0
        if (abs(cpuNow - cpuPrev) >= 1.5) return true
        val ramNow = metrics["ram"]?.valuePct ?: 0.0
        val ramPrev = previous.metrics["ram"]?.valuePct ?: 0.0
        if (abs(ramNow - ramPrev) >= 1.5) return true
        val gpuNow = metrics["gpu"]?.valuePct ?: 0.0
        val gpuPrev = previous.metrics["gpu"]?.valuePct ?: 0.0
        if (abs(gpuNow - gpuPrev) >= 1.5) return true
        if (previous.networkLinkUp != networkLinkUp) return true
        if (abs(networkRxBps - previous.networkRxBps) >= 64_000L) return true
        if (abs(networkTxBps - previous.networkTxBps) >= 64_000L) return true
        val tNow = hardwareTempC ?: 0.0
        val tPrev = previous.hardwareTempC ?: 0.0
        if (abs(tNow - tPrev) >= 2.0) return true
        val lNow = networkLatencyMs ?: 0.0
        val lPrev = previous.networkLatencyMs ?: 0.0
        if (abs(lNow - lPrev) >= 10.0) return true
        return false
    }

    fun toRawJson(): JSONObject {
        val hw = JSONObject().put("avg_usage_pct", hardwareAvgPct)
        if (hardwareTempC != null) hw.put("temp_c", hardwareTempC)
        val nw = JSONObject()
            .put("rx_bps", networkRxBps)
            .put("tx_bps", networkTxBps)
            .put("link_up", networkLinkUp)
        if (networkLatencyMs != null) nw.put("latency_ms", networkLatencyMs)
        val mObj = JSONObject()
        metrics.forEach { (k, v) ->
            val mo = JSONObject().put("unit", v.unit)
            if (v.valuePct != null) mo.put("value_pct", v.valuePct)
            if (v.tempC != null) mo.put("temp_c", v.tempC)
            if (v.usedBytes != null) mo.put("used_bytes", v.usedBytes)
            if (v.totalBytes != null) mo.put("total_bytes", v.totalBytes)
            if (v.cacheBytes != null) mo.put("cache_bytes", v.cacheBytes)
            if (v.rxBps != null) mo.put("rx_bps", v.rxBps)
            if (v.txBps != null) mo.put("tx_bps", v.txBps)
            if (v.iface != null) mo.put("iface", v.iface)
            if (v.state != null) mo.put("state", v.state)
            val sArr = JSONArray()
            v.series.forEach { pt ->
                sArr.put(JSONObject().put("t", pt.t).put("v", pt.v))
            }
            mo.put("series", sArr)
            mObj.put(k, mo)
        }
        return JSONObject()
            .put("schema_version", schemaVersion)
            .put("host_id", hostId)
            .put("hostname", hostname)
            .put("timestamp_utc", timestampUtc)
            .put("seq", seq)
            .put("ttl_ms", ttlMs)
            .put("connection_state", connectionState.wire)
            .put("bucket_profile", bucketProfile)
            .put("hardware_summary", hw)
            .put("network_summary", nw)
            .put("metrics", mObj)
    }

    companion object {
        const val SCHEMA_VERSION = "1.0"

        fun fromJson(obj: JSONObject, etag: String?, savedAtMs: Long = System.currentTimeMillis()): TelemetrySnapshotV1? {
            if (obj.optString("schema_version") != SCHEMA_VERSION) return null
            val hw = obj.optJSONObject("hardware_summary") ?: JSONObject()
            val nw = obj.optJSONObject("network_summary") ?: JSONObject()
            val mRaw = obj.optJSONObject("metrics") ?: JSONObject()
            val parsedMetrics = mutableMapOf<String, TelemetryMetricV1>()
            val keys = mRaw.keys()
            while (keys.hasNext()) {
                val k = keys.next()
                val mo = mRaw.optJSONObject(k) ?: continue
                val pts = mutableListOf<SeriesPointV1>()
                val arr = mo.optJSONArray("series")
                if (arr != null) {
                    for (i in 0 until arr.length()) {
                        val pt = arr.optJSONObject(i) ?: continue
                        pts.add(SeriesPointV1(pt.optDouble("t", 0.0), pt.optDouble("v", 0.0)))
                    }
                }
                parsedMetrics[k] = TelemetryMetricV1(
                    valuePct = if (mo.has("value_pct") && !mo.isNull("value_pct")) mo.optDouble("value_pct") else null,
                    unit = mo.optString("unit", "%"),
                    tempC = if (mo.has("temp_c") && !mo.isNull("temp_c")) mo.optDouble("temp_c") else null,
                    usedBytes = if (mo.has("used_bytes") && !mo.isNull("used_bytes")) mo.optLong("used_bytes") else null,
                    totalBytes = if (mo.has("total_bytes") && !mo.isNull("total_bytes")) mo.optLong("total_bytes") else null,
                    cacheBytes = if (mo.has("cache_bytes") && !mo.isNull("cache_bytes")) mo.optLong("cache_bytes") else null,
                    rxBps = if (mo.has("rx_bps") && !mo.isNull("rx_bps")) mo.optLong("rx_bps") else null,
                    txBps = if (mo.has("tx_bps") && !mo.isNull("tx_bps")) mo.optLong("tx_bps") else null,
                    iface = if (mo.has("iface") && !mo.isNull("iface")) mo.optString("iface") else null,
                    state = if (mo.has("state") && !mo.isNull("state")) mo.optString("state") else null,
                    series = pts
                )
            }
            val rawState = obj.optString("connection_state", "live")
            val state = TelemetryLinkState.values().firstOrNull { it.wire == rawState } ?: TelemetryLinkState.LIVE
            return TelemetrySnapshotV1(
                schemaVersion = SCHEMA_VERSION,
                hostId = obj.optString("host_id", "default"),
                hostname = obj.optString("hostname", "host"),
                timestampUtc = obj.optString("timestamp_utc", ""),
                seq = obj.optLong("seq", 0L),
                ttlMs = obj.optLong("ttl_ms", 5000L),
                connectionState = state,
                bucketProfile = obj.optString("bucket_profile", "full"),
                hardwareAvgPct = hw.optDouble("avg_usage_pct", 0.0),
                hardwareTempC = if (hw.has("temp_c") && !hw.isNull("temp_c")) hw.optDouble("temp_c") else null,
                networkRxBps = nw.optLong("rx_bps", 0L),
                networkTxBps = nw.optLong("tx_bps", 0L),
                networkLinkUp = nw.optBoolean("link_up", true),
                networkLatencyMs = if (nw.has("latency_ms") && !nw.isNull("latency_ms")) nw.optDouble("latency_ms") else null,
                metrics = parsedMetrics,
                etag = etag,
                savedAtEpochMs = savedAtMs
            )
        }
    }
}

object TelemetrySyncRepository {
    private const val CACHE_DIR_NAME = "telemetry_v1_cache"
    private val inFlightLocks = ConcurrentHashMap<String, Mutex>()
    private val memoryCache = ConcurrentHashMap<String, TelemetrySnapshotV1>()
    private val nextRetryAfterMs = ConcurrentHashMap<String, Long>()
    private val failureCounts = ConcurrentHashMap<String, Int>()

    private val client = OkHttpClient.Builder()
        .connectTimeout(4, TimeUnit.SECONDS)
        .readTimeout(6, TimeUnit.SECONDS)
        .build()

    private fun keyFor(hostId: String, profile: String): String {
        val safeHost = hostId.ifBlank { "default" }.replace(Regex("[^a-zA-Z0-9_-]"), "_")
        val safeProfile = if (profile == "widget") "widget" else "full"
        return "${TelemetrySnapshotV1.SCHEMA_VERSION}:$safeHost:$safeProfile"
    }

    private fun cacheDir(context: Context): File {
        val dir = File(context.applicationContext.filesDir, CACHE_DIR_NAME)
        if (!dir.exists()) dir.mkdirs()
        return dir
    }

    private fun cacheFile(context: Context, key: String): File {
        val fname = key.replace(":", "_") + ".json"
        return File(cacheDir(context), fname)
    }

    /** Purga cualquier caché de una schema_version anterior. */
    fun purgeObsoleteSchemas(context: Context) {
        val prefix = "${TelemetrySnapshotV1.SCHEMA_VERSION}_"
        cacheDir(context).listFiles()?.forEach { f ->
            if (!f.name.startsWith(prefix)) f.delete()
        }
    }

    fun readCached(context: Context, hostId: String = "default", profile: String = "full"): TelemetrySnapshotV1? {
        val key = keyFor(hostId, profile)
        memoryCache[key]?.let { return it.copy(connectionState = it.resolveState()) }
        return try {
            val f = cacheFile(context, key)
            if (!f.exists()) return null
            val env = JSONObject(f.readText())
            val snapObj = env.optJSONObject("snapshot") ?: return null
            val etag = env.optString("etag").ifBlank { null }
            val savedAt = env.optLong("saved_at_ms", System.currentTimeMillis())
            val parsed = TelemetrySnapshotV1.fromJson(snapObj, etag, savedAt) ?: return null
            memoryCache[key] = parsed
            parsed.copy(connectionState = parsed.resolveState())
        } catch (_: Exception) {
            null
        }
    }

    fun saveCached(context: Context, snap: TelemetrySnapshotV1) {
        val env = JSONObject()
            .put("etag", snap.etag ?: "")
            .put("saved_at_ms", snap.savedAtEpochMs)
            .put("snapshot", snap.toRawJson())
        val txt = env.toString()
        listOf(keyFor("default", snap.bucketProfile), keyFor(snap.hostId, snap.bucketProfile)).distinct().forEach { k ->
            memoryCache[k] = snap
            try {
                cacheFile(context, k).writeText(txt)
            } catch (_: Exception) {
            }
        }
    }

    /**
     * Sincronización deduplicada por host_id + ETag/304 + idempotencia por seq + backoff exponencial con jitter.
     */
    suspend fun fetchSnapshot(
        context: Context,
        baseUrl: String,
        deviceToken: String,
        hostId: String = "default",
        profile: String = "full",
        force: Boolean = false
    ): TelemetrySnapshotV1? = withContext(Dispatchers.IO) {
        val cleanBase = baseUrl.trimEnd('/')
        if (cleanBase.isBlank()) return@withContext readCached(context, hostId, profile)
        val safeProfile = if (profile == "widget") "widget" else "full"
        val key = keyFor(hostId, safeProfile)
        val lock = inFlightLocks.getOrPut(key) { Mutex() }

        lock.withLock {
            val now = System.currentTimeMillis()
            val retryAt = nextRetryAfterMs[key] ?: 0L
            val cached = readCached(context, hostId, safeProfile)
            if (!force && now < retryAt && cached != null) {
                return@withLock cached.copy(connectionState = cached.resolveState(now, failed = true))
            }

            try {
                val url = buildString {
                    append(cleanBase).append("/api/v1/telemetry/snapshot?bucket_profile=").append(safeProfile)
                    if (hostId != "default" && hostId.isNotBlank()) {
                        append("&host_id=").append(java.net.URLEncoder.encode(hostId, "UTF-8"))
                    }
                }
                val reqBuilder = Request.Builder().url(url).get()
                if (deviceToken.isNotBlank()) {
                    reqBuilder.header("X-Device-Token", deviceToken)
                    reqBuilder.header("Authorization", "Bearer $deviceToken")
                }
                cached?.etag?.let { reqBuilder.header("If-None-Match", it) }

                client.newCall(reqBuilder.build()).execute().use { resp ->
                    if (resp.code == 304 && cached != null) {
                        failureCounts[key] = 0
                        nextRetryAfterMs[key] = 0L
                        val live = cached.copy(connectionState = TelemetryLinkState.LIVE, savedAtEpochMs = now)
                        saveCached(context, live)
                        return@withLock live
                    }
                    if (!resp.isSuccessful) {
                        val fails = (failureCounts[key] ?: 0) + 1
                        failureCounts[key] = fails
                        val baseDelay = min(30_000L, 1_500L shl min(fails, 5))
                        nextRetryAfterMs[key] = now + baseDelay + Random.nextLong(100L, 600L)
                        return@withLock cached?.copy(connectionState = cached.resolveState(now, failed = true))
                    }
                    val body = resp.body?.string().orEmpty()
                    val obj = JSONObject(body)
                    val etag = resp.header("ETag")
                    val fresh = TelemetrySnapshotV1.fromJson(obj, etag, now)
                        ?: return@withLock cached
                    // Idempotencia: descartar secuencias viejas del mismo host
                    if (cached != null && cached.hostId == fresh.hostId && fresh.seq < cached.seq) {
                        return@withLock cached
                    }
                    failureCounts[key] = 0
                    nextRetryAfterMs[key] = 0L
                    saveCached(context, fresh.copy(connectionState = TelemetryLinkState.LIVE))
                    return@withLock fresh.copy(connectionState = TelemetryLinkState.LIVE)
                }
            } catch (_: Exception) {
                val fails = (failureCounts[key] ?: 0) + 1
                failureCounts[key] = fails
                val baseDelay = min(30_000L, 1_500L shl min(fails, 5))
                nextRetryAfterMs[key] = now + baseDelay + Random.nextLong(100L, 600L)
                return@withLock cached?.copy(connectionState = cached.resolveState(now, failed = true))
            }
        }
    }
}
