package com.cminewar.recursoscockpit.ui

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.cminewar.recursoscockpit.BuildConfig
import com.cminewar.recursoscockpit.data.ApiService
import com.cminewar.recursoscockpit.data.ConnectionMode
import com.cminewar.recursoscockpit.data.GithubAndroidReleaseInfo
import com.cminewar.recursoscockpit.data.SecurePreferences
import com.cminewar.recursoscockpit.i18n.I18nDictionary
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import org.json.JSONArray
import org.json.JSONObject
import java.net.URLEncoder

private fun JSONArray?.toObjectList(): List<JSONObject> {
    if (this == null) return emptyList()
    val out = ArrayList<JSONObject>(length())
    for (i in 0 until length()) {
        optJSONObject(i)?.let { out.add(it) }
    }
    return out
}

private fun JSONArray?.toFloatList(): List<Float> {
    if (this == null) return emptyList()
    val out = ArrayList<Float>(length())
    for (i in 0 until length()) {
        val v = optDouble(i, Double.NaN)
        if (!v.isNaN() && !v.isInfinite()) out.add(v.toFloat())
    }
    return out
}

private fun JSONArray?.toStringList(): List<String> {
    if (this == null) return emptyList()
    val out = ArrayList<String>(length())
    for (i in 0 until length()) {
        val s = optString(i, "").trim()
        if (s.isNotEmpty()) out.add(s)
    }
    return out
}

private fun formatUptimeNative(sec: Long): String {
    if (sec <= 0L) return "—"
    val d = sec / 86400
    val h = (sec % 86400) / 3600
    val m = (sec % 3600) / 60
    return when {
        d > 0 -> "${d}d ${h}h ${m}m"
        h > 0 -> "${h}h ${m}m"
        else -> "${m}m"
    }
}

private fun urlEnc(s: String): String = try {
    URLEncoder.encode(s, "UTF-8")
} catch (_: Exception) {
    s
}

private fun resolveDecoupledClientVersion(vararg candidates: String?): String {
    for (raw in candidates) {
        val clean = raw?.trim()?.removePrefix("v")?.removePrefix("V") ?: ""
        if (clean.isBlank() || clean == "0.0.0") continue
        val maj = clean.split(".").firstOrNull()?.toIntOrNull() ?: 0
        if (maj >= 10) continue
        return clean
    }
    return BuildConfig.VERSION_NAME.trim().removePrefix("v").removePrefix("V")
}

@Composable
private fun NativeSubTabRow(
    tabs: List<Pair<String, String>>,
    selected: String,
    onSelect: (String) -> Unit
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .horizontalScroll(rememberScrollState())
            .padding(horizontal = 16.dp, vertical = 8.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        tabs.forEach { (id, label) ->
            FilterChip(
                selected = selected == id,
                onClick = { onSelect(id) },
                label = { Text(label, maxLines = 1) }
            )
        }
    }
}

@Composable
private fun InfoMetricRow(label: String, value: String) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 4.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Text(
            text = label,
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.weight(1f)
        )
        Spacer(Modifier.width(8.dp))
        Text(
            text = value,
            fontFamily = FontFamily.Monospace,
            fontWeight = FontWeight.SemiBold,
            fontSize = 12.sp,
            color = MaterialTheme.colorScheme.onSurface,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis
        )
    }
}

// =========================================================================
// 1. INICIO (RESUMEN EJECUTIVO)
// =========================================================================
@Composable
fun NativeOverviewTab(
    rawMetrics: JSONObject?,
    cpuHistory: List<Float>,
    ramHistory: List<Float>,
    wanRxHistory: List<Float>,
    wanTxHistory: List<Float>,
    connectionMode: ConnectionMode,
    activeUrl: String,
    isDark: Boolean,
    onNavigateSection: (Int, String?) -> Unit
) {
    val ctx = LocalContext.current
    val cpu = rawMetrics?.optJSONObject("cpu")
    val ram = rawMetrics?.optJSONObject("ram")
    val gpu = rawMetrics?.optJSONObject("gpu")
    val sys = rawMetrics?.optJSONObject("system")
    val net = rawMetrics?.optJSONObject("net") ?: rawMetrics?.optJSONObject("network")
    val sec = rawMetrics?.optJSONObject("security")
    val f2b = sec?.optJSONObject("fail2ban")
    val pih = sec?.optJSONObject("pihole")
    val wifiSum = rawMetrics?.optJSONObject("wifi_summary")
    val sysErrs = rawMetrics?.optJSONObject("system_errors")
    val disks = rawMetrics?.optJSONArray("disks").toObjectList()

    val cpuPct = (cpu?.optDouble("usage_percent", 0.0) ?: 0.0).toFloat()
    val cpuTemp = cpu?.optDouble("temp_c", Double.NaN) ?: Double.NaN
    val cpuCores = cpu?.optInt("logical_cores", 0) ?: 0

    val ramPct = (ram?.optDouble("percent", 0.0) ?: 0.0).toFloat()
    val ramUsedBytes = ram?.optDouble("used_bytes", 0.0) ?: 0.0
    val ramTotalBytes = ram?.optDouble("total_bytes", 0.0) ?: 0.0

    val gpuAvail = gpu?.optBoolean("available", false) == true || gpu?.optBoolean("active", false) == true
    val gpuPct = if (gpuAvail) {
        (gpu?.optDouble("gpu_util_percent", gpu.optDouble("usage_percent", 0.0)) ?: 0.0).toFloat()
    } else 0f
    val gpuTemp = gpu?.optDouble("temp_c", gpu.optDouble("temperature", Double.NaN)) ?: Double.NaN

    val rootDisk = disks.firstOrNull { it.optString("mountpoint") == "/" } ?: disks.firstOrNull()
    val diskPct = (rootDisk?.optDouble("percent", 0.0) ?: 0.0).toFloat()
    val diskFreeBytes = rootDisk?.optDouble("free_bytes", 0.0) ?: 0.0

    val wanRx = net?.optDouble("wan_rx_bytes_sec", net.optDouble("rx_bytes_sec", 0.0)) ?: 0.0
    val wanTx = net?.optDouble("wan_tx_bytes_sec", net.optDouble("tx_bytes_sec", 0.0)) ?: 0.0
    val lanRx = net?.optDouble("lan_rx_bytes_sec", 0.0) ?: 0.0
    val lanTx = net?.optDouble("lan_tx_bytes_sec", 0.0) ?: 0.0

    val hostname = sys?.optString("hostname", "Servidor") ?: "Servidor"
    val osStr = sys?.optString("os", "") ?: ""
    val uptimeStr = sys?.optString("uptime_str", "")?.takeIf { it.isNotBlank() }
        ?: formatUptimeNative(sys?.optLong("uptime_seconds", 0L) ?: 0L)
    val kernel = sys?.optString("kernel", "") ?: ""
    val bannedCount = f2b?.optInt("total_banned", f2b.optJSONArray("banned_details")?.length() ?: f2b.optJSONArray("banned_ips")?.length() ?: 0) ?: 0
    val piholePct = pih?.optDouble("percent_blocked", pih.optDouble("ads_percentage_today", 0.0)) ?: 0.0
    val lanOnline = wifiSum?.optInt("online_clients", -1)?.takeIf { it >= 0 }
        ?: rawMetrics?.optJSONArray("wifi_clients")?.length() ?: 0
    val totalErrors = sysErrs?.optInt("total_errors", 0) ?: 0
    val pingTargets = net?.optJSONObject("ping_latency")?.optJSONArray("targets").toObjectList()
    val firstPing = pingTargets.firstOrNull()
    val modeTag = if (connectionMode == ConnectionMode.CONNECTED_WAN) "WAN HTTPS" else "LAN Directa"

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        // Cabecera ejecutiva
        ElevatedCard(modifier = Modifier.fillMaxWidth(), shape = MaterialTheme.shapes.extraLarge) {
            Column(modifier = Modifier.padding(16.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = hostname,
                            style = MaterialTheme.typography.titleLarge,
                            fontWeight = FontWeight.Bold
                        )
                        Text(
                            text = "${activeUrl.removePrefix("https://").removePrefix("http://")} · $modeTag",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            fontFamily = FontFamily.Monospace
                        )
                    }
                    AssistChip(
                        onClick = { onNavigateSection(4, "updates") },
                        label = { Text(uptimeStr, fontFamily = FontFamily.Monospace, fontSize = 11.sp) }
                    )
                }
                val osLine = listOf(osStr, kernel).filter { it.isNotBlank() }.joinToString(" · ")
                if (osLine.isNotBlank()) {
                    Spacer(Modifier.height(6.dp))
                    Text(
                        text = osLine,
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                }
            }
        }

        // Banner de alertas/fallos del sistema si hay incidencias activas
        if (totalErrors > 0) {
            ElevatedCard(
                onClick = { onNavigateSection(4, "console") },
                modifier = Modifier.fillMaxWidth(),
                colors = CardDefaults.elevatedCardColors(
                    containerColor = MaterialTheme.colorScheme.errorContainer
                )
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth().padding(14.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    Icon(Icons.Default.Warning, contentDescription = null, tint = MaterialTheme.colorScheme.onErrorContainer)
                    Column(Modifier.weight(1f)) {
                        Text(
                            "$totalErrors incidencias activas en el sistema",
                            style = MaterialTheme.typography.titleSmall,
                            color = MaterialTheme.colorScheme.onErrorContainer,
                            fontWeight = FontWeight.Bold
                        )
                        Text(
                            "Pulsa para revisar fallos, unidades systemd y diagnóstico IA",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onErrorContainer
                        )
                    }
                    Icon(Icons.Default.ChevronRight, contentDescription = null, tint = MaterialTheme.colorScheme.onErrorContainer)
                }
            }
        }

        // Rejilla 2x2 de KPIs radiales (con acceso directo a cada subpestaña de Equipo)
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            Box(Modifier.weight(1f)) {
                NativeRadialGauge(
                    title = "CPU",
                    percent = cpuPct,
                    valueText = String.format("%.0f%%", cpuPct),
                    subtitle = if (!cpuTemp.isNaN()) String.format("%.0f°C", cpuTemp) else "$cpuCores hilos",
                    statusText = if (cpuPct >= 85f) "Alta" else if (cpuPct >= 65f) "Media" else "Óptima",
                    isDark = isDark,
                    modifier = Modifier.fillMaxWidth()
                )
            }
            Box(Modifier.weight(1f)) {
                NativeRadialGauge(
                    title = "RAM",
                    percent = ramPct,
                    valueText = String.format("%.0f%%", ramPct),
                    subtitle = if (ramTotalBytes > 0) "${fmtBytesNative(ramUsedBytes)}/${fmtBytesNative(ramTotalBytes)}" else "—",
                    statusText = if (ramPct >= 85f) "Saturada" else "Normal",
                    isDark = isDark,
                    modifier = Modifier.fillMaxWidth()
                )
            }
        }
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            Box(Modifier.weight(1f)) {
                NativeRadialGauge(
                    title = "GPU",
                    percent = gpuPct,
                    valueText = if (gpuAvail) String.format("%.0f%%", gpuPct) else "—",
                    subtitle = if (gpuAvail && !gpuTemp.isNaN()) String.format("%.0f°C", gpuTemp) else "Sin carga",
                    statusText = if (gpuAvail) (if (gpuPct >= 85f) "Alta" else "Activa") else "Inactiva",
                    isDark = isDark,
                    level = if (gpuAvail) levelForPercent(gpuPct) else "info",
                    modifier = Modifier.fillMaxWidth()
                )
            }
            Box(Modifier.weight(1f)) {
                NativeRadialGauge(
                    title = I18nDictionary.t(ctx, "nav.storage", "Disco"),
                    percent = diskPct,
                    valueText = String.format("%.0f%%", diskPct),
                    subtitle = if (diskFreeBytes > 0) "${fmtBytesNative(diskFreeBytes)} libres" else "—",
                    statusText = if (diskPct >= 88f) "Lleno" else "Saludable",
                    isDark = isDark,
                    modifier = Modifier.fillMaxWidth()
                )
            }
        }

        // Gráficas en vivo
        NativeAreaChart(
            title = "CPU y Memoria en vivo",
            seriesA = cpuHistory,
            seriesB = ramHistory,
            unit = "%",
            labelA = "CPU ${String.format("%.1f%%", cpuPct)}",
            labelB = "RAM ${String.format("%.1f%%", ramPct)}",
            fixedMax = 100f,
            isDark = isDark
        )
        NativeAreaChart(
            title = "Tráfico WAN en vivo",
            seriesA = wanRxHistory,
            seriesB = wanTxHistory,
            unit = "B/s",
            labelA = "↓ ${fmtSpeedNative(wanRx)}",
            labelB = "↑ ${fmtSpeedNative(wanTx)}",
            isDark = isDark,
            primaryLevel = "info",
            secondaryLevel = "secondary"
        )

        // Resumen operativo de red, latencia y seguridad
        ElevatedCard(modifier = Modifier.fillMaxWidth(), shape = MaterialTheme.shapes.large) {
            Column(modifier = Modifier.padding(14.dp)) {
                Text("Estado operativo", style = MaterialTheme.typography.titleSmall)
                Spacer(Modifier.height(6.dp))
                InfoMetricRow("WAN (Bajada / Subida)", "↓ ${fmtSpeedNative(wanRx)} · ↑ ${fmtSpeedNative(wanTx)}")
                InfoMetricRow("LAN Local", "↓ ${fmtSpeedNative(lanRx)} · ↑ ${fmtSpeedNative(lanTx)}")
                if (firstPing != null) {
                    val pMs = firstPing.optDouble("last_ms", Double.NaN)
                    if (!pMs.isNaN()) {
                        InfoMetricRow(
                            "Latencia (${firstPing.optString("label", firstPing.optString("ip", "Ping"))})",
                            String.format("%.1f ms · Jitter %.1f ms", pMs, firstPing.optDouble("jitter_ms", 0.0))
                        )
                    }
                }
                InfoMetricRow("Dispositivos LAN activos", "$lanOnline")
                InfoMetricRow("Fail2ban (IPs bloqueadas)", "$bannedCount")
                InfoMetricRow("Pi-hole (bloqueo DNS)", String.format("%.1f%%", piholePct))
                Spacer(Modifier.height(10.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilledTonalButton(onClick = { onNavigateSection(1, "cpu") }, modifier = Modifier.weight(1f)) {
                        Text("Equipo", maxLines = 1)
                    }
                    FilledTonalButton(onClick = { onNavigateSection(2, "traffic") }, modifier = Modifier.weight(1f)) {
                        Text("Red", maxLines = 1)
                    }
                    FilledTonalButton(onClick = { onNavigateSection(3, "processes") }, modifier = Modifier.weight(1f)) {
                        Text("Programas", maxLines = 1)
                    }
                }
            }
        }
    }
}

