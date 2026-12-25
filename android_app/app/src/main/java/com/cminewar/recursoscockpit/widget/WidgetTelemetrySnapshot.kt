package com.cminewar.recursoscockpit.widget

import org.json.JSONArray
import org.json.JSONObject
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.roundToInt

enum class WidgetLinkState {
    LIVE,
    STALE,
    OFFLINE,
    PAUSED_POWER_SAVE
}

data class WidgetTelemetrySnapshot(
    val capturedEpochMs: Long,
    val hostname: String,
    val linkMode: String,
    val networkSourceLabel: String,
    val cpuPercent: Float,
    val cpuTempC: Float?,
    val cpuPowerW: Float?,
    val gpuAvailable: Boolean,
    val gpuPercent: Float,
    val gpuVramPercent: Float?,
    val gpuTempC: Float?,
    val ramActivePercent: Float,
    val ramCachedPercent: Float,
    val ramSwapPercent: Float,
    val ramUsedBytes: Long,
    val ramTotalBytes: Long,
    val zramActive: Boolean,
    val lanRxBps: Double,
    val lanTxBps: Double,
    val wanRxBps: Double,
    val wanTxBps: Double,
    val lanLatencyMs: Float?,
    val wanLatencyMs: Float?,
    val cpuSeries: List<Float>,
    val gpuSeries: List<Float>,
    val ramActiveSeries: List<Float>,
    val ramTotalSeries: List<Float>,
    val lanRxSeriesMbps: List<Float>,
    val lanTxSeriesMbps: List<Float>
) {
    val consolidatedHardwarePercent: Float
        get() {
            var sum = cpuPercent + ramActivePercent
            var count = 2
            if (gpuAvailable) {
                sum += gpuPercent
                count += 1
            }
            return (sum / count).coerceIn(0f, 100f)
        }

    val consolidatedNetBps: Double
        get() = max(0.0, lanRxBps + lanTxBps + wanRxBps + wanTxBps)

    val consolidatedLanBps: Double
        get() = max(0.0, lanRxBps + lanTxBps)

    val consolidatedWanBps: Double
        get() = max(0.0, wanRxBps + wanTxBps)

    fun exceedsDeltaFrom(previous: WidgetTelemetrySnapshot?): Boolean {
        if (previous == null) return true
        if (hostname != previous.hostname || linkMode != previous.linkMode) return true
        if (networkSourceLabel != previous.networkSourceLabel) return true
        if (abs(cpuPercent - previous.cpuPercent) >= 1.5f) return true
        if (gpuAvailable != previous.gpuAvailable) return true
        if (gpuAvailable && abs(gpuPercent - previous.gpuPercent) >= 1.5f) return true
        if (abs(ramActivePercent - previous.ramActivePercent) >= 1.0f) return true
        if (abs(ramCachedPercent - previous.ramCachedPercent) >= 2.0f) return true
        if (abs(ramSwapPercent - previous.ramSwapPercent) >= 1.0f) return true
        val prevLat = previous.lanLatencyMs ?: -1f
        val curLat = lanLatencyMs ?: -1f
        if (abs(curLat - prevLat) >= 2.0f) return true
        val prevNet = previous.consolidatedNetBps
        val curNet = consolidatedNetBps
        if (abs(curNet - prevNet) >= max(102_400.0, prevNet * 0.05)) return true
        return seriesFingerprint() != previous.seriesFingerprint()
    }

    fun seriesFingerprint(): Int {
        fun quant(list: List<Float>): Int =
            list.takeLast(24).fold(17) { acc, v -> 31 * acc + (v * 2f).roundToInt() }
        var h = quant(cpuSeries)
        h = 31 * h + if (gpuAvailable) quant(gpuSeries) else 0
        h = 31 * h + quant(ramActiveSeries)
        h = 31 * h + quant(ramTotalSeries)
        h = 31 * h + quant(lanRxSeriesMbps)
        h = 31 * h + quant(lanTxSeriesMbps)
        return h
    }

    fun toJson(): JSONObject {
        fun arr(list: List<Float>): JSONArray = JSONArray().apply {
            for (v in list.takeLast(32)) {
                put(if (v.isNaN() || v.isInfinite()) 0.0 else v.toDouble())
            }
        }
        return JSONObject().apply {
            put("schema_version", 1)
            put("captured_epoch_ms", capturedEpochMs)
            put("hostname", hostname)
            put("link_mode", linkMode)
            put("network_source_label", networkSourceLabel)
            put("cpu_percent", cpuPercent.toDouble())
            cpuTempC?.let { put("cpu_temp_c", it.toDouble()) }
            cpuPowerW?.let { put("cpu_power_w", it.toDouble()) }
            put("gpu_available", gpuAvailable)
            put("gpu_percent", gpuPercent.toDouble())
            gpuVramPercent?.let { put("gpu_vram_percent", it.toDouble()) }
            gpuTempC?.let { put("gpu_temp_c", it.toDouble()) }
            put("ram_active_percent", ramActivePercent.toDouble())
            put("ram_cached_percent", ramCachedPercent.toDouble())
            put("ram_swap_percent", ramSwapPercent.toDouble())
            put("ram_used_bytes", ramUsedBytes)
            put("ram_total_bytes", ramTotalBytes)
            put("zram_active", zramActive)
            put("lan_rx_bps", lanRxBps)
            put("lan_tx_bps", lanTxBps)
            put("wan_rx_bps", wanRxBps)
            put("wan_tx_bps", wanTxBps)
            lanLatencyMs?.let { put("lan_latency_ms", it.toDouble()) }
            wanLatencyMs?.let { put("wan_latency_ms", it.toDouble()) }
            put("cpu_series", arr(cpuSeries))
            put("gpu_series", arr(gpuSeries))
            put("ram_active_series", arr(ramActiveSeries))
            put("ram_total_series", arr(ramTotalSeries))
            put("lan_rx_series_mbps", arr(lanRxSeriesMbps))
            put("lan_tx_series_mbps", arr(lanTxSeriesMbps))
        }
    }

    companion object {
        private fun JSONObject.optFloatOrNull(key: String): Float? {
            if (!has(key) || isNull(key)) return null
            val v = optDouble(key, Double.NaN)
            return if (v.isNaN() || v.isInfinite()) null else v.toFloat()
        }

        private fun readSeries(arr: JSONArray?, multiplier: Float = 1f): List<Float> {
            if (arr == null || arr.length() == 0) return emptyList()
            val start = (arr.length() - 32).coerceAtLeast(0)
            val out = ArrayList<Float>(arr.length() - start)
            for (i in start until arr.length()) {
                val raw = arr.optDouble(i, Double.NaN)
                val v = if (raw.isNaN() || raw.isInfinite()) 0f else (raw.toFloat() * multiplier).coerceAtLeast(0f)
                out.add(v)
            }
            return out
        }

        /** Compatible tanto con GET /api/metrics?scope=widget como con /api/metrics completo. */
        fun fromMetricsJson(obj: JSONObject, linkMode: String): WidgetTelemetrySnapshot {
            val sysObj = obj.optJSONObject("system")
            val cpuObj = obj.optJSONObject("cpu")
            val gpuObj = obj.optJSONObject("gpu")
            val ramObj = obj.optJSONObject("ram")
            val netObj = obj.optJSONObject("net") ?: obj.optJSONObject("network")
            val wsObj = obj.optJSONObject("wifi_summary")
            val histObj = obj.optJSONObject("history")

            val capturedMs = obj.optLong("captured_epoch_ms", 0L).takeIf { it > 0L }
                ?: System.currentTimeMillis()
            val hostname = sysObj?.optString("hostname", "")?.trim().orEmpty()
            val netSrc = wsObj?.optString("lan_traffic_source", "")?.ifBlank {
                wsObj.optString("router_traffic_source", "")
            }?.trim().orEmpty()

            val cpuPct = (cpuObj?.optDouble("usage_percent", 0.0) ?: 0.0).toFloat().coerceIn(0f, 100f)
            val cpuTemp = cpuObj?.optFloatOrNull("temp_c")
            val cpuPower = cpuObj?.optFloatOrNull("power_watts")

            val gpuAvail = gpuObj?.optBoolean("available", false) == true ||
                gpuObj?.optBoolean("active", false) == true
            val gpuPct = if (gpuAvail) {
                (gpuObj?.optDouble("gpu_util_percent", gpuObj.optDouble("usage_percent", 0.0)) ?: 0.0)
                    .toFloat().coerceIn(0f, 100f)
            } else 0f
            val gpuVram = if (gpuAvail) gpuObj?.optFloatOrNull("vram_percent") else null
            val gpuTemp = if (gpuAvail) gpuObj?.optFloatOrNull("temp_c") else null

            val ramPct = (ramObj?.optDouble("percent", 0.0) ?: 0.0).toFloat().coerceIn(0f, 100f)
            val ramCached = (ramObj?.optDouble("cached_percent", 0.0) ?: 0.0).toFloat().coerceIn(0f, 100f)
            val ramSwap = (ramObj?.optDouble("swap_percent", 0.0) ?: 0.0).toFloat().coerceIn(0f, 100f)
            val ramUsed = ramObj?.optLong("used_bytes", 0L)?.coerceAtLeast(0L) ?: 0L
            val ramTotal = ramObj?.optLong("total_bytes", 0L)?.coerceAtLeast(0L) ?: 0L
            val zramActive = ramObj?.optBoolean("zram_active", false) == true

            val routerAvail = wsObj?.optBoolean("router_wan_available", false) == true
            val lanRx = if (routerAvail) (wsObj?.optDouble("router_lan_rx_bytes_sec", 0.0) ?: 0.0).coerceAtLeast(0.0) else 0.0
            val lanTx = if (routerAvail) (wsObj?.optDouble("router_lan_tx_bytes_sec", 0.0) ?: 0.0).coerceAtLeast(0.0) else 0.0
            val wanRx = if (routerAvail) (wsObj?.optDouble("router_wan_rx_bytes_sec", 0.0) ?: 0.0).coerceAtLeast(0.0) else 0.0
            val wanTx = if (routerAvail) (wsObj?.optDouble("router_wan_tx_bytes_sec", 0.0) ?: 0.0).coerceAtLeast(0.0) else 0.0

            var lanLat = netObj?.optFloatOrNull("lan_latency_ms")
            var wanLat = netObj?.optFloatOrNull("wan_latency_ms")
            if (lanLat == null || wanLat == null) {
                val targets = netObj?.optJSONObject("ping_latency")?.optJSONArray("targets")
                if (targets != null) {
                    for (i in 0 until targets.length()) {
                        val t = targets.optJSONObject(i) ?: continue
                        val kind = t.optString("kind", "").lowercase()
                        val ms = t.optFloatOrNull("last_ms") ?: t.optFloatOrNull("avg_ms") ?: continue
                        if (kind == "gateway" && lanLat == null) lanLat = ms
                        if ((kind == "dns" || kind == "external") && wanLat == null) wanLat = ms
                    }
                }
            }

            // En server.py, history.net_* viene en MB/s -> multiplicar por 8 para Mb/s
            val unit = obj.optString("history_net_unit", "MB/s").lowercase()
            val netMult = when {
                unit.contains("mb/s") -> 8f
                unit.contains("bytes") -> (8.0 / 1_000_000.0).toFloat()
                else -> 8f
            }

            return WidgetTelemetrySnapshot(
                capturedEpochMs = capturedMs,
                hostname = hostname,
                linkMode = linkMode,
                networkSourceLabel = netSrc,
                cpuPercent = cpuPct,
                cpuTempC = cpuTemp,
                cpuPowerW = cpuPower,
                gpuAvailable = gpuAvail,
                gpuPercent = gpuPct,
                gpuVramPercent = gpuVram,
                gpuTempC = gpuTemp,
                ramActivePercent = ramPct,
                ramCachedPercent = ramCached,
                ramSwapPercent = ramSwap,
                ramUsedBytes = ramUsed,
                ramTotalBytes = ramTotal,
                zramActive = zramActive,
                lanRxBps = lanRx,
                lanTxBps = lanTx,
                wanRxBps = wanRx,
                wanTxBps = wanTx,
                lanLatencyMs = lanLat,
                wanLatencyMs = wanLat,
                cpuSeries = readSeries(histObj?.optJSONArray("cpu")),
                gpuSeries = readSeries(histObj?.optJSONArray("gpu")),
                ramActiveSeries = readSeries(histObj?.optJSONArray("ram")),
                ramTotalSeries = readSeries(histObj?.optJSONArray("ram_total")),
                lanRxSeriesMbps = readSeries(histObj?.optJSONArray("net_lan_rx"), netMult),
                lanTxSeriesMbps = readSeries(histObj?.optJSONArray("net_lan_tx"), netMult)
            )
        }

        fun fromJson(obj: JSONObject): WidgetTelemetrySnapshot {
            return WidgetTelemetrySnapshot(
                capturedEpochMs = obj.optLong("captured_epoch_ms", 0L),
                hostname = obj.optString("hostname", ""),
                linkMode = obj.optString("link_mode", "OFFLINE"),
                networkSourceLabel = obj.optString("network_source_label", ""),
                cpuPercent = obj.optDouble("cpu_percent", 0.0).toFloat().coerceIn(0f, 100f),
                cpuTempC = obj.optFloatOrNull("cpu_temp_c"),
                cpuPowerW = obj.optFloatOrNull("cpu_power_w"),
                gpuAvailable = obj.optBoolean("gpu_available", false),
                gpuPercent = obj.optDouble("gpu_percent", 0.0).toFloat().coerceIn(0f, 100f),
                gpuVramPercent = obj.optFloatOrNull("gpu_vram_percent"),
                gpuTempC = obj.optFloatOrNull("gpu_temp_c"),
                ramActivePercent = obj.optDouble("ram_active_percent", 0.0).toFloat().coerceIn(0f, 100f),
                ramCachedPercent = obj.optDouble("ram_cached_percent", 0.0).toFloat().coerceIn(0f, 100f),
                ramSwapPercent = obj.optDouble("ram_swap_percent", 0.0).toFloat().coerceIn(0f, 100f),
                ramUsedBytes = obj.optLong("ram_used_bytes", 0L).coerceAtLeast(0L),
                ramTotalBytes = obj.optLong("ram_total_bytes", 0L).coerceAtLeast(0L),
                zramActive = obj.optBoolean("zram_active", false),
                lanRxBps = obj.optDouble("lan_rx_bps", 0.0).coerceAtLeast(0.0),
                lanTxBps = obj.optDouble("lan_tx_bps", 0.0).coerceAtLeast(0.0),
                wanRxBps = obj.optDouble("wan_rx_bps", 0.0).coerceAtLeast(0.0),
                wanTxBps = obj.optDouble("wan_tx_bps", 0.0).coerceAtLeast(0.0),
                lanLatencyMs = obj.optFloatOrNull("lan_latency_ms"),
                wanLatencyMs = obj.optFloatOrNull("wan_latency_ms"),
                cpuSeries = readSeries(obj.optJSONArray("cpu_series")),
                gpuSeries = readSeries(obj.optJSONArray("gpu_series")),
                ramActiveSeries = readSeries(obj.optJSONArray("ram_active_series")),
                ramTotalSeries = readSeries(obj.optJSONArray("ram_total_series")),
                lanRxSeriesMbps = readSeries(obj.optJSONArray("lan_rx_series_mbps")),
                lanTxSeriesMbps = readSeries(obj.optJSONArray("lan_tx_series_mbps"))
            )
        }
    }
}