// =========================================================================
// 2. EQUIPO (CPU / RAM / GPU / ALMACENAMIENTO + VENTANAS HISTÓRICAS SQLITE)
// =========================================================================
@Composable
fun NativeEquipmentTab(
    apiService: ApiService,
    activeUrl: String,
    rawMetrics: JSONObject?,
    selectedSubTab: String,
    onSelectSubTab: (String) -> Unit,
    cpuHistory: List<Float>,
    ramHistory: List<Float>,
    gpuHistory: List<Float>,
    diskReadHistory: List<Float>,
    diskWriteHistory: List<Float>,
    isDark: Boolean
) {
    var windowSec by remember { mutableIntStateOf(3600) }
    var dbCpuHist by remember { mutableStateOf<List<Float>>(emptyList()) }
    var dbRamHist by remember { mutableStateOf<List<Float>>(emptyList()) }
    var dbGpuHist by remember { mutableStateOf<List<Float>>(emptyList()) }
    var dbDiskRHist by remember { mutableStateOf<List<Float>>(emptyList()) }
    var dbDiskWHist by remember { mutableStateOf<List<Float>>(emptyList()) }

    LaunchedEffect(activeUrl, selectedSubTab, windowSec) {
        if (activeUrl.isNotBlank()) {
            val (obj, _) = apiService.apiGetJson(activeUrl, "/api/metrics/history?window_sec=$windowSec&limit=180")
            val ser = obj?.optJSONObject("series")
            if (ser != null) {
                dbCpuHist = ser.optJSONArray("cpu").toFloatList()
                dbRamHist = ser.optJSONArray("ram").toFloatList()
                dbGpuHist = ser.optJSONArray("gpu").toFloatList()
                dbDiskRHist = ser.optJSONArray("disk_r").toFloatList()
                dbDiskWHist = ser.optJSONArray("disk_w").toFloatList()
            }
        }
    }

    val cpu = rawMetrics?.optJSONObject("cpu")
    val ram = rawMetrics?.optJSONObject("ram")
    val gpu = rawMetrics?.optJSONObject("gpu")
    val disks = rawMetrics?.optJSONArray("disks").toObjectList()
    val procs = rawMetrics?.optJSONArray("system_processes").toObjectList()

    val windowLabel = when (windowSec) {
        3600 -> "1h"
        21600 -> "6h"
        else -> "24h"
    }

    Column(modifier = Modifier.fillMaxSize()) {
        NativeSubTabRow(
            tabs = listOf("cpu" to "CPU", "ram" to "RAM", "gpu" to "GPU", "storage" to "Almacenamiento"),
            selected = selectedSubTab,
            onSelect = onSelectSubTab
        )
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp, vertical = 2.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text("Ventana histórica:", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            listOf(3600 to "1h", 21600 to "6h", 86400 to "24h").forEach { (secVal, lbl) ->
                FilterChip(
                    selected = windowSec == secVal,
                    onClick = { windowSec = secVal },
                    label = { Text(lbl, fontSize = 11.sp) }
                )
            }
        }
        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            when (selectedSubTab) {
                "cpu" -> {
                    val model = cpu?.optString("model", "Procesador") ?: "Procesador"
                    val pct = (cpu?.optDouble("usage_percent", 0.0) ?: 0.0).toFloat()
                    val freq = cpu?.optDouble("freq_mhz", 0.0) ?: 0.0
                    val temp = cpu?.optDouble("temp_c", Double.NaN) ?: Double.NaN
                    val phys = cpu?.optInt("physical_cores", 0) ?: 0
                    val logi = cpu?.optInt("logical_cores", 0) ?: 0
                    val load1 = cpu?.optDouble("load_1m", Double.NaN) ?: Double.NaN
                    val load5 = cpu?.optDouble("load_5m", Double.NaN) ?: Double.NaN
                    val load15 = cpu?.optDouble("load_15m", Double.NaN) ?: Double.NaN
                    val cores = (cpu?.optJSONArray("per_core_percent") ?: cpu?.optJSONArray("per_core")).toFloatList()
                    val sensors = cpu?.optJSONArray("thermal_sensors").toObjectList()

                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp)) {
                            Text(model, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                            Spacer(Modifier.height(6.dp))
                            InfoMetricRow("Carga total", String.format("%.1f%%", pct))
                            InfoMetricRow("Núcleos / Hilos", "$phys físicos / $logi lógicos")
                            if (freq > 0) InfoMetricRow("Frecuencia", String.format("%.0f MHz", freq))
                            if (!temp.isNaN()) InfoMetricRow("Temperatura", String.format("%.1f °C", temp))
                            if (!load1.isNaN()) {
                                val l5 = if (!load5.isNaN()) String.format(" · %.2f", load5) else ""
                                val l15 = if (!load15.isNaN()) String.format(" · %.2f", load15) else ""
                                InfoMetricRow("Load Avg (1/5/15m)", "${String.format("%.2f", load1)}$l5$l15")
                            }
                        }
                    }
                    NativeAreaChart(
                        title = "Histórico CPU (SQLite $windowLabel)",
                        seriesA = if (dbCpuHist.size >= 2) dbCpuHist else cpuHistory,
                        unit = "%",
                        fixedMax = 100f,
                        isDark = isDark
                    )
                    if (sensors.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp)) {
                                Text("Sensores térmicos (${sensors.size})", style = MaterialTheme.typography.titleSmall)
                                Spacer(Modifier.height(6.dp))
                                sensors.take(10).forEach { s ->
                                    InfoMetricRow(
                                        s.optString("label", "Sensor"),
                                        String.format("%.1f °C", s.optDouble("temp_c", 0.0))
                                    )
                                }
                            }
                        }
                    }
                    if (cores.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp)) {
                                Text("Carga por núcleo (${cores.size})", style = MaterialTheme.typography.titleSmall)
                                Spacer(Modifier.height(8.dp))
                                cores.take(32).forEachIndexed { idx, v ->
                                    NativeHorizontalBarRow(
                                        label = "Núcleo $idx",
                                        percent = v,
                                        rightText = String.format("%.0f%%", v),
                                        isDark = isDark
                                    )
                                }
                            }
                        }
                    }
                    val topCpu = procs.sortedByDescending { it.optDouble("cpu_norm_percent", it.optDouble("cpu_percent", 0.0)) }.take(6)
                    if (topCpu.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp)) {
                                Text("Procesos principales en CPU", style = MaterialTheme.typography.titleSmall)
                                Spacer(Modifier.height(6.dp))
                                topCpu.forEach { p ->
                                    val cPct = p.optDouble("cpu_norm_percent", p.optDouble("cpu_percent", 0.0)).toFloat()
                                    NativeHorizontalBarRow(
                                        label = "${p.optString("name", "proc")} (#${p.optInt("pid", 0)})",
                                        percent = cPct.coerceIn(0f, 100f),
                                        rightText = String.format("%.1f%%", cPct),
                                        isDark = isDark
                                    )
                                }
                            }
                        }
                    }
                }
                "ram" -> {
                    val pct = (ram?.optDouble("percent", 0.0) ?: 0.0).toFloat()
                    val usedB = ram?.optDouble("used_bytes", 0.0) ?: 0.0
                    val totalB = ram?.optDouble("total_bytes", 0.0) ?: 0.0
                    val freeB = ram?.optDouble("free_bytes", (totalB - usedB).coerceAtLeast(0.0)) ?: 0.0
                    val cachedB = ram?.optDouble("cached_bytes", 0.0) ?: 0.0
                    val buffersB = ram?.optDouble("buffers_bytes", 0.0) ?: 0.0
                    val swapPct = (ram?.optDouble("swap_percent", 0.0) ?: 0.0).toFloat()
                    val swapUsedB = ram?.optDouble("swap_used_bytes", 0.0) ?: 0.0
                    val swapTotalB = ram?.optDouble("swap_total_bytes", 0.0) ?: 0.0
                    val zram = ram?.optBoolean("zram_active", false) == true

                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp)) {
                            Text("Memoria física y Swap", style = MaterialTheme.typography.titleSmall)
                            Spacer(Modifier.height(8.dp))
                            NativeHorizontalBarRow(
                                "RAM Física",
                                pct,
                                "${fmtBytesNative(usedB)} / ${fmtBytesNative(totalB)} (${String.format("%.1f%%", pct)})",
                                isDark
                            )
                            if (swapTotalB > 0.0) {
                                NativeHorizontalBarRow(
                                    if (zram) "Swap / ZRAM activo" else "Swap",
                                    swapPct,
                                    "${fmtBytesNative(swapUsedB)} / ${fmtBytesNative(swapTotalB)}",
                                    isDark
                                )
                            }
                            Spacer(Modifier.height(6.dp))
                            InfoMetricRow("Libre / Disponible", fmtBytesNative(freeB))
                            if (cachedB > 0) InfoMetricRow("Caché del sistema", fmtBytesNative(cachedB))
                            if (buffersB > 0) InfoMetricRow("Buffers", fmtBytesNative(buffersB))
                        }
                    }
                    NativeAreaChart(
                        title = "Histórico RAM (SQLite $windowLabel)",
                        seriesA = if (dbRamHist.size >= 2) dbRamHist else ramHistory,
                        unit = "%",
                        fixedMax = 100f,
                        isDark = isDark,
                        primaryLevel = "info"
                    )
                    val topRam = procs.sortedByDescending { it.optDouble("mem_mb", it.optDouble("memory_mb", 0.0)) }.take(6)
                    if (topRam.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp)) {
                                Text("Procesos principales en RAM", style = MaterialTheme.typography.titleSmall)
                                Spacer(Modifier.height(6.dp))
                                val totalMb = (totalB / (1024.0 * 1024.0)).coerceAtLeast(1.0)
                                topRam.forEach { p ->
                                    val mMb = p.optDouble("mem_mb", p.optDouble("memory_mb", 0.0))
                                    NativeHorizontalBarRow(
                                        label = "${p.optString("name", "proc")} (#${p.optInt("pid", 0)})",
                                        percent = ((mMb / totalMb) * 100.0).toFloat().coerceIn(0f, 100f),
                                        rightText = String.format("%.0f MB", mMb),
                                        isDark = isDark,
                                        level = "info"
                                    )
                                }
                            }
                        }
                    }
                }
                "gpu" -> {
                    val avail = gpu?.optBoolean("available", false) == true || gpu?.optBoolean("active", false) == true
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp)) {
                            Text(gpu?.optString("name", "GPU") ?: "GPU", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                            val drv = gpu?.optString("driver", "") ?: ""
                            if (drv.isNotBlank()) {
                                Text("Driver $drv", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                            Spacer(Modifier.height(8.dp))
                            if (!avail) {
                                Text(
                                    "No se detectó GPU dedicada con telemetría activa en este servidor.",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            } else {
                                val util = (gpu?.optDouble("gpu_util_percent", gpu.optDouble("usage_percent", 0.0)) ?: 0.0).toFloat()
                                val vramUsed = gpu?.optDouble("vram_used_mb", gpu.optDouble("memory_used", 0.0)) ?: 0.0
                                val vramTot = gpu?.optDouble("vram_total_mb", gpu.optDouble("memory_total", 1.0)) ?: 1.0
                                val vramPct = (gpu?.optDouble("vram_percent", (vramUsed / vramTot.coerceAtLeast(1.0)) * 100.0) ?: 0.0).toFloat()
                                val temp = gpu?.optDouble("temp_c", gpu.optDouble("temperature", Double.NaN)) ?: Double.NaN
                                val power = gpu?.optDouble("power_watts", Double.NaN) ?: Double.NaN
                                val clk = gpu?.optInt("clock_graphics_mhz", 0) ?: 0

                                NativeHorizontalBarRow("Uso GPU", util, String.format("%.0f%%", util), isDark)
                                NativeHorizontalBarRow("VRAM", vramPct, String.format("%.0f / %.0f MB", vramUsed, vramTot), isDark, level = "info")
                                if (!temp.isNaN()) InfoMetricRow("Temperatura", String.format("%.0f °C", temp))
                                if (!power.isNaN()) InfoMetricRow("Consumo", String.format("%.1f W", power))
                                if (clk > 0) InfoMetricRow("Reloj gráficos", "$clk MHz")
                            }
                        }
                    }
                    if (avail) {
                        NativeAreaChart(
                            title = "Histórico GPU (SQLite $windowLabel)",
                            seriesA = if (dbGpuHist.size >= 2) dbGpuHist else gpuHistory,
                            unit = "%",
                            fixedMax = 100f,
                            isDark = isDark,
                            primaryLevel = "secondary"
                        )
                        val gProcs = gpu?.optJSONArray("processes").toObjectList()
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp)) {
                                Text("Procesos en GPU (${gProcs.size})", style = MaterialTheme.typography.titleSmall)
                                Spacer(Modifier.height(6.dp))
                                if (gProcs.isEmpty()) {
                                    Text("Sin procesos activos usando GPU.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                } else {
                                    gProcs.take(12).forEach { gp ->
                                        InfoMetricRow(
                                            "${gp.optString("name", "Proceso")} (PID ${gp.optInt("pid", 0)})",
                                            "${gp.optInt("vram_mb", 0)} MB"
                                        )
                                    }
                                }
                            }
                        }
                    }
                }
                "storage" -> {
                    NativeAreaChart(
                        title = "Actividad E/S de Discos ($windowLabel)",
                        seriesA = if (dbDiskRHist.size >= 2) dbDiskRHist else diskReadHistory,
                        seriesB = if (dbDiskWHist.size >= 2) dbDiskWHist else diskWriteHistory,
                        unit = "B/s",
                        labelA = "Lectura",
                        labelB = "Escritura",
                        isDark = isDark,
                        primaryLevel = "nominal",
                        secondaryLevel = "warning"
                    )
                    if (disks.isEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Text("Sin particiones reportadas.", modifier = Modifier.padding(16.dp))
                        }
                    } else {
                        disks.forEach { d ->
                            val label = d.optString("label", "").ifBlank { d.optString("mountpoint", "/") }
                            val mount = d.optString("mountpoint", "/")
                            val dev = d.optString("device", "")
                            val transport = d.optString("transport", d.optString("fstype", ""))
                            val pct = d.optDouble("percent", 0.0).toFloat()
                            val usedB = d.optDouble("used_bytes", 0.0)
                            val totB = d.optDouble("total_bytes", 0.0)
                            val freeB = d.optDouble("free_bytes", 0.0)
                            val readBps = d.optDouble("read_bytes_sec", 0.0)
                            val writeBps = d.optDouble("write_bytes_sec", 0.0)
                            val tempC = d.optDouble("temp_c", Double.NaN)
                            ElevatedCard(Modifier.fillMaxWidth()) {
                                Column(Modifier.padding(14.dp)) {
                                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                        Text(label, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                                        if (!tempC.isNaN()) {
                                            Text(String.format("%.0f °C", tempC), fontFamily = FontFamily.Monospace, fontSize = 11.sp)
                                        }
                                    }
                                    Text(
                                        listOf(dev, mount, transport).filter { it.isNotBlank() }.joinToString(" · "),
                                        style = MaterialTheme.typography.labelSmall,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                    Spacer(Modifier.height(6.dp))
                                    NativeHorizontalBarRow(
                                        label = "${fmtBytesNative(freeB)} libres",
                                        percent = pct,
                                        rightText = "${fmtBytesNative(usedB)} / ${fmtBytesNative(totB)} (${String.format("%.0f%%", pct)})",
                                        isDark = isDark
                                    )
                                    InfoMetricRow("E/S en vivo", "R ${fmtSpeedNative(readBps)} · W ${fmtSpeedNative(writeBps)}")
                                }
                            }
                        }
                    }
                }
            }
            Spacer(Modifier.height(16.dp))
        }
    }
}

// =========================================================================
// 3. RED (TRÁFICO + PING / SPEEDTEST / MAPA GEOIP + IA / FAIL2BAN / DNS / LAN + ROUTER)
// =========================================================================
@Composable
fun NativeNetworkTab(
    apiService: ApiService,
    activeUrl: String,
    rawMetrics: JSONObject?,
    selectedSubTab: String,
    onSelectSubTab: (String) -> Unit,
    wanRxHistory: List<Float>,
    wanTxHistory: List<Float>,
    lanRxHistory: List<Float>,
    lanTxHistory: List<Float>,
    isDark: Boolean,
    onToast: (String) -> Unit
) {
    val scope = rememberCoroutineScope()

    // Ping history state
    var pingHistSeries by remember { mutableStateOf<List<Float>>(emptyList()) }

    // Speedtest state
    var speedRunning by remember { mutableStateOf(false) }
    var speedStatus by remember { mutableStateOf<JSONObject?>(null) }
    var speedHistoryMeta by remember { mutableStateOf<JSONObject?>(null) }
    var speedHistory by remember { mutableStateOf<List<JSONObject>>(emptyList()) }

    // GeoIP & History state
    var geoConnections by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var geoServicesCatalog by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var geoCountriesCatalog by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var geoServerNode by remember { mutableStateOf<JSONObject?>(null) }
    var selectedGeoPeer by remember { mutableStateOf<JSONObject?>(null) }
    var geoDirFilter by remember { mutableStateOf("all") }
    var geoSearch by remember { mutableStateOf("") }
    var geoAiBusy by remember { mutableStateOf(false) }
    var geoAiResult by remember { mutableStateOf("") }

    // Security Fail2ban state
    var banIpInput by remember { mutableStateOf("") }
    var banJailInput by remember { mutableStateOf("sshd") }
    var f2bHistory by remember { mutableStateOf<List<JSONObject>>(emptyList()) }

    // DNS state
    var duckStatus by remember { mutableStateOf<JSONObject?>(null) }
    var duckLogs by remember { mutableStateOf<List<String>>(emptyList()) }
    var dnsTraffic by remember { mutableStateOf<JSONObject?>(null) }
    var dnsBusy by remember { mutableStateOf(false) }

    // LAN devices & Router SSH credentials state
    var lanDevicesDb by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var lanQuery by remember { mutableStateOf("") }
    var showRouterConfig by remember { mutableStateOf(false) }
    var routerIp by remember { mutableStateOf("") }
    var routerPort by remember { mutableStateOf("22") }
    var routerUser by remember { mutableStateOf("") }
    var routerPass by remember { mutableStateOf("") }
    var routerConfigured by remember { mutableStateOf(false) }
    var routerBusy by remember { mutableStateOf(false) }

    fun loadPingHistory() {
        scope.launch {
            val (ph, _) = apiService.apiGetJson(activeUrl, "/api/net/ping-history?window_sec=3600&limit=120")
            val ser = ph?.optJSONObject("series")
            val targetsArr = ser?.optJSONArray("targets")
            if (targetsArr != null && targetsArr.length() > 0) {
                val firstTarget = targetsArr.optJSONObject(0)
                pingHistSeries = (firstTarget?.optJSONArray("data") ?: firstTarget?.optJSONArray("values")).toFloatList()
            } else {
                val targetsObj = ser?.optJSONObject("targets")
                val firstKey = targetsObj?.keys()?.asSequence()?.firstOrNull()
                if (firstKey != null) {
                    pingHistSeries = targetsObj.optJSONArray(firstKey).toFloatList()
                }
            }
        }
    }

    fun loadSpeedtest() {
        scope.launch {
            val (st, _) = apiService.apiGetJson(activeUrl, "/api/net/speedtest/status")
            if (st != null) {
                speedStatus = st
                speedRunning = st.optBoolean("running", false)
            }
            val (hi, _) = apiService.apiGetJson(activeUrl, "/api/net/speedtest/history?limit=25")
            if (hi != null) {
                speedHistoryMeta = hi
                speedHistory = (hi.optJSONArray("items") ?: hi.optJSONArray("history")).toObjectList()
            }
        }
    }

    fun loadGeoMap() {
        scope.launch {
            val dirParam = if (geoDirFilter != "all") "&direction=${urlEnc(geoDirFilter)}" else ""
            val qParam = if (geoSearch.isNotBlank()) "&q=${urlEnc(geoSearch.trim())}" else ""
            val (hist, _) = apiService.apiGetJson(activeUrl, "/api/net/history?limit=300$dirParam$qParam", timeoutMs = 8000L)
            if (hist != null) {
                geoConnections = hist.optJSONArray("connections").toObjectList()
                geoServicesCatalog = hist.optJSONArray("services_catalog").toObjectList()
                geoCountriesCatalog = hist.optJSONArray("countries_catalog").toObjectList()
            }
            val (geo, _) = apiService.apiGetJson(activeUrl, "/api/net/geoip")
            if (geo != null) {
                geoServerNode = geo.optJSONObject("server_node") ?: geo.optJSONObject("server")
            }
        }
    }

    fun loadSecurityHistory() {
        scope.launch {
            val (h, _) = apiService.apiGetJson(activeUrl, "/api/fail2ban/history")
            f2bHistory = h?.optJSONArray("history").toObjectList()
        }
    }

    fun loadDns() {
        scope.launch {
            val (duck, _) = apiService.apiGetJson(activeUrl, "/api/dns/duckdns")
            if (duck != null) duckStatus = duck
            val (traf, _) = apiService.apiGetJson(activeUrl, "/api/dns/traffic?limit=80")
            if (traf != null) dnsTraffic = traf
            val (logsObj, _) = apiService.apiGetJson(activeUrl, "/api/dns/logs")
            val lArr = logsObj?.optJSONArray("logs")
            duckLogs = buildList {
                if (lArr != null) {
                    for (i in 0 until lArr.length()) {
                        val el = lArr.opt(i)
                        if (el is String) add(el)
                        else if (el is JSONObject) add("${el.optString("timestamp", "")} · ${el.optString("message", el.optString("status", ""))}")
                    }
                }
            }
        }
    }

    fun loadLanDevices(refresh: Boolean = false) {
        scope.launch {
            val path = if (refresh) "/api/network/devices-db?refresh=1" else "/api/network/devices-db"
            val (obj, _) = apiService.apiGetJson(activeUrl, path, timeoutMs = 9000L)
            val list = obj?.optJSONArray("devices").toObjectList()
            if (list.isNotEmpty()) lanDevicesDb = list
            val (rc, _) = apiService.apiGetJson(activeUrl, "/api/network/router-credentials")
            if (rc != null) {
                routerConfigured = rc.optBoolean("configured", false)
                if (routerIp.isBlank()) routerIp = rc.optString("router_ip", rc.optString("gateway_ip", ""))
                if (routerUser.isBlank()) routerUser = rc.optString("router_user", "")
                val p = rc.optInt("router_port", 22)
                if (p > 0) routerPort = p.toString()
            }
        }
    }

    LaunchedEffect(activeUrl, selectedSubTab) {
        if (activeUrl.isBlank()) return@LaunchedEffect
        when (selectedSubTab) {
            "traffic" -> loadPingHistory()
            "speed" -> loadSpeedtest()
            "geo" -> loadGeoMap()
            "security" -> loadSecurityHistory()
            "dns" -> loadDns()
            "lan" -> loadLanDevices(false)
        }
    }

    LaunchedEffect(speedRunning) {
        while (speedRunning && activeUrl.isNotBlank()) {
            delay(1500)
            val (st, _) = apiService.apiGetJson(activeUrl, "/api/net/speedtest/status")
            if (st != null) {
                speedStatus = st
                speedRunning = st.optBoolean("running", false)
                if (!speedRunning) loadSpeedtest()
            } else {
                speedRunning = false
            }
        }
    }

    val net = rawMetrics?.optJSONObject("net") ?: rawMetrics?.optJSONObject("network")
    val sec = rawMetrics?.optJSONObject("security")
    val f2b = sec?.optJSONObject("fail2ban")
    val pih = sec?.optJSONObject("pihole")
    val effectiveLanDevices = if (lanDevicesDb.isNotEmpty()) {
        lanDevicesDb
    } else {
        rawMetrics?.optJSONArray("wifi_clients").toObjectList()
    }

    Column(modifier = Modifier.fillMaxSize()) {
        NativeSubTabRow(
            tabs = listOf(
                "traffic" to "Tráfico",
                "speed" to "Velocidad",
                "geo" to "Mapa GeoIP",
                "security" to "Seguridad",
                "dns" to "DNS",
                "lan" to "LAN"
            ),
            selected = selectedSubTab,
            onSelect = onSelectSubTab
        )

        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            when (selectedSubTab) {
                "traffic" -> {
                    val wanRx = net?.optDouble("wan_rx_bytes_sec", net.optDouble("rx_bytes_sec", 0.0)) ?: 0.0
                    val wanTx = net?.optDouble("wan_tx_bytes_sec", net.optDouble("tx_bytes_sec", 0.0)) ?: 0.0
                    val lanRx = net?.optDouble("lan_rx_bytes_sec", 0.0) ?: 0.0
                    val lanTx = net?.optDouble("lan_tx_bytes_sec", 0.0) ?: 0.0
                    NativeAreaChart(
                        title = "Tráfico WAN (Internet)",
                        seriesA = wanRxHistory,
                        seriesB = wanTxHistory,
                        unit = "B/s",
                        labelA = "↓ ${fmtSpeedNative(wanRx)}",
                        labelB = "↑ ${fmtSpeedNative(wanTx)}",
                        isDark = isDark,
                        primaryLevel = "info",
                        secondaryLevel = "secondary"
                    )
                    NativeAreaChart(
                        title = "Tráfico LAN Local",
                        seriesA = lanRxHistory,
                        seriesB = lanTxHistory,
                        unit = "B/s",
                        labelA = "↓ ${fmtSpeedNative(lanRx)}",
                        labelB = "↑ ${fmtSpeedNative(lanTx)}",
                        isDark = isDark,
                        primaryLevel = "nominal",
                        secondaryLevel = "warning"
                    )
                    val ifaces = (net?.optJSONArray("interfaces_list") ?: net?.optJSONArray("interfaces")).toObjectList()
                    if (ifaces.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp)) {
                                Text("Interfaces de red (${ifaces.size})", style = MaterialTheme.typography.titleSmall)
                                Spacer(Modifier.height(6.dp))
                                ifaces.take(12).forEach { nic ->
                                    val name = nic.optString("name", "nic")
                                    val ip = nic.optString("ip", "—")
                                    val up = nic.optBoolean("is_up", true)
                                    val spd = nic.optInt("speed_mbps", 0)
                                    val rx = nic.optDouble("rx_bytes_sec", 0.0)
                                    val tx = nic.optDouble("tx_bytes_sec", 0.0)
                                    InfoMetricRow(
                                        "$name (${if (up) "UP" else "DOWN"}${if (spd > 0) " · ${spd}M" else ""})",
                                        "$ip · ↓${fmtSpeedNative(rx)} ↑${fmtSpeedNative(tx)}"
                                    )
                                }
                            }
                        }
                    }
                    val pingTargets = net?.optJSONObject("ping_latency")?.optJSONArray("targets").toObjectList()
                    if (pingTargets.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp)) {
                                Text("Latencia Ping en vivo", style = MaterialTheme.typography.titleSmall)
                                Spacer(Modifier.height(6.dp))
                                pingTargets.forEach { pt ->
                                    val lastMs = pt.optDouble("last_ms", Double.NaN)
                                    val jit = pt.optDouble("jitter_ms", 0.0)
                                    val loss = pt.optDouble("loss_pct", 0.0)
                                    InfoMetricRow(
                                        "${pt.optString("label", pt.optString("ip", "Destino"))} (${pt.optString("ip", "")})",
                                        if (!lastMs.isNaN()) String.format("%.1f ms · ±%.1f · %.0f%%", lastMs, jit, loss) else "—"
                                    )
                                }
                            }
                        }
                    }
                    if (pingHistSeries.size >= 2) {
                        NativeAreaChart(
                            title = "Histórico de latencia Ping (1h)",
                            seriesA = pingHistSeries,
                            unit = "ms",
                            isDark = isDark,
                            primaryLevel = "warning"
                        )
                    }
                }
                "speed" -> {
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                            Text("Test de Velocidad (Speedtest.net y LAN)", style = MaterialTheme.typography.titleMedium)
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                Button(
                                    enabled = !speedRunning,
                                    onClick = {
                                        scope.launch {
                                            speedRunning = true
                                            val (_, code) = apiService.apiPostJson(activeUrl, "/api/net/speedtest/run", mapOf("scope" to "wan"))
                                            if (code in 200..299) onToast("Speedtest WAN iniciado")
                                            else {
                                                speedRunning = false
                                                onToast("No se pudo iniciar Speedtest WAN")
                                            }
                                        }
                                    },
                                    modifier = Modifier.weight(1f)
                                ) {
                                    Text(if (speedRunning) "Midiendo..." else "Speedtest WAN", maxLines = 1)
                                }
                                FilledTonalButton(
                                    enabled = !speedRunning,
                                    onClick = {
                                        scope.launch {
                                            speedRunning = true
                                            val (_, code) = apiService.apiPostJson(activeUrl, "/api/net/speedtest/run", mapOf("scope" to "local_node"))
                                            if (code in 200..299) onToast("Test de Red Local iniciado")
                                            else {
                                                speedRunning = false
                                                onToast("No se pudo iniciar test local")
                                            }
                                        }
                                    },
                                    modifier = Modifier.weight(1f)
                                ) {
                                    Text("Red Local", maxLines = 1)
                                }
                            }
                            if (speedRunning) {
                                val pct = (speedStatus?.optDouble("progress_pct", 0.0) ?: 0.0).toFloat() / 100f
                                if (pct > 0f) LinearProgressIndicator(progress = { pct.coerceIn(0f, 1f) }, modifier = Modifier.fillMaxWidth())
                                else LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
                                val phase = speedStatus?.optString("phase", "ejecutando") ?: "ejecutando"
                                Text("Fase: ${phase.uppercase()}", style = MaterialTheme.typography.labelSmall)
                            }
                            val last = speedStatus?.takeIf { it.optDouble("download_mbps", 0.0) > 0 }
                                ?: speedStatus?.optJSONObject("last_result")
                                ?: speedHistory.firstOrNull()
                            if (last != null) {
                                InfoMetricRow("Bajada", String.format("%.1f Mbps", last.optDouble("download_mbps", 0.0)))
                                InfoMetricRow("Subida", String.format("%.1f Mbps", last.optDouble("upload_mbps", 0.0)))
                                InfoMetricRow("Ping / Jitter", String.format("%.1f ms · %.1f ms", last.optDouble("ping_ms", 0.0), last.optDouble("jitter_ms", 0.0)))
                                val srv = last.optString("server_name", "")
                                if (srv.isNotBlank()) InfoMetricRow("Servidor", srv)
                            }
                            if (speedHistoryMeta != null && speedHistory.isNotEmpty()) {
                                HorizontalDivider()
                                InfoMetricRow(
                                    "Récord histórico",
                                    String.format(
                                        "↓ %.1f · ↑ %.1f Mbps · Ping medio %.1f ms",
                                        speedHistoryMeta?.optDouble("best_download_mbps", 0.0) ?: 0.0,
                                        speedHistoryMeta?.optDouble("best_upload_mbps", 0.0) ?: 0.0,
                                        speedHistoryMeta?.optDouble("avg_ping_ms", 0.0) ?: 0.0
                                    )
                                )
                            }
                        }
                    }
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Row(
                                Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Text("Historial SQLite (${speedHistory.size})", style = MaterialTheme.typography.titleSmall)
                                if (speedHistory.isNotEmpty()) {
                                    TextButton(onClick = {
                                        scope.launch {
                                            val (_, code) = apiService.apiPostJson(activeUrl, "/api/net/speedtest/history/clear")
                                            if (code in 200..299) {
                                                onToast("Historial de velocidad vaciado")
                                                loadSpeedtest()
                                            }
                                        }
                                    }) {
                                        Text("Vaciar")
                                    }
                                }
                            }
                            if (speedHistory.isEmpty()) {
                                Text("Sin mediciones guardadas.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            } else {
                                speedHistory.take(15).forEach { h ->
                                    val entryId = h.optInt("id", -1)
                                    Row(
                                        modifier = Modifier.fillMaxWidth(),
                                        horizontalArrangement = Arrangement.SpaceBetween,
                                        verticalAlignment = Alignment.CenterVertically
                                    ) {
                                        Column(Modifier.weight(1f)) {
                                            Text(
                                                h.optString("server_name", h.optString("scope", "Test")).ifBlank { "Speedtest" },
                                                style = MaterialTheme.typography.bodySmall,
                                                fontWeight = FontWeight.SemiBold,
                                                maxLines = 1,
                                                overflow = TextOverflow.Ellipsis
                                            )
                                            Text(
                                                "${h.optString("created_at", h.optString("timestamp", "")).take(16)} · ↓ ${String.format("%.1f", h.optDouble("download_mbps", 0.0))} ↑ ${String.format("%.1f", h.optDouble("upload_mbps", 0.0))} Mbps · ${String.format("%.0f", h.optDouble("ping_ms", 0.0))} ms",
                                                fontFamily = FontFamily.Monospace,
                                                fontSize = 11.sp,
                                                color = MaterialTheme.colorScheme.onSurfaceVariant
                                            )
                                        }
                                        if (entryId > 0) {
                                            IconButton(onClick = {
                                                scope.launch {
                                                    val (_, code) = apiService.apiDeleteJson(activeUrl, "/api/net/speedtest/history?id=$entryId")
                                                    if (code in 200..299) {
                                                        onToast("Medición eliminada")
                                                        loadSpeedtest()
                                                    }
                                                }
                                            }) {
                                                Icon(Icons.Default.Delete, contentDescription = "Eliminar", modifier = Modifier.size(18.dp))
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
                "geo" -> {
                    val selId = selectedGeoPeer?.let {
                        it.optString("id", "").ifBlank { it.optString("remote_ip", it.optString("ip", "")) }
                    }
                    NativeGeoMapCanvas(
                        connections = geoConnections,
                        serverNode = geoServerNode,
                        selectedId = selId,
                        isDark = isDark,
                        onSelectConnection = { selectedGeoPeer = it; geoAiResult = "" }
                    )
                    // Filtros de dirección + búsqueda + acciones
                    Row(
                        modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        listOf("all" to "Todas", "outgoing" to "Salientes", "incoming" to "Entrantes", "blocked" to "Bloqueadas").forEach { (id, lbl) ->
                            FilterChip(
                                selected = geoDirFilter == id,
                                onClick = { geoDirFilter = id; loadGeoMap() },
                                label = { Text(lbl) }
                            )
                        }
                    }
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                        OutlinedTextField(
                            value = geoSearch,
                            onValueChange = { geoSearch = it },
                            label = { Text("Buscar IP, dominio, servicio o país...") },
                            singleLine = true,
                            modifier = Modifier.weight(1f)
                        )
                        FilledTonalButton(onClick = { loadGeoMap() }) {
                            Icon(Icons.Default.Search, contentDescription = "Filtrar", modifier = Modifier.size(18.dp))
                        }
                    }
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        FilledTonalButton(onClick = { loadGeoMap() }) {
                            Icon(Icons.Default.Refresh, contentDescription = null, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(6.dp))
                            Text("Refrescar")
                        }
                        OutlinedButton(onClick = {
                            scope.launch {
                                val (_, code) = apiService.apiPostJson(activeUrl, "/api/net/history/clear")
                                onToast(if (code in 200..299) "Historial GeoIP vaciado" else "Error vaciando historial")
                                loadGeoMap()
                            }
                        }) {
                            Text("Limpiar historial")
                        }
                    }
                    selectedGeoPeer?.let { peer ->
                        val ip = peer.optString("remote_ip", peer.optString("ip", ""))
                        val loc = listOf(peer.optString("city", ""), peer.optString("country", "")).filter { it.isNotBlank() }.joinToString(", ")
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                Text("Conexión seleccionada", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                                InfoMetricRow("IP Remota", ip)
                                if (loc.isNotBlank()) InfoMetricRow("Ubicación", loc)
                                InfoMetricRow("Servicio / Dominio", peer.optString("service", "").ifBlank { peer.optString("domain", "—") })
                                InfoMetricRow("Organización / ISP", peer.optString("org", peer.optString("isp", "—")))
                                InfoMetricRow("Dirección / Puerto", "${peer.optString("direction", "—")} · ${peer.optString("remote_port", peer.optString("port", "—"))}")
                                if (geoAiResult.isNotBlank()) {
                                    Surface(color = MaterialTheme.colorScheme.secondaryContainer, shape = RoundedCornerShape(10.dp)) {
                                        Text(
                                            geoAiResult,
                                            style = MaterialTheme.typography.bodySmall,
                                            modifier = Modifier.padding(10.dp)
                                        )
                                    }
                                }
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    FilledTonalButton(
                                        enabled = !geoAiBusy,
                                        onClick = {
                                            scope.launch {
                                                geoAiBusy = true
                                                val payload = mapOf(
                                                    "connections" to listOf(
                                                        mapOf(
                                                            "remote_ip" to ip,
                                                            "domain" to peer.optString("domain", ""),
                                                            "service" to peer.optString("service", ""),
                                                            "org" to peer.optString("org", peer.optString("isp", "")),
                                                            "country" to peer.optString("country", "")
                                                        )
                                                    ),
                                                    "lang" to (I18nDictionary.activeLocaleOverride.ifBlank { "es" })
                                                )
                                                val (res, code) = apiService.apiPostJson(activeUrl, "/api/net/ai-identify", payload, timeoutMs = 20000L)
                                                geoAiBusy = false
                                                val insights = res?.optJSONObject("insights")
                                                val firstKey = insights?.keys()?.asSequence()?.firstOrNull()
                                                val ins = firstKey?.let { insights.optJSONObject(it) }
                                                geoAiResult = if (ins != null) {
                                                    "${ins.optString("app_name", "Servicio")} (${ins.optString("category", "")}): ${ins.optString("summary", "")}"
                                                } else if (code in 200..299) {
                                                    res?.optString("message", "Análisis IA completado") ?: "Análisis completado"
                                                } else {
                                                    res?.optString("error", "IA no disponible en el servidor") ?: "IA no disponible"
                                                }
                                            }
                                        }
                                    ) {
                                        Text(if (geoAiBusy) "Analizando..." else "Identificar IA")
                                    }
                                    if (ip.isNotBlank()) {
                                        Button(
                                            colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.error),
                                            onClick = {
                                                scope.launch {
                                                    val (_, code) = apiService.apiPostJson(activeUrl, "/api/fail2ban/ban", mapOf("ip" to ip, "jail" to "sshd"))
                                                    onToast(if (code in 200..299) "IP $ip bloqueada en Fail2ban" else "Error al bloquear IP")
                                                }
                                            }
                                        ) {
                                            Text("Bloquear IP")
                                        }
                                    }
                                }
                            }
                        }
                    }
                    if (geoServicesCatalog.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp)) {
                                Text("Top servicios detectados", style = MaterialTheme.typography.titleSmall)
                                Spacer(Modifier.height(6.dp))
                                geoServicesCatalog.take(8).forEach { s ->
                                    InfoMetricRow(
                                        s.optString("service", "Servicio").ifBlank { "Desconocido" },
                                        "${s.optInt("total_hits", 0)} hits · ${s.optInt("unique_ips", 0)} IPs"
                                    )
                                }
                            }
                        }
                    }
                    if (geoCountriesCatalog.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp)) {
                                Text("Top países (${geoCountriesCatalog.size})", style = MaterialTheme.typography.titleSmall)
                                Spacer(Modifier.height(6.dp))
                                geoCountriesCatalog.take(8).forEach { c ->
                                    InfoMetricRow(
                                        c.optString("country", c.optString("country_code", "—")),
                                        "${c.optInt("connections_count", 0)} conex. · ${c.optInt("unique_ips", 0)} IPs"
                                    )
                                }
                            }
                        }
                    }
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp)) {
                            Text("Conexiones detectadas (${geoConnections.size})", style = MaterialTheme.typography.titleSmall)
                            Spacer(Modifier.height(6.dp))
                            if (geoConnections.isEmpty()) {
                                Text("Sin conexiones registradas.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            } else {
                                geoConnections.take(25).forEach { c ->
                                    val ip = c.optString("remote_ip", c.optString("ip", ""))
                                    val label = c.optString("service", "").ifBlank { c.optString("domain", "") }.ifBlank { c.optString("country", "") }
                                    TextButton(
                                        onClick = { selectedGeoPeer = c; geoAiResult = "" },
                                        modifier = Modifier.fillMaxWidth(),
                                        contentPadding = PaddingValues(horizontal = 4.dp, vertical = 2.dp)
                                    ) {
                                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                            Text(ip, fontFamily = FontFamily.Monospace, fontSize = 12.sp)
                                            Text(label, style = MaterialTheme.typography.bodySmall, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
                "security" -> {
                    val bannedDetails = f2b?.optJSONArray("banned_details").toObjectList()
                    val bannedFallback = f2b?.optJSONArray("banned_ips").toStringList()
                    val jails = f2b?.optJSONArray("jails").toStringList().ifEmpty { listOf("sshd", "recidive") }

                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text("Bloqueo manual Fail2ban", style = MaterialTheme.typography.titleSmall)
                            OutlinedTextField(
                                value = banIpInput,
                                onValueChange = { banIpInput = it },
                                label = { Text("Dirección IP a bloquear") },
                                singleLine = true,
                                modifier = Modifier.fillMaxWidth()
                            )
                            Row(
                                modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                                horizontalArrangement = Arrangement.spacedBy(8.dp)
                            ) {
                                jails.take(6).forEach { j ->
                                    FilterChip(
                                        selected = banJailInput == j,
                                        onClick = { banJailInput = j },
                                        label = { Text("Jail: $j", fontSize = 11.sp) }
                                    )
                                }
                            }
                            Button(
                                enabled = banIpInput.isNotBlank(),
                                colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.error),
                                onClick = {
                                    val ip = banIpInput.trim()
                                    scope.launch {
                                        val (_, code) = apiService.apiPostJson(
                                            activeUrl,
                                            "/api/fail2ban/ban",
                                            mapOf("ip" to ip, "jail" to banJailInput)
                                        )
                                        if (code in 200..299) {
                                            banIpInput = ""
                                            onToast("IP $ip bloqueada en $banJailInput")
                                            loadSecurityHistory()
                                        } else {
                                            onToast("No se pudo bloquear $ip")
                                        }
                                    }
                                }
                            ) {
                                Text("Bloquear IP")
                            }
                        }
                    }
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp)) {
                            val activeCount = if (bannedDetails.isNotEmpty()) bannedDetails.size else bannedFallback.size
                            Text("IPs bloqueadas activas ($activeCount)", style = MaterialTheme.typography.titleSmall)
                            Spacer(Modifier.height(6.dp))
                            if (activeCount == 0) {
                                Text("Sin IPs bloqueadas actualmente.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            } else if (bannedDetails.isNotEmpty()) {
                                bannedDetails.take(40).forEach { item ->
                                    val ip = item.optString("ip", "")
                                    val jail = item.optString("jail", "sshd")
                                    Row(
                                        modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp),
                                        horizontalArrangement = Arrangement.SpaceBetween,
                                        verticalAlignment = Alignment.CenterVertically
                                    ) {
                                        Column(Modifier.weight(1f)) {
                                            Text(ip, fontFamily = FontFamily.Monospace, fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                                            Text(
                                                "Jail: $jail ${item.optString("country", "")} ${item.optString("banned_at_str", "")}".trim(),
                                                style = MaterialTheme.typography.bodySmall,
                                                color = MaterialTheme.colorScheme.onSurfaceVariant
                                            )
                                        }
                                        OutlinedButton(onClick = {
                                            scope.launch {
                                                val (_, code) = apiService.apiPostJson(activeUrl, "/api/fail2ban/unban", mapOf("ip" to ip, "jail" to jail))
                                                onToast(if (code in 200..299) "IP $ip desbloqueada" else "Error al desbloquear")
                                            }
                                        }) {
                                            Text("Desbloquear")
                                        }
                                    }
                                }
                            } else {
                                bannedFallback.forEach { ip ->
                                    Row(
                                        modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp),
                                        horizontalArrangement = Arrangement.SpaceBetween,
                                        verticalAlignment = Alignment.CenterVertically
                                    ) {
                                        Text(ip, fontFamily = FontFamily.Monospace, fontSize = 13.sp)
                                        OutlinedButton(onClick = {
                                            scope.launch {
                                                val (_, code) = apiService.apiPostJson(activeUrl, "/api/fail2ban/unban", mapOf("ip" to ip, "jail" to "sshd"))
                                                onToast(if (code in 200..299) "IP $ip desbloqueada" else "Error al desbloquear")
                                            }
                                        }) {
                                            Text("Desbloquear")
                                        }
                                    }
                                }
                            }
                        }
                    }
                    if (f2bHistory.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp)) {
                                Text("Historial Fail2ban (${f2bHistory.size})", style = MaterialTheme.typography.titleSmall)
                                Spacer(Modifier.height(6.dp))
                                f2bHistory.take(20).forEach { h ->
                                    InfoMetricRow(
                                        "${h.optString("ip", "—")} (${h.optString("jail", "sshd")})",
                                        h.optString("banned_at_str", h.optString("country", "—"))
                                    )
                                }
                            }
                        }
                    }
                }
                "dns" -> {
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text("DuckDNS dinámico", style = MaterialTheme.typography.titleSmall)
                            val dom = duckStatus?.optString("domain", duckStatus?.optString("domains", "No configurado") ?: "No configurado") ?: "No configurado"
                            val pubIp = duckStatus?.optString("current_ip", duckStatus?.optString("ip", "—") ?: "—") ?: "—"
                            InfoMetricRow("Dominio", dom.ifBlank { "No configurado" })
                            InfoMetricRow("IP Pública", pubIp.ifBlank { "—" })
                            Button(
                                enabled = !dnsBusy,
                                onClick = {
                                    scope.launch {
                                        dnsBusy = true
                                        val (_, code) = apiService.apiPostJson(activeUrl, "/api/dns/duckdns/update")
                                        dnsBusy = false
                                        onToast(if (code in 200..299) "DuckDNS actualizado" else "Error actualizando DuckDNS")
                                        loadDns()
                                    }
                                }
                            ) {
                                Text(if (dnsBusy) "Actualizando..." else "Forzar actualización DuckDNS")
                            }
                        }
                    }
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp)) {
                            Text("Pi-hole (Resumen 24h)", style = MaterialTheme.typography.titleSmall)
                            Spacer(Modifier.height(6.dp))
                            val sm = dnsTraffic?.optJSONObject("summary")
                            val totalQ = sm?.optLong("total_queries_24h", pih?.optLong("queries_total", pih.optLong("dns_queries_today", 0L)) ?: 0L) ?: 0L
                            val pctBlk = sm?.optDouble("pct_blocked_24h", pih?.optDouble("percent_blocked", pih.optDouble("ads_percentage_today", 0.0)) ?: 0.0) ?: 0.0
                            val blkQ = sm?.optLong("blocked_queries_24h", pih?.optLong("queries_blocked", pih.optLong("ads_blocked_today", 0L)) ?: 0L) ?: 0L
                            InfoMetricRow("Consultas 24h", "$totalQ")
                            InfoMetricRow("Bloqueadas", "$blkQ")
                            InfoMetricRow("Tasa de bloqueo", String.format("%.1f%%", pctBlk))
                        }
                    }
                    val topDomains = dnsTraffic?.optJSONArray("top_domains").toObjectList()
                    if (topDomains.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp)) {
                                Text("Top Dominios DNS (${topDomains.size})", style = MaterialTheme.typography.titleSmall)
                                Spacer(Modifier.height(6.dp))
                                topDomains.take(15).forEach { d ->
                                    InfoMetricRow(
                                        d.optString("domain", "—"),
                                        "${d.optInt("count", 0)} req · ${d.optInt("blocked_count", 0)} bloq."
                                    )
                                }
                            }
                        }
                    }
                    val topClients = dnsTraffic?.optJSONArray("top_clients").toObjectList()
                    if (topClients.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp)) {
                                Text("Clientes DNS más activos", style = MaterialTheme.typography.titleSmall)
                                Spacer(Modifier.height(6.dp))
                                topClients.take(10).forEach { c ->
                                    InfoMetricRow(
                                        c.optString("name", "").ifBlank { c.optString("ip", "Cliente") },
                                        "${c.optInt("count", 0)} req"
                                    )
                                }
                            }
                        }
                    }
                    if (duckLogs.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp)) {
                                Text("Logs recientes DuckDNS", style = MaterialTheme.typography.titleSmall)
                                Spacer(Modifier.height(6.dp))
                                duckLogs.takeLast(12).forEach { ln ->
                                    Text(ln, fontFamily = FontFamily.Monospace, fontSize = 11.sp)
                                }
                            }
                        }
                    }
                }
                "lan" -> {
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                        OutlinedTextField(
                            value = lanQuery,
                            onValueChange = { lanQuery = it },
                            label = { Text("Filtrar por nombre, IP, MAC o fabricante...") },
                            singleLine = true,
                            modifier = Modifier.weight(1f)
                        )
                        FilledTonalButton(onClick = { loadLanDevices(true) }) {
                            Icon(Icons.Default.Refresh, contentDescription = "Refrescar", modifier = Modifier.size(18.dp))
                        }
                    }

                    // Configuración SSH del Router (bóveda cifrada en servidor)
                    ElevatedCard(
                        onClick = { showRouterConfig = !showRouterConfig },
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                Column(Modifier.weight(1f)) {
                                    Text("Credenciales SSH del Router", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                                    Text(
                                        if (routerConfigured) "Configurado ($routerUser@$routerIp:$routerPort)" else "Sin configurar — pulsa para enlazar telemetría del router",
                                        style = MaterialTheme.typography.bodySmall,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                }
                                Icon(if (showRouterConfig) Icons.Default.ExpandLess else Icons.Default.ExpandMore, contentDescription = null)
                            }
                            if (showRouterConfig) {
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    OutlinedTextField(value = routerIp, onValueChange = { routerIp = it }, label = { Text("IP Router") }, singleLine = true, modifier = Modifier.weight(1.6f))
                                    OutlinedTextField(value = routerPort, onValueChange = { routerPort = it }, label = { Text("Puerto") }, singleLine = true, modifier = Modifier.weight(0.8f))
                                }
                                OutlinedTextField(value = routerUser, onValueChange = { routerUser = it }, label = { Text("Usuario SSH") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                                OutlinedTextField(
                                    value = routerPass,
                                    onValueChange = { routerPass = it },
                                    label = { Text("Contraseña SSH") },
                                    singleLine = true,
                                    visualTransformation = PasswordVisualTransformation(),
                                    modifier = Modifier.fillMaxWidth()
                                )
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    FilledTonalButton(
                                        enabled = !routerBusy && routerIp.isNotBlank() && routerUser.isNotBlank(),
                                        onClick = {
                                            scope.launch {
                                                routerBusy = true
                                                val (res, code) = apiService.apiPostJson(
                                                    activeUrl,
                                                    "/api/network/router-credentials",
                                                    mapOf(
                                                        "action" to "test",
                                                        "router_ip" to routerIp.trim(),
                                                        "router_port" to (routerPort.toIntOrNull() ?: 22),
                                                        "router_user" to routerUser.trim(),
                                                        "router_pass" to routerPass
                                                    ),
                                                    timeoutMs = 15000L
                                                )
                                                routerBusy = false
                                                onToast(res?.optString("message", if (code in 200..299) "SSH verificado" else "Error SSH") ?: "Error SSH")
                                            }
                                        }
                                    ) { Text("Probar") }
                                    Button(
                                        enabled = !routerBusy && routerIp.isNotBlank() && routerUser.isNotBlank(),
                                        onClick = {
                                            scope.launch {
                                                routerBusy = true
                                                val (res, code) = apiService.apiPostJson(
                                                    activeUrl,
                                                    "/api/network/router-credentials",
                                                    mapOf(
                                                        "action" to "save",
                                                        "router_ip" to routerIp.trim(),
                                                        "router_port" to (routerPort.toIntOrNull() ?: 22),
                                                        "router_user" to routerUser.trim(),
                                                        "router_pass" to routerPass
                                                    ),
                                                    timeoutMs = 15000L
                                                )
                                                routerBusy = false
                                                if (code in 200..299 && res?.optBoolean("ok", false) == true) {
                                                    routerConfigured = true
                                                    routerPass = ""
                                                    showRouterConfig = false
                                                }
                                                onToast(res?.optString("message", "Guardado") ?: "Guardado")
                                            }
                                        }
                                    ) { Text("Guardar") }
                                    if (routerConfigured) {
                                        OutlinedButton(
                                            enabled = !routerBusy,
                                            onClick = {
                                                scope.launch {
                                                    routerBusy = true
                                                    val (_, code) = apiService.apiPostJson(activeUrl, "/api/network/router-credentials", mapOf("action" to "clear"))
                                                    routerBusy = false
                                                    if (code in 200..299) {
                                                        routerConfigured = false
                                                        onToast("Credenciales eliminadas")
                                                    }
                                                }
                                            }
                                        ) { Text("Borrar") }
                                    }
                                }
                            }
                        }
                    }

                    val filtered = effectiveLanDevices.filter { d ->
                        val q = lanQuery.trim().lowercase()
                        q.isEmpty() ||
                            d.optString("name", "").lowercase().contains(q) ||
                            d.optString("hostname", "").lowercase().contains(q) ||
                            d.optString("ip", "").lowercase().contains(q) ||
                            d.optString("mac", "").lowercase().contains(q) ||
                            d.optString("vendor", "").lowercase().contains(q)
                    }
                    if (filtered.isEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Text("No se encontraron dispositivos LAN.", modifier = Modifier.padding(16.dp))
                        }
                    } else {
                        filtered.take(60).forEach { dev ->
                            val name = dev.optString("name", "").ifBlank { dev.optString("hostname", "").ifBlank { dev.optString("ip", "Dispositivo") } }
                            val ip = dev.optString("ip", "")
                            val mac = dev.optString("mac", "")
                            val vendor = dev.optString("vendor", "")
                            val online = dev.optBoolean("online", dev.optBoolean("is_online", true))
                            ElevatedCard(Modifier.fillMaxWidth()) {
                                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                        Column(Modifier.weight(1f)) {
                                            Text(name, style = MaterialTheme.typography.titleSmall, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                            Text(
                                                listOf(ip, mac, vendor).filter { it.isNotBlank() }.joinToString(" · "),
                                                fontFamily = FontFamily.Monospace,
                                                fontSize = 11.sp,
                                                color = MaterialTheme.colorScheme.onSurfaceVariant
                                            )
                                        }
                                        AssistChip(onClick = {}, label = { Text(if (online) "Online" else "Offline", fontSize = 10.sp) })
                                    }
                                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                        if (mac.isNotBlank()) {
                                            FilledTonalButton(onClick = {
                                                scope.launch {
                                                    val (_, code) = apiService.apiPostJson(activeUrl, "/api/wol/wake", mapOf("mac" to mac, "ip" to ip))
                                                    onToast(if (code in 200..299) "Wake-on-LAN enviado a $name" else "Error enviando WoL")
                                                }
                                            }) {
                                                Text("Encender (WoL)", fontSize = 12.sp)
                                            }
                                        }
                                        if (ip.isNotBlank()) {
                                            OutlinedButton(onClick = {
                                                scope.launch {
                                                    val (res, code) = apiService.apiPostJson(
                                                        activeUrl,
                                                        "/api/wol/shutdown",
                                                        mapOf("ip" to ip, "mac" to mac, "name" to name)
                                                    )
                                                    val msg = res?.optString("message", res.optString("error", "")) ?: ""
                                                    onToast(msg.ifBlank { if (code in 200..299) "Señal de apagado enviada" else "Error enviando apagado" })
                                                }
                                            }) {
                                                Text("Apagar", fontSize = 12.sp)
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
            Spacer(Modifier.height(16.dp))
        }
    }
}

// =========================================================================
// 4. PROGRAMAS (PROCESOS / DOCKER / SERVICIOS / MULTIMEDIA / BOT TELEGRAM)
// =========================================================================
@Composable
fun NativeProgramsTab(
    apiService: ApiService,
    activeUrl: String,
    rawMetrics: JSONObject?,
    selectedSubTab: String,
    onSelectSubTab: (String) -> Unit,
    isDark: Boolean,
    onToast: (String) -> Unit
) {
    val scope = rememberCoroutineScope()
    var procFilter by remember { mutableStateOf("") }
    var procSortByRam by remember { mutableStateOf(false) }
    var svcFilter by remember { mutableStateOf("") }

    // Telegram Bot state
    var botData by remember { mutableStateOf<JSONObject?>(null) }
    var botMsg by remember { mutableStateOf("") }
    var wlChatId by remember { mutableStateOf("") }
    var wlUserName by remember { mutableStateOf("") }

    fun loadTelegram() {
        scope.launch {
            val (st, _) = apiService.apiGetJson(activeUrl, "/api/telegram_bot")
            if (st != null) botData = st
        }
    }

    LaunchedEffect(activeUrl, selectedSubTab) {
        if (activeUrl.isNotBlank() && selectedSubTab == "telegram") {
            loadTelegram()
        }
    }

    // Claves reales en server.py: system_processes, docker_activities, systemd_services, emby, torrents
    val procs = (rawMetrics?.optJSONArray("system_processes") ?: rawMetrics?.optJSONArray("processes")).toObjectList()
    val docker = (rawMetrics?.optJSONArray("docker_activities") ?: rawMetrics?.optJSONArray("docker")).toObjectList()
    val services = (rawMetrics?.optJSONArray("systemd_services") ?: rawMetrics?.optJSONArray("services")).toObjectList()
    val emby = rawMetrics?.optJSONObject("emby")
    val torrentsArr = rawMetrics?.optJSONArray("torrents")?.toObjectList()
        ?: rawMetrics?.optJSONObject("torrents")?.optJSONArray("items").toObjectList()

    Column(modifier = Modifier.fillMaxSize()) {
        NativeSubTabRow(
            tabs = listOf(
                "processes" to "Procesos",
                "docker" to "Docker",
                "services" to "Servicios",
                "media" to "Multimedia",
                "telegram" to "Telegram"
            ),
            selected = selectedSubTab,
            onSelect = onSelectSubTab
        )

        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            when (selectedSubTab) {
                "processes" -> {
                    OutlinedTextField(
                        value = procFilter,
                        onValueChange = { procFilter = it },
                        label = { Text("Buscar proceso, PID o usuario...") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        FilterChip(selected = !procSortByRam, onClick = { procSortByRam = false }, label = { Text("Ordenar por CPU") })
                        FilterChip(selected = procSortByRam, onClick = { procSortByRam = true }, label = { Text("Ordenar por RAM") })
                    }
                    val filtered = procs.filter { p ->
                        val q = procFilter.trim().lowercase()
                        q.isEmpty() ||
                            p.optString("name", "").lowercase().contains(q) ||
                            p.optString("pid", "").contains(q) ||
                            p.optString("user", "").lowercase().contains(q)
                    }.let { list ->
                        if (procSortByRam) list.sortedByDescending { it.optDouble("mem_mb", it.optDouble("memory_mb", 0.0)) }
                        else list.sortedByDescending { it.optDouble("cpu_norm_percent", it.optDouble("cpu_percent", 0.0)) }
                    }.take(40)
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp)) {
                            if (filtered.isEmpty()) {
                                Text("Sin procesos que coincidan.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            } else {
                                val maxMem = filtered.maxOfOrNull { it.optDouble("mem_mb", it.optDouble("memory_mb", 1.0)) }?.coerceAtLeast(1.0) ?: 1.0
                                filtered.forEach { p ->
                                    val name = p.optString("name", "proc")
                                    val pid = p.optInt("pid", 0)
                                    val user = p.optString("user", "")
                                    val cpuP = p.optDouble("cpu_norm_percent", p.optDouble("cpu_percent", 0.0)).toFloat()
                                    val memMb = p.optDouble("mem_mb", p.optDouble("memory_mb", 0.0))
                                    val barPct = if (procSortByRam) ((memMb / maxMem) * 100.0).toFloat() else cpuP
                                    NativeHorizontalBarRow(
                                        label = "$name (#$pid${if (user.isNotBlank()) " · $user" else ""})",
                                        percent = barPct.coerceIn(0f, 100f),
                                        rightText = String.format("%.1f%% · %.0f MB", cpuP, memMb),
                                        isDark = isDark,
                                        level = if (procSortByRam) "info" else levelForPercent(cpuP)
                                    )
                                }
                            }
                        }
                    }
                }
                "docker" -> {
                    if (docker.isEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Text("No hay contenedores Docker activos.", modifier = Modifier.padding(16.dp))
                        }
                    } else {
                        docker.forEach { c ->
                            val cname = c.optString("name", c.optString("id", "Contenedor"))
                            val state = c.optString("status", c.optString("state", "—"))
                            val cpuP = c.optDouble("cpu_percent", 0.0)
                            val memUsage = c.optString("mem_usage", "").ifBlank {
                                val mb = c.optDouble("mem_mb", 0.0)
                                if (mb > 0) String.format("%.0f MB", mb) else "—"
                            }
                            ElevatedCard(Modifier.fillMaxWidth()) {
                                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                        Text(cname, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                                        Text(state, fontFamily = FontFamily.Monospace, fontSize = 11.sp, color = MaterialTheme.colorScheme.primary)
                                    }
                                    InfoMetricRow("Imagen", c.optString("image", "—"))
                                    InfoMetricRow("Consumo", "CPU ${String.format("%.1f%%", cpuP)} · RAM $memUsage")
                                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                        listOf("start" to "Iniciar", "restart" to "Reiniciar", "stop" to "Detener").forEach { (act, lbl) ->
                                            FilledTonalButton(
                                                onClick = {
                                                    scope.launch {
                                                        val (res, code) = apiService.apiPostJson(
                                                            activeUrl,
                                                            "/api/service/action",
                                                            mapOf("type" to "docker", "target" to cname, "action" to act)
                                                        )
                                                        onToast(res?.optString("message", if (code in 200..299) "$cname: $lbl OK" else "Error ejecutando $lbl") ?: "$cname: $lbl")
                                                    }
                                                },
                                                contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp)
                                            ) {
                                                Text(lbl, fontSize = 12.sp)
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
                "services" -> {
                    OutlinedTextField(
                        value = svcFilter,
                        onValueChange = { svcFilter = it },
                        label = { Text("Filtrar servicio systemd...") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )
                    val filteredSvcs = services.filter { s ->
                        val q = svcFilter.trim().lowercase()
                        q.isEmpty() ||
                            s.optString("name", "").lowercase().contains(q) ||
                            s.optString("unit", "").lowercase().contains(q)
                    }
                    if (filteredSvcs.isEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Text("Sin servicios systemd monitorizados.", modifier = Modifier.padding(16.dp))
                        }
                    } else {
                        filteredSvcs.take(40).forEach { s ->
                            val unit = s.optString("unit", s.optString("name", ""))
                            val title = s.optString("name", unit)
                            val isActive = s.optBoolean("active", s.optString("status", "").lowercase() == "active")
                            val memMb = s.optDouble("memory_mb", 0.0)
                            ElevatedCard(Modifier.fillMaxWidth()) {
                                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                        Column(Modifier.weight(1f)) {
                                            Text(title, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                                            Text(
                                                "$unit${if (memMb > 0) " · ${String.format("%.1f MB", memMb)}" else ""}",
                                                fontFamily = FontFamily.Monospace,
                                                fontSize = 11.sp,
                                                color = MaterialTheme.colorScheme.onSurfaceVariant
                                            )
                                        }
                                        AssistChip(onClick = {}, label = { Text(if (isActive) "Activo" else "Detenido", fontSize = 10.sp) })
                                    }
                                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                        listOf("start" to "Iniciar", "restart" to "Reiniciar", "stop" to "Detener").forEach { (act, lbl) ->
                                            FilledTonalButton(
                                                onClick = {
                                                    scope.launch {
                                                        val (res, code) = apiService.apiPostJson(
                                                            activeUrl,
                                                            "/api/service/action",
                                                            mapOf("type" to "systemd", "target" to unit, "action" to act)
                                                        )
                                                        onToast(res?.optString("message", if (code in 200..299) "$title: $lbl OK" else "Error ejecutando $lbl") ?: "$title: $lbl")
                                                    }
                                                },
                                                contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp)
                                            ) {
                                                Text(lbl, fontSize = 12.sp)
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
                "media" -> {
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp)) {
                            val online = emby?.optBoolean("online", emby.optBoolean("available", false)) == true
                            Text(emby?.optString("server_name", "Emby Media Server")?.ifBlank { "Emby Media Server" } ?: "Emby Media Server", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                            Spacer(Modifier.height(6.dp))
                            if (!online) {
                                Text("Emby no conectado o sin sesiones.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            } else {
                                InfoMetricRow("Catálogo", "Películas: ${emby?.optInt("movies_count", 0)} · Series: ${emby?.optInt("series_count", 0)}")
                                val sessions = emby?.optJSONArray("sessions").toObjectList()
                                InfoMetricRow("Streams activos", "${emby?.optInt("active_streams", sessions.size)}")
                                sessions.forEach { sess ->
                                    InfoMetricRow(
                                        sess.optString("user", "Usuario"),
                                        "${sess.optString("item_name", sess.optString("title", "Reproduciendo"))} · ${sess.optString("device", sess.optString("client", ""))}"
                                    )
                                }
                            }
                        }
                    }
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp)) {
                            Text("Descargas Torrents (${torrentsArr.size})", style = MaterialTheme.typography.titleSmall)
                            Spacer(Modifier.height(6.dp))
                            if (torrentsArr.isEmpty()) {
                                Text("Sin torrents activos.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            } else {
                                torrentsArr.take(20).forEach { t ->
                                    val rawProg = t.optDouble("progress", 0.0)
                                    val pct = (if (rawProg <= 1.0) rawProg * 100.0 else rawProg).toFloat()
                                    val dl = t.optDouble("dlspeed", 0.0)
                                    val ul = t.optDouble("upspeed", 0.0)
                                    NativeHorizontalBarRow(
                                        label = "${t.optString("name", "Torrent")} (${t.optString("state", "")})",
                                        percent = pct,
                                        rightText = "${String.format("%.1f%%", pct)} · ↓${fmtSpeedNative(dl)} ↑${fmtSpeedNative(ul)}",
                                        isDark = isDark,
                                        level = "info"
                                    )
                                }
                            }
                        }
                    }
                }
                "telegram" -> {
                    val botStatus = botData?.optJSONObject("bot_status")
                    val botConfig = botData?.optJSONObject("config")
                    val allowedUsers = botData?.optJSONArray("allowed_users").toObjectList()
                    val activity = botData?.optJSONArray("activity").toObjectList()
                    val isOnline = botStatus?.optBoolean("online", botStatus.optBoolean("running", false)) == true

                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                Text("Bot de Telegram", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                                AssistChip(onClick = { loadTelegram() }, label = { Text(if (isOnline) "En línea" else "Detenido", fontSize = 11.sp) })
                            }
                            val uname = botStatus?.optString("bot_username", "") ?: ""
                            if (uname.isNotBlank()) InfoMetricRow("Usuario Bot", "@${uname.removePrefix("@")}")

                            OutlinedTextField(
                                value = botMsg,
                                onValueChange = { botMsg = it },
                                label = { Text("Enviar aviso directo por Telegram") },
                                modifier = Modifier.fillMaxWidth()
                            )
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                Button(
                                    enabled = botMsg.isNotBlank(),
                                    onClick = {
                                        val txt = botMsg.trim()
                                        scope.launch {
                                            val (res, code) = apiService.apiPostJson(
                                                activeUrl,
                                                "/api/telegram_bot/send",
                                                mapOf("message" to txt, "text" to txt)
                                            )
                                            if (code in 200..299 && res?.optBoolean("success", true) == true) {
                                                botMsg = ""
                                                onToast("Mensaje enviado a Telegram")
                                                loadTelegram()
                                            } else {
                                                onToast(res?.optString("error", "Error enviando mensaje") ?: "Error enviando mensaje")
                                            }
                                        }
                                    }
                                ) { Text("Enviar") }
                                FilledTonalButton(onClick = {
                                    scope.launch {
                                        val (res, code) = apiService.apiPostJson(activeUrl, "/api/telegram_bot/test")
                                        onToast(res?.optString("message", res.optString("error", if (code in 200..299) "Ping enviado" else "Error")) ?: "Ping Telegram")
                                        loadTelegram()
                                    }
                                }) { Text("Test Ping") }
                            }
                        }
                    }

                    // Preferencias de notificaciones del Bot
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Text("Alertas automáticas", style = MaterialTheme.typography.titleSmall)
                            val notifyTorrents = botConfig?.optBoolean("notify_completed_torrents", false) == true
                            val notifyNet = botConfig?.optBoolean("notify_network_changes", false) == true
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                Text("Avisar torrents completados", style = MaterialTheme.typography.bodySmall)
                                Switch(
                                    checked = notifyTorrents,
                                    onCheckedChange = { checked ->
                                        scope.launch {
                                            apiService.apiPostJson(activeUrl, "/api/telegram_bot/config", mapOf("notify_completed_torrents" to checked))
                                            loadTelegram()
                                        }
                                    }
                                )
                            }
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                Text("Avisar cambios de red", style = MaterialTheme.typography.bodySmall)
                                Switch(
                                    checked = notifyNet,
                                    onCheckedChange = { checked ->
                                        scope.launch {
                                            apiService.apiPostJson(activeUrl, "/api/telegram_bot/config", mapOf("notify_network_changes" to checked))
                                            loadTelegram()
                                        }
                                    }
                                )
                            }
                        }
                    }

                    // Lista blanca de administradores Telegram
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text("Lista blanca (${allowedUsers.size})", style = MaterialTheme.typography.titleSmall)
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                OutlinedTextField(value = wlChatId, onValueChange = { wlChatId = it }, label = { Text("Chat ID") }, singleLine = true, modifier = Modifier.weight(1f))
                                OutlinedTextField(value = wlUserName, onValueChange = { wlUserName = it }, label = { Text("Nombre") }, singleLine = true, modifier = Modifier.weight(1f))
                            }
                            FilledTonalButton(
                                enabled = wlChatId.isNotBlank(),
                                onClick = {
                                    scope.launch {
                                        val (_, code) = apiService.apiPostJson(
                                            activeUrl,
                                            "/api/telegram_bot/whitelist/add",
                                            mapOf("chat_id" to wlChatId.trim(), "name" to wlUserName.trim())
                                        )
                                        if (code in 200..299) {
                                            wlChatId = ""
                                            wlUserName = ""
                                            onToast("Usuario añadido a lista blanca")
                                            loadTelegram()
                                        } else {
                                            onToast("Error añadiendo usuario")
                                        }
                                    }
                                }
                            ) { Text("Añadir a lista blanca") }
                        }
                    }

                    // Actividad reciente
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                Text("Actividad reciente (${activity.size})", style = MaterialTheme.typography.titleSmall)
                                if (activity.isNotEmpty()) {
                                    TextButton(onClick = {
                                        scope.launch {
                                            apiService.apiPostJson(activeUrl, "/api/telegram_bot/activity/clear")
                                            loadTelegram()
                                        }
                                    }) { Text("Vaciar") }
                                }
                            }
                            if (activity.isEmpty()) {
                                Text("Sin actividad registrada.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            } else {
                                activity.take(15).forEach { ev ->
                                    InfoMetricRow(
                                        ev.optString("title", ev.optString("command", "Evento")),
                                        ev.optString("timestamp", ev.optString("time_str", ""))
                                    )
                                }
                            }
                        }
                    }
                }
            }
            Spacer(Modifier.height(16.dp))
        }
    }
}

// =========================================================================
// 5. SISTEMA (ACTUALIZACIONES 4 CAPAS / CERTIFICADOS / CONSOLA + FALLOS IA / MANUAL / AJUSTES)
// =========================================================================
@Composable
fun NativeSystemTab(
    apiService: ApiService,
    securePreferences: SecurePreferences,
    activeUrl: String,
    rawMetrics: JSONObject?,
    selectedSubTab: String,
    onSelectSubTab: (String) -> Unit,
    serverVersion: String,
    githubAndroidRelease: GithubAndroidReleaseInfo?,
    apkUpdateProgress: Int?,
    apkUpdateStatus: String,
    onTriggerApkUpdate: (GithubAndroidReleaseInfo) -> Unit,
    onThemeChanged: (String) -> Unit,
    onRescanServers: () -> Unit,
    onToast: (String) -> Unit
) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()

    // Updates state
    var verInfo by remember { mutableStateOf<JSONObject?>(null) }
    var ghNativeInfo by remember { mutableStateOf<JSONObject?>(null) }
    var checkingUpdates by remember { mutableStateOf(false) }

    // Certs state
    var devices by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var renameTargetId by remember { mutableStateOf("") }
    var renameInput by remember { mutableStateOf("") }

    // Console & System Faults state
    var consoleWindow by remember { mutableStateOf("24h") }
    var consoleLevel by remember { mutableStateOf("ALL") }
    var consoleQuery by remember { mutableStateOf("") }
    var consoleEntries by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var sysFaults by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var failedUnits by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var aiSummary by remember { mutableStateOf("") }
    var aiBusy by remember { mutableStateOf(false) }

    // Manual expanded sections
    var expandedManualIdx by remember { mutableStateOf<Int?>(0) }
    var syncingDict by remember { mutableStateOf(false) }

    fun loadUpdates(force: Boolean = false) {
        scope.launch {
            checkingUpdates = true
            val (v, _) = apiService.apiGetJson(activeUrl, if (force) "/api/version?refresh=1" else "/api/version", timeoutMs = 10000L)
            if (v != null) verInfo = v
            val (gh, _) = apiService.apiGetJson(activeUrl, if (force) "/api/native/github-releases?refresh=1" else "/api/native/github-releases", timeoutMs = 10000L)
            if (gh != null) ghNativeInfo = gh
            checkingUpdates = false
        }
    }

    fun loadDevices() {
        scope.launch {
            val (obj, _) = apiService.apiGetJson(activeUrl, "/api/auth/devices")
            devices = obj?.optJSONArray("devices").toObjectList()
        }
    }

    fun loadConsoleAndFaults() {
        scope.launch {
            val lvlParam = if (consoleLevel != "ALL") "&level=${urlEnc(consoleLevel)}" else ""
            val qParam = if (consoleQuery.isNotBlank()) "&q=${urlEnc(consoleQuery.trim())}" else ""
            val (obj, _) = apiService.apiGetJson(activeUrl, "/api/system/console-logs?window=$consoleWindow$lvlParam$qParam&limit=200")
            consoleEntries = (obj?.optJSONArray("entries") ?: obj?.optJSONArray("logs")).toObjectList()

            val (faultObj, _) = apiService.apiGetJson(activeUrl, "/api/system/logs?limit=30&refresh=1")
            if (faultObj != null) {
                sysFaults = (faultObj.optJSONArray("logs") ?: faultObj.optJSONArray("entries")).toObjectList()
                failedUnits = faultObj.optJSONArray("failed_units").toObjectList()
            }
        }
    }

    LaunchedEffect(activeUrl, selectedSubTab) {
        if (activeUrl.isBlank()) return@LaunchedEffect
        when (selectedSubTab) {
            "updates" -> loadUpdates(false)
            "certs" -> loadDevices()
            "console" -> loadConsoleAndFaults()
        }
    }

    val activeVerObj = verInfo ?: rawMetrics?.optJSONObject("version_info")
    val srvLocalVer = activeVerObj?.optString("server_version", activeVerObj.optString("current_version", serverVersion))?.ifBlank { serverVersion } ?: serverVersion
    val srvGithubVer = activeVerObj?.optString("remote_version", activeVerObj.optString("github_version", srvLocalVer))?.ifBlank { srvLocalVer } ?: srvLocalVer
    val ubuntuVer = resolveDecoupledClientVersion(
        ghNativeInfo?.optJSONObject("deb")?.optString("local_version"),
        ghNativeInfo?.optString("local_ubuntu_version"),
        activeVerObj?.optString("ubuntu_version")
    )
    val androidVer = BuildConfig.VERSION_NAME.trim().removePrefix("v").removePrefix("V")
    val autoUpdEnabled = activeVerObj?.optBoolean("auto_install_enabled", true) == true
    val recentCommits = activeVerObj?.optJSONArray("recent_commits").toObjectList()

    Column(modifier = Modifier.fillMaxSize()) {
        NativeSubTabRow(
            tabs = listOf(
                "updates" to "Actualizaciones",
                "certs" to "Certificados",
                "console" to "Consola",
                "manual" to "Manual",
                "prefs" to "Ajustes"
            ),
            selected = selectedSubTab,
            onSelect = onSelectSubTab
        )

        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            when (selectedSubTab) {
                "updates" -> {
                    // Tarjetas desacopladas de las 4 versiones (Web, GitHub, Ubuntu, Android)
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                Text("Versiones del Ecosistema", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                                IconButton(enabled = !checkingUpdates, onClick = { loadUpdates(true) }) {
                                    Icon(Icons.Default.Refresh, contentDescription = "Comprobar")
                                }
                            }
                            InfoMetricRow("Servidor web local", if (srvLocalVer.isNotBlank()) "v$srvLocalVer" else "—")
                            InfoMetricRow("GitHub oficial", if (srvGithubVer.isNotBlank()) "v$srvGithubVer" else "—")
                            InfoMetricRow("App Ubuntu (.deb)", "v$ubuntuVer")
                            InfoMetricRow("App Android (.apk)", "v$androidVer${githubAndroidRelease?.let { " · GitHub v${it.latestVersion}" } ?: ""}")
                        }
                    }

                    // Actualización OTA de la APK Android
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text("App Nativa Android (Compose + Material You)", style = MaterialTheme.typography.titleSmall)
                            if (apkUpdateProgress != null) {
                                LinearProgressIndicator(progress = { apkUpdateProgress / 100f }, modifier = Modifier.fillMaxWidth())
                            }
                            if (apkUpdateStatus.isNotBlank()) {
                                Text(apkUpdateStatus, style = MaterialTheme.typography.bodySmall)
                            }
                            if (githubAndroidRelease?.updateAvailable == true) {
                                Button(onClick = { onTriggerApkUpdate(githubAndroidRelease) }) {
                                    Text("Actualizar APK a v${githubAndroidRelease.latestVersion}")
                                }
                            } else {
                                Text("Esta app Android está actualizada (v$androidVer).", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                        }
                    }

                    // Control OTA del Servidor
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text("Servidor Recursos", style = MaterialTheme.typography.titleSmall)
                            InfoMetricRow("Endpoint activo", activeUrl)
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                Text("Actualización automática OTA", style = MaterialTheme.typography.bodySmall)
                                Switch(
                                    checked = autoUpdEnabled,
                                    onCheckedChange = { enabled ->
                                        scope.launch {
                                            val (_, code) = apiService.apiPostJson(activeUrl, "/api/system/auto-update", mapOf("enabled" to enabled))
                                            onToast(if (code in 200..299) "Auto-actualización ${if (enabled) "activada" else "pausada"}" else "Error guardando ajuste")
                                            loadUpdates(false)
                                        }
                                    }
                                )
                            }
                            FilledTonalButton(onClick = {
                                scope.launch {
                                    val (_, code) = apiService.apiPostJson(activeUrl, "/api/system/update", mapOf("force" to true), timeoutMs = 30000L)
                                    onToast(if (code in 200..299) "Actualización del servidor solicitada" else "Sin actualización pendiente")
                                    loadUpdates(true)
                                }
                            }) {
                                Text("Actualizar servidor ahora")
                            }
                        }
                    }

                    // Últimos commits Git del repositorio
                    if (recentCommits.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                Text("Últimos cambios", style = MaterialTheme.typography.titleSmall)
                                recentCommits.take(6).forEach { c ->
                                    val sha = c.optString("short_sha", c.optString("sha", "").take(7))
                                    val msg = c.optString("message", "Actualización")
                                    InfoMetricRow(msg, sha)
                                }
                            }
                        }
                    }
                }
                "certs" -> {
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        FilledTonalButton(onClick = { loadDevices() }) { Text("Actualizar") }
                        OutlinedButton(onClick = {
                            scope.launch {
                                val (_, code) = apiService.apiPostJson(activeUrl, "/api/auth/revoke_all_others")
                                onToast(if (code in 200..299) "Otros certificados revocados" else "Error revocando")
                                loadDevices()
                            }
                        }) {
                            Text("Revocar otros")
                        }
                    }
                    if (devices.isEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Text("No hay dispositivos certificados.", modifier = Modifier.padding(16.dp))
                        }
                    } else {
                        devices.forEach { d ->
                            val devName = d.optString("name", d.optString("hostname", "Dispositivo"))
                            val devId = d.optString("id", d.optString("token_hash", d.optString("token_id", "")))
                            val isCurrent = d.optBoolean("is_current", false)
                            val osInfo = d.optString("os_distro", d.optString("os_info", ""))
                            val ip = d.optString("last_ip", d.optString("ip", ""))
                            val clientsArr = d.optJSONArray("clients").toObjectList()
                            val clientSummary = clientsArr.mapNotNull { it.optString("client_label", it.optString("client_type", "")).takeIf { s -> s.isNotBlank() } }.joinToString(", ")

                            ElevatedCard(Modifier.fillMaxWidth()) {
                                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                        Column(Modifier.weight(1f)) {
                                            Text(devName, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                                            Text(
                                                listOf(osInfo, ip, clientSummary).filter { it.isNotBlank() }.joinToString(" · "),
                                                style = MaterialTheme.typography.bodySmall,
                                                color = MaterialTheme.colorScheme.onSurfaceVariant
                                            )
                                        }
                                        if (isCurrent) {
                                            AssistChip(onClick = {}, label = { Text("Actual", fontSize = 10.sp) })
                                        }
                                    }
                                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                        if (devId.isNotBlank()) {
                                            FilledTonalButton(onClick = {
                                                renameTargetId = devId
                                                renameInput = devName
                                            }) {
                                                Text("Renombrar", fontSize = 12.sp)
                                            }
                                        }
                                        if (!isCurrent && devId.isNotBlank()) {
                                            OutlinedButton(onClick = {
                                                scope.launch {
                                                    val (_, code) = apiService.apiPostJson(
                                                        activeUrl,
                                                        "/api/auth/revoke",
                                                        mapOf("id" to devId, "token_hash" to devId)
                                                    )
                                                    onToast(if (code in 200..299) "Dispositivo revocado" else "Error al revocar")
                                                    loadDevices()
                                                }
                                            }) {
                                                Text("Revocar", fontSize = 12.sp)
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }

                    if (renameTargetId.isNotBlank()) {
                        AlertDialog(
                            onDismissRequest = { renameTargetId = "" },
                            title = { Text("Renombrar dispositivo") },
                            text = {
                                OutlinedTextField(
                                    value = renameInput,
                                    onValueChange = { renameInput = it },
                                    label = { Text("Nuevo nombre") },
                                    singleLine = true,
                                    modifier = Modifier.fillMaxWidth()
                                )
                            },
                            confirmButton = {
                                Button(
                                    enabled = renameInput.isNotBlank(),
                                    onClick = {
                                        val tid = renameTargetId
                                        val newName = renameInput.trim()
                                        renameTargetId = ""
                                        scope.launch {
                                            val (_, code) = apiService.apiPostJson(
                                                activeUrl,
                                                "/api/auth/rename-device",
                                                mapOf("id" to tid, "name" to newName)
                                            )
                                            onToast(if (code in 200..299) "Dispositivo renombrado" else "Error al renombrar")
                                            loadDevices()
                                        }
                                    }
                                ) { Text("Guardar") }
                            },
                            dismissButton = {
                                TextButton(onClick = { renameTargetId = "" }) { Text("Cancelar") }
                            }
                        )
                    }
                }
                "console" -> {
                    // Fallos del sistema + Unidades fallidas + Resumen IA
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                Text("Alertas y fallos del sistema (${sysFaults.size})", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                                IconButton(onClick = { loadConsoleAndFaults() }) {
                                    Icon(Icons.Default.Refresh, contentDescription = "Actualizar")
                                }
                            }
                            if (failedUnits.isNotEmpty()) {
                                failedUnits.take(8).forEach { u ->
                                    InfoMetricRow("Unidad fallida", u.optString("unit", u.optString("name", "—")))
                                }
                            }
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                FilledTonalButton(
                                    enabled = !aiBusy && sysFaults.isNotEmpty(),
                                    onClick = {
                                        scope.launch {
                                            aiBusy = true
                                            val faultsPayload = sysFaults.take(20).map { f ->
                                                mapOf(
                                                    "unit" to f.optString("unit", f.optString("source", "")),
                                                    "category" to f.optString("category", "system"),
                                                    "message" to f.optString("message", f.toString()),
                                                    "timestamp" to f.optString("timestamp", "")
                                                )
                                            }
                                            val (res, _) = apiService.apiPostJson(
                                                activeUrl,
                                                "/api/system/logs/ai-simplify",
                                                mapOf("faults" to faultsPayload, "lang" to (I18nDictionary.activeLocaleOverride.ifBlank { "es" })),
                                                timeoutMs = 20000L
                                            )
                                            aiBusy = false
                                            val items = res?.optJSONArray("insights").toObjectList()
                                            aiSummary = if (items.isNotEmpty()) {
                                                items.joinToString("\n\n") { it ->
                                                    "• ${it.optString("title", "Incidencia")} [${it.optString("severity", "info")}]: ${it.optString("summary", "")}\n  Solución: ${it.optString("solution", "")}"
                                                }
                                            } else {
                                                res?.optString("summary", res.optString("error", "Sin diagnóstico disponible")) ?: "Sin diagnóstico"
                                            }
                                        }
                                    }
                                ) { Text(if (aiBusy) "Analizando..." else "Simplificar con IA") }
                                OutlinedButton(onClick = {
                                    scope.launch {
                                        val (_, code) = apiService.apiPostJson(activeUrl, "/api/system/logs/ack")
                                        onToast(if (code in 200..299) "Alertas confirmadas" else "Error confirmando alertas")
                                        aiSummary = ""
                                        loadConsoleAndFaults()
                                    }
                                }) { Text("Confirmar alertas") }
                            }
                            if (aiSummary.isNotBlank()) {
                                Surface(color = MaterialTheme.colorScheme.secondaryContainer, shape = RoundedCornerShape(12.dp)) {
                                    Text(aiSummary, style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(10.dp))
                                }
                            }
                            if (sysFaults.isNotEmpty()) {
                                sysFaults.take(8).forEach { f ->
                                    Text(
                                        "[${f.optString("unit", f.optString("category", "SYS"))}] ${f.optString("message", "")}",
                                        fontFamily = FontFamily.Monospace,
                                        fontSize = 11.sp,
                                        color = MaterialTheme.colorScheme.error,
                                        maxLines = 2,
                                        overflow = TextOverflow.Ellipsis
                                    )
                                }
                            } else {
                                Text("Sin fallos activos pendientes.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                        }
                    }

                    // Consola en vivo del servicio (24h, niveles, búsqueda)
                    Row(
                        modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        listOf("live" to "En vivo", "1h" to "1h", "6h" to "6h", "24h" to "24h").forEach { (w, lbl) ->
                            FilterChip(selected = consoleWindow == w, onClick = { consoleWindow = w; loadConsoleAndFaults() }, label = { Text(lbl, fontSize = 11.sp) })
                        }
                    }
                    Row(
                        modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        listOf("ALL", "INFO", "WARN", "ERROR", "OTA", "HTTP").forEach { lv ->
                            FilterChip(selected = consoleLevel == lv, onClick = { consoleLevel = lv; loadConsoleAndFaults() }, label = { Text(lv, fontSize = 11.sp) })
                        }
                    }
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                        OutlinedTextField(
                            value = consoleQuery,
                            onValueChange = { consoleQuery = it },
                            label = { Text("Filtrar consola...") },
                            singleLine = true,
                            modifier = Modifier.weight(1f)
                        )
                        FilledTonalButton(onClick = { loadConsoleAndFaults() }) {
                            Icon(Icons.Default.Search, contentDescription = "Filtrar", modifier = Modifier.size(18.dp))
                        }
                    }
                    Surface(
                        color = MaterialTheme.colorScheme.surfaceVariant,
                        shape = RoundedCornerShape(14.dp),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                            if (consoleEntries.isEmpty()) {
                                Text("Sin registros recientes en consola.", fontFamily = FontFamily.Monospace, fontSize = 11.sp)
                            } else {
                                consoleEntries.takeLast(100).forEach { e ->
                                    val line = "${e.optString("time_str", "")} [${e.optString("level", "INFO")}] ${e.optString("source", "")}: ${e.optString("message", e.toString())}"
                                    Text(line, fontFamily = FontFamily.Monospace, fontSize = 11.sp, lineHeight = 15.sp)
                                }
                            }
                        }
                    }
                }
                "manual" -> {
                    val sections = listOf(
                        "Arquitectura 100% Nativa" to "Esta aplicación Android y Android TV está construida íntegramente en Jetpack Compose y Material You sin WebView. Todas las gráficas históricas (1h/6h/24h) y el mapa GeoIP se dibujan nativamente en Canvas GPU.",
                        "Zero-Trust y Reconexión Automática" to "Al abrir la app se busca automáticamente el servidor guardado en LAN y WAN en paralelo. Las credenciales se cifran con Android KeyStore (EncryptedSharedPreferences) y las nuevas conexiones se certifican con la contraseña maestra.",
                        "Control de Red, Seguridad, DNS y Router" to "Ejecuta Speedtest WAN o de Red Local, analiza conexiones GeoIP con IA, gestiona bloqueos Fail2ban con selector de jail, consulta DuckDNS y Pi-hole, despierta o apaga equipos LAN y configura credenciales SSH del router.",
                        "Docker, Systemd, Multimedia y Telegram" to "Inicia, reinicia o detiene contenedores Docker y servicios systemd, consulta Emby y Torrents, y administra el Bot de Telegram con alertas automáticas y lista blanca.",
                        "Modo Android TV y Navegación" to "En pantallas grandes y televisores Android TV se activa automáticamente el raíl lateral izquierdo optimizado para cruceta D-Pad y búsqueda global."
                    )
                    sections.forEachIndexed { idx, (title, body) ->
                        val open = expandedManualIdx == idx
                        ElevatedCard(
                            onClick = { expandedManualIdx = if (open) null else idx },
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Column(Modifier.padding(14.dp)) {
                                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                    Text(title, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                                    Icon(if (open) Icons.Default.ExpandLess else Icons.Default.ExpandMore, contentDescription = null)
                                }
                                if (open) {
                                    Spacer(Modifier.height(6.dp))
                                    Text(body, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                }
                            }
                        }
                    }
                }
                "prefs" -> {
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                            Text("Apariencia Material You", style = MaterialTheme.typography.titleSmall)
                            val curPref = securePreferences.uiTheme.ifBlank { "system" }
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                listOf("system" to "Sistema", "light" to "Claro", "dark" to "Oscuro").forEach { (id, lbl) ->
                                    FilterChip(
                                        selected = curPref == id,
                                        onClick = { onThemeChanged(id) },
                                        label = { Text(lbl) }
                                    )
                                }
                            }
                            HorizontalDivider()
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                Text("Idioma (Diccionario OTA)", style = MaterialTheme.typography.titleSmall)
                                TextButton(
                                    enabled = !syncingDict,
                                    onClick = {
                                        scope.launch {
                                            syncingDict = true
                                            val updated = I18nDictionary.syncFromRemote(ctx, activeUrl)
                                            syncingDict = false
                                            onToast(if (updated) "Diccionario OTA actualizado" else "Diccionario ya está al día")
                                        }
                                    }
                                ) {
                                    Text(if (syncingDict) "Sincronizando..." else "Sincronizar OTA")
                                }
                            }
                            val locales = remember(I18nDictionary.catalogRevision) { I18nDictionary.getSupportedLocales(ctx) }
                            val currentLoc = I18nDictionary.activeLocaleOverride.ifBlank { securePreferences.uiLocale }
                            Row(
                                modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                                horizontalArrangement = Arrangement.spacedBy(8.dp)
                            ) {
                                FilterChip(
                                    selected = currentLoc.isBlank(),
                                    onClick = {
                                        securePreferences.uiLocale = ""
                                        I18nDictionary.setActiveLocale("")
                                        onToast("Idioma automático del sistema")
                                    },
                                    label = { Text("Auto") }
                                )
                                locales.forEach { (code, label) ->
                                    FilterChip(
                                        selected = currentLoc == code,
                                        onClick = {
                                            securePreferences.uiLocale = code
                                            I18nDictionary.setActiveLocale(code)
                                            onToast("Idioma cambiado a $label")
                                        },
                                        label = { Text("$label ($code)", fontSize = 11.sp) }
                                    )
                                }
                            }
                            HorizontalDivider()
                            Button(onClick = onRescanServers) {
                                Icon(Icons.Default.Dns, contentDescription = null, modifier = Modifier.size(16.dp))
                                Spacer(Modifier.width(8.dp))
                                Text("Cambiar o buscar servidor")
                            }
                        }
                    }
                }
            }
            Spacer(Modifier.height(16.dp))
        }
    }
}
