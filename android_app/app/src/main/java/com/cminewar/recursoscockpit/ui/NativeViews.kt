package com.cminewar.recursoscockpit.ui

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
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
        if (!v.isNaN()) out.add(v.toFloat())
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
    onNavigateTab: (Int) -> Unit
) {
    val ctx = LocalContext.current
    val cpu = rawMetrics?.optJSONObject("cpu")
    val ram = rawMetrics?.optJSONObject("ram")
    val gpu = rawMetrics?.optJSONObject("gpu")
    val sys = rawMetrics?.optJSONObject("system")
    val net = rawMetrics?.optJSONObject("network")
    val sec = rawMetrics?.optJSONObject("security")
    val disks = rawMetrics?.optJSONArray("disks").toObjectList()

    val cpuPct = (cpu?.optDouble("usage_percent", 0.0) ?: 0.0).toFloat()
    val cpuTemp = cpu?.optDouble("temp_c", Double.NaN) ?: Double.NaN
    val ramPct = (ram?.optDouble("percent", 0.0) ?: 0.0).toFloat()
    val ramUsed = ram?.optDouble("used_gb", 0.0) ?: 0.0
    val ramTotal = ram?.optDouble("total_gb", 0.0) ?: 0.0
    val gpuAvail = gpu?.optBoolean("available", false) == true
    val gpuPct = if (gpuAvail) (gpu?.optDouble("utilization", 0.0) ?: 0.0).toFloat() else 0f
    val gpuTemp = gpu?.optDouble("temp_c", Double.NaN) ?: Double.NaN

    val rootDisk = disks.firstOrNull { it.optString("mountpoint") == "/" } ?: disks.firstOrNull()
    val diskPct = (rootDisk?.optDouble("percent", 0.0) ?: 0.0).toFloat()
    val diskFree = rootDisk?.optDouble("free_gb", 0.0) ?: 0.0

    val wanRx = net?.optDouble("wan_rx_bps", net.optDouble("rx_bps", 0.0)) ?: 0.0
    val wanTx = net?.optDouble("wan_tx_bps", net.optDouble("tx_bps", 0.0)) ?: 0.0
    val lanRx = net?.optDouble("lan_rx_bps", 0.0) ?: 0.0
    val lanTx = net?.optDouble("lan_tx_bps", 0.0) ?: 0.0
    val hostname = sys?.optString("hostname", "Servidor") ?: "Servidor"
    val uptime = formatUptimeNative(sys?.optLong("uptime_seconds", 0L) ?: 0L)
    val kernel = sys?.optString("kernel", "") ?: ""
    val bannedCount = sec?.optJSONArray("banned_ips")?.length() ?: 0
    val lanOnline = rawMetrics?.optJSONArray("lan_devices")?.length() ?: 0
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
                        onClick = { onNavigateTab(4) },
                        label = { Text(uptime, fontFamily = FontFamily.Monospace, fontSize = 11.sp) }
                    )
                }
                if (kernel.isNotBlank()) {
                    Spacer(Modifier.height(6.dp))
                    Text(
                        text = kernel,
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                }
            }
        }

        // Rejilla 2x2 de KPIs radiales
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            NativeRadialGauge(
                title = "CPU",
                percent = cpuPct,
                valueText = String.format("%.0f%%", cpuPct),
                subtitle = if (!cpuTemp.isNaN()) String.format("%.0f°C", cpuTemp) else "",
                statusText = if (cpuPct >= 85f) "Alta" else if (cpuPct >= 65f) "Media" else "Óptima",
                isDark = isDark,
                modifier = Modifier.weight(1f)
            )
            NativeRadialGauge(
                title = "RAM",
                percent = ramPct,
                valueText = String.format("%.0f%%", ramPct),
                subtitle = String.format("%.1f/%.0f GB", ramUsed, ramTotal),
                statusText = if (ramPct >= 85f) "Saturada" else "Normal",
                isDark = isDark,
                modifier = Modifier.weight(1f)
            )
        }
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            NativeRadialGauge(
                title = "GPU",
                percent = gpuPct,
                valueText = if (gpuAvail) String.format("%.0f%%", gpuPct) else "—",
                subtitle = if (gpuAvail && !gpuTemp.isNaN()) String.format("%.0f°C", gpuTemp) else "Sin carga",
                statusText = if (gpuAvail) (if (gpuPct >= 85f) "Alta" else "Activa") else "Inactiva",
                isDark = isDark,
                level = if (gpuAvail) levelForPercent(gpuPct) else "info",
                modifier = Modifier.weight(1f)
            )
            NativeRadialGauge(
                title = I18nDictionary.t(ctx, "nav.storage", "Disco"),
                percent = diskPct,
                valueText = String.format("%.0f%%", diskPct),
                subtitle = String.format("%.0f GB libres", diskFree),
                statusText = if (diskPct >= 88f) "Lleno" else "Saludable",
                isDark = isDark,
                modifier = Modifier.weight(1f)
            )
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

        // Resumen rápido de red y seguridad
        ElevatedCard(modifier = Modifier.fillMaxWidth(), shape = MaterialTheme.shapes.large) {
            Column(modifier = Modifier.padding(14.dp)) {
                Text("Estado operativo", style = MaterialTheme.typography.titleSmall)
                Spacer(Modifier.height(6.dp))
                InfoMetricRow("WAN (Bajada / Subida)", "${fmtSpeedNative(wanRx)} / ${fmtSpeedNative(wanTx)}")
                InfoMetricRow("LAN Local", "${fmtSpeedNative(lanRx)} / ${fmtSpeedNative(lanTx)}")
                InfoMetricRow("Dispositivos LAN activos", "$lanOnline")
                InfoMetricRow("IPs bloqueadas (Fail2ban)", "$bannedCount")
                Spacer(Modifier.height(10.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilledTonalButton(onClick = { onNavigateTab(1) }, modifier = Modifier.weight(1f)) {
                        Text("Hardware", maxLines = 1)
                    }
                    FilledTonalButton(onClick = { onNavigateTab(2) }, modifier = Modifier.weight(1f)) {
                        Text("Red", maxLines = 1)
                    }
                    FilledTonalButton(onClick = { onNavigateTab(3) }, modifier = Modifier.weight(1f)) {
                        Text("Servicios", maxLines = 1)
                    }
                }
            }
        }
    }
}

// =========================================================================
// 2. EQUIPO (CPU / RAM / GPU / ALMACENAMIENTO)
// =========================================================================
@Composable
fun NativeEquipmentTab(
    apiService: ApiService,
    activeUrl: String,
    rawMetrics: JSONObject?,
    cpuHistory: List<Float>,
    ramHistory: List<Float>,
    isDark: Boolean
) {
    var subTab by remember { mutableStateOf("cpu") }
    var dbCpuHist by remember { mutableStateOf<List<Float>>(emptyList()) }
    var dbRamHist by remember { mutableStateOf<List<Float>>(emptyList()) }

    LaunchedEffect(activeUrl, subTab) {
        if (activeUrl.isNotBlank() && (subTab == "cpu" || subTab == "ram")) {
            val (obj, _) = apiService.apiGetJson(activeUrl, "/api/metrics/history?hours=2")
            val pts = obj?.optJSONArray("points").toObjectList()
            if (pts.size >= 2) {
                dbCpuHist = pts.map { it.optDouble("cpu", 0.0).toFloat() }
                dbRamHist = pts.map { it.optDouble("ram", 0.0).toFloat() }
            }
        }
    }

    val cpu = rawMetrics?.optJSONObject("cpu")
    val ram = rawMetrics?.optJSONObject("ram")
    val gpu = rawMetrics?.optJSONObject("gpu")
    val disks = rawMetrics?.optJSONArray("disks").toObjectList()

    Column(modifier = Modifier.fillMaxSize()) {
        NativeSubTabRow(
            tabs = listOf("cpu" to "CPU", "ram" to "RAM", "gpu" to "GPU", "storage" to "Almacenamiento"),
            selected = subTab,
            onSelect = { subTab = it }
        )
        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            when (subTab) {
                "cpu" -> {
                    val model = cpu?.optString("model", "Procesador") ?: "Procesador"
                    val pct = (cpu?.optDouble("usage_percent", 0.0) ?: 0.0).toFloat()
                    val freq = cpu?.optDouble("freq_mhz", 0.0) ?: 0.0
                    val temp = cpu?.optDouble("temp_c", Double.NaN) ?: Double.NaN
                    val cores = cpu?.optJSONArray("per_core").toFloatList()

                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp)) {
                            Text(model, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                            Spacer(Modifier.height(6.dp))
                            InfoMetricRow("Carga total", String.format("%.1f%%", pct))
                            InfoMetricRow("Frecuencia", String.format("%.0f MHz", freq))
                            if (!temp.isNaN()) InfoMetricRow("Temperatura", String.format("%.1f °C", temp))
                            InfoMetricRow("Hilos activos", "${cores.size}")
                        }
                    }
                    NativeAreaChart(
                        title = "Histórico CPU (SQLite 2h)",
                        seriesA = if (dbCpuHist.size >= 2) dbCpuHist else cpuHistory,
                        unit = "%",
                        fixedMax = 100f,
                        isDark = isDark
                    )
                    if (cores.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp)) {
                                Text("Carga por núcleo", style = MaterialTheme.typography.titleSmall)
                                Spacer(Modifier.height(8.dp))
                                cores.forEachIndexed { idx, v ->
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
                }
                "ram" -> {
                    val pct = (ram?.optDouble("percent", 0.0) ?: 0.0).toFloat()
                    val used = ram?.optDouble("used_gb", 0.0) ?: 0.0
                    val total = ram?.optDouble("total_gb", 0.0) ?: 0.0
                    val avail = ram?.optDouble("available_gb", 0.0) ?: 0.0
                    val swapPct = (ram?.optDouble("swap_percent", 0.0) ?: 0.0).toFloat()
                    val swapUsed = ram?.optDouble("swap_used_gb", 0.0) ?: 0.0
                    val swapTotal = ram?.optDouble("swap_total_gb", 0.0) ?: 0.0

                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp)) {
                            Text("Memoria física y Swap", style = MaterialTheme.typography.titleSmall)
                            Spacer(Modifier.height(8.dp))
                            NativeHorizontalBarRow("RAM Física", pct, String.format("%.1f / %.1f GB", used, total), isDark)
                            if (swapTotal > 0.0) {
                                NativeHorizontalBarRow("Swap / ZRAM", swapPct, String.format("%.1f / %.1f GB", swapUsed, swapTotal), isDark)
                            }
                            Spacer(Modifier.height(6.dp))
                            InfoMetricRow("Disponible", String.format("%.2f GB", avail))
                        }
                    }
                    NativeAreaChart(
                        title = "Histórico RAM (SQLite 2h)",
                        seriesA = if (dbRamHist.size >= 2) dbRamHist else ramHistory,
                        unit = "%",
                        fixedMax = 100f,
                        isDark = isDark,
                        primaryLevel = "info"
                    )
                }
                "gpu" -> {
                    val avail = gpu?.optBoolean("available", false) == true
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp)) {
                            Text(gpu?.optString("name", "GPU") ?: "GPU", style = MaterialTheme.typography.titleSmall)
                            Spacer(Modifier.height(8.dp))
                            if (!avail) {
                                Text(
                                    "No se detectó GPU dedicada con telemetría activa.",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            } else {
                                val util = (gpu?.optDouble("utilization", 0.0) ?: 0.0).toFloat()
                                val vramUsed = gpu?.optDouble("memory_used_mb", 0.0) ?: 0.0
                                val vramTot = gpu?.optDouble("memory_total_mb", 1.0) ?: 1.0
                                val vramPct = ((vramUsed / vramTot.coerceAtLeast(1.0)) * 100.0).toFloat()
                                NativeHorizontalBarRow("Uso GPU", util, String.format("%.0f%%", util), isDark)
                                NativeHorizontalBarRow("VRAM", vramPct, String.format("%.0f / %.0f MB", vramUsed, vramTot), isDark)
                                InfoMetricRow("Temperatura", "${gpu?.optDouble("temp_c", 0.0)?.toInt()} °C")
                                InfoMetricRow("Consumo", String.format("%.1f W", gpu?.optDouble("power_draw_w", 0.0) ?: 0.0))
                            }
                        }
                    }
                }
                "storage" -> {
                    if (disks.isEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Text("Sin particiones reportadas.", modifier = Modifier.padding(16.dp))
                        }
                    } else {
                        disks.forEach { d ->
                            val mount = d.optString("mountpoint", d.optString("device", "/"))
                            val dev = d.optString("device", "")
                            val fs = d.optString("fstype", "")
                            val pct = d.optDouble("percent", 0.0).toFloat()
                            val used = d.optDouble("used_gb", 0.0)
                            val tot = d.optDouble("total_gb", 0.0)
                            val free = d.optDouble("free_gb", 0.0)
                            ElevatedCard(Modifier.fillMaxWidth()) {
                                Column(Modifier.padding(14.dp)) {
                                    Text(mount, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                                    Text("$dev · $fs", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                    Spacer(Modifier.height(6.dp))
                                    NativeHorizontalBarRow(
                                        label = String.format("%.1f GB libres", free),
                                        percent = pct,
                                        rightText = String.format("%.1f / %.1f GB (%.0f%%)", used, tot, pct),
                                        isDark = isDark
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
// 3. RED (TRÁFICO / SPEEDTEST / MAPA GEOIP / SEGURIDAD / DNS / LAN)
// =========================================================================
@Composable
fun NativeNetworkTab(
    apiService: ApiService,
    activeUrl: String,
    rawMetrics: JSONObject?,
    wanRxHistory: List<Float>,
    wanTxHistory: List<Float>,
    lanRxHistory: List<Float>,
    lanTxHistory: List<Float>,
    isDark: Boolean,
    onToast: (String) -> Unit
) {
    val scope = rememberCoroutineScope()
    var subTab by remember { mutableStateOf("traffic") }

    // Speedtest state
    var speedRunning by remember { mutableStateOf(false) }
    var speedStatus by remember { mutableStateOf<JSONObject?>(null) }
    var speedHistory by remember { mutableStateOf<List<JSONObject>>(emptyList()) }

    // GeoIP state
    var geoConnections by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var geoServerNode by remember { mutableStateOf<JSONObject?>(null) }
    var selectedGeoPeer by remember { mutableStateOf<JSONObject?>(null) }

    // Security state
    var banIpInput by remember { mutableStateOf("") }

    // DNS state
    var piholeSummary by remember { mutableStateOf<JSONObject?>(null) }
    var dnsBusy by remember { mutableStateOf(false) }

    // LAN search
    var lanQuery by remember { mutableStateOf("") }

    fun loadSpeedtest() {
        scope.launch {
            val (st, _) = apiService.apiGetJson(activeUrl, "/api/net/speedtest/status")
            if (st != null) {
                speedStatus = st
                speedRunning = st.optBoolean("running", false)
            }
            val (hi, _) = apiService.apiGetJson(activeUrl, "/api/net/speedtest/history?limit=15")
            speedHistory = hi?.optJSONArray("history").toObjectList()
        }
    }

    fun loadGeoMap() {
        scope.launch {
            val (geo, _) = apiService.apiGetJson(activeUrl, "/api/net/geo-connections")
            if (geo != null) {
                geoConnections = geo.optJSONArray("connections").toObjectList()
                geoServerNode = geo.optJSONObject("server")
            }
        }
    }

    fun loadDns() {
        scope.launch {
            val (ph, _) = apiService.apiGetJson(activeUrl, "/api/net/pihole/summary")
            if (ph != null) piholeSummary = ph
        }
    }

    LaunchedEffect(activeUrl, subTab) {
        if (activeUrl.isBlank()) return@LaunchedEffect
        when (subTab) {
            "speed" -> loadSpeedtest()
            "geo" -> loadGeoMap()
            "dns" -> loadDns()
        }
    }

    LaunchedEffect(speedRunning) {
        while (speedRunning && activeUrl.isNotBlank()) {
            delay(2000)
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

    val net = rawMetrics?.optJSONObject("network")
    val sec = rawMetrics?.optJSONObject("security")
    val lanDevices = rawMetrics?.optJSONArray("lan_devices").toObjectList()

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
            selected = subTab,
            onSelect = { subTab = it }
        )

        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            when (subTab) {
                "traffic" -> {
                    val wanRx = net?.optDouble("wan_rx_bps", net.optDouble("rx_bps", 0.0)) ?: 0.0
                    val wanTx = net?.optDouble("wan_tx_bps", net.optDouble("tx_bps", 0.0)) ?: 0.0
                    val lanRx = net?.optDouble("lan_rx_bps", 0.0) ?: 0.0
                    val lanTx = net?.optDouble("lan_tx_bps", 0.0) ?: 0.0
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
                    val ifaces = net?.optJSONArray("interfaces").toObjectList()
                    if (ifaces.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp)) {
                                Text("Interfaces de red", style = MaterialTheme.typography.titleSmall)
                                Spacer(Modifier.height(6.dp))
                                ifaces.forEach { nic ->
                                    val name = nic.optString("name", "")
                                    val ip = nic.optString("ip", "—")
                                    val up = nic.optBoolean("is_up", true)
                                    InfoMetricRow("$name (${if (up) "UP" else "DOWN"})", ip)
                                }
                            }
                        }
                    }
                }
                "speed" -> {
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Text("Speedtest.net", style = MaterialTheme.typography.titleMedium)
                                Button(
                                    enabled = !speedRunning,
                                    onClick = {
                                        scope.launch {
                                            speedRunning = true
                                            val (_, code) = apiService.apiPostJson(activeUrl, "/api/net/speedtest/run")
                                            if (code in 200..299) {
                                                onToast("Test de velocidad iniciado")
                                            } else {
                                                speedRunning = false
                                                onToast("No se pudo iniciar el test")
                                            }
                                        }
                                    }
                                ) {
                                    Text(if (speedRunning) "Midiendo..." else "Ejecutar test")
                                }
                            }
                            if (speedRunning) {
                                LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
                            }
                            val last = speedStatus?.optJSONObject("last_result") ?: speedHistory.firstOrNull()
                            if (last != null) {
                                InfoMetricRow("Bajada", String.format("%.1f Mbps", last.optDouble("download_mbps", 0.0)))
                                InfoMetricRow("Subida", String.format("%.1f Mbps", last.optDouble("upload_mbps", 0.0)))
                                InfoMetricRow("Ping", String.format("%.1f ms", last.optDouble("ping_ms", 0.0)))
                                val srv = last.optString("server_name", "")
                                if (srv.isNotBlank()) InfoMetricRow("Servidor", srv)
                            }
                        }
                    }
                    if (speedHistory.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp)) {
                                Text("Historial reciente", style = MaterialTheme.typography.titleSmall)
                                Spacer(Modifier.height(6.dp))
                                speedHistory.take(10).forEach { h ->
                                    InfoMetricRow(
                                        h.optString("timestamp", "").take(16),
                                        String.format("↓ %.0f · ↑ %.0f Mbps · %.0f ms", h.optDouble("download_mbps", 0.0), h.optDouble("upload_mbps", 0.0), h.optDouble("ping_ms", 0.0))
                                    )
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
                        onSelectConnection = { selectedGeoPeer = it }
                    )
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        FilledTonalButton(onClick = { loadGeoMap() }) {
                            Icon(Icons.Default.Refresh, contentDescription = null, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(6.dp))
                            Text("Actualizar mapa")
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
                                InfoMetricRow("Organización", peer.optString("org", peer.optString("isp", "—")))
                                InfoMetricRow("Dirección", peer.optString("direction", "—"))
                                if (ip.isNotBlank()) {
                                    Button(
                                        colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.error),
                                        onClick = {
                                            scope.launch {
                                                val (_, code) = apiService.apiPostJson(activeUrl, "/api/security/ban", mapOf("ip" to ip))
                                                onToast(if (code in 200..299) "IP $ip bloqueada" else "Error al bloquear IP")
                                            }
                                        }
                                    ) {
                                        Text("Bloquear IP (Fail2ban)")
                                    }
                                }
                            }
                        }
                    }
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp)) {
                            Text("Conexiones detectadas (${geoConnections.size})", style = MaterialTheme.typography.titleSmall)
                            Spacer(Modifier.height(6.dp))
                            geoConnections.take(20).forEach { c ->
                                val ip = c.optString("remote_ip", c.optString("ip", ""))
                                val country = c.optString("country", "")
                                TextButton(
                                    onClick = { selectedGeoPeer = c },
                                    modifier = Modifier.fillMaxWidth(),
                                    contentPadding = PaddingValues(horizontal = 4.dp, vertical = 2.dp)
                                ) {
                                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                        Text(ip, fontFamily = FontFamily.Monospace, fontSize = 12.sp)
                                        Text(country, style = MaterialTheme.typography.bodySmall)
                                    }
                                }
                            }
                        }
                    }
                }
                "security" -> {
                    val banned = sec?.optJSONArray("banned_ips")
                    val bannedList = buildList {
                        if (banned != null) {
                            for (i in 0 until banned.length()) {
                                val item = banned.opt(i)
                                if (item is String) add(item)
                                else if (item is JSONObject) add(item.optString("ip", ""))
                            }
                        }
                    }.filter { it.isNotBlank() }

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
                            Button(
                                enabled = banIpInput.isNotBlank(),
                                onClick = {
                                    val ip = banIpInput.trim()
                                    scope.launch {
                                        val (_, code) = apiService.apiPostJson(activeUrl, "/api/security/ban", mapOf("ip" to ip))
                                        if (code in 200..299) {
                                            banIpInput = ""
                                            onToast("IP $ip bloqueada")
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
                            Text("IPs bloqueadas activas (${bannedList.size})", style = MaterialTheme.typography.titleSmall)
                            Spacer(Modifier.height(6.dp))
                            if (bannedList.isEmpty()) {
                                Text("Sin IPs bloqueadas actualmente.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            } else {
                                bannedList.forEach { ip ->
                                    Row(
                                        modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp),
                                        horizontalArrangement = Arrangement.SpaceBetween,
                                        verticalAlignment = Alignment.CenterVertically
                                    ) {
                                        Text(ip, fontFamily = FontFamily.Monospace, fontSize = 13.sp)
                                        OutlinedButton(onClick = {
                                            scope.launch {
                                                val (_, code) = apiService.apiPostJson(activeUrl, "/api/security/unban", mapOf("ip" to ip))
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
                }
                "dns" -> {
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text("DuckDNS y DNS local", style = MaterialTheme.typography.titleSmall)
                            Button(
                                enabled = !dnsBusy,
                                onClick = {
                                    scope.launch {
                                        dnsBusy = true
                                        val (_, code) = apiService.apiPostJson(activeUrl, "/api/net/duckdns/update")
                                        dnsBusy = false
                                        onToast(if (code in 200..299) "DuckDNS actualizado" else "Error actualizando DuckDNS")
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
                            if (piholeSummary == null) {
                                Text("Sin telemetría de Pi-hole disponible.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            } else {
                                InfoMetricRow("Consultas totales", "${piholeSummary?.optLong("queries_total", piholeSummary?.optLong("dns_queries_today", 0L) ?: 0L)}")
                                InfoMetricRow("Bloqueadas", "${piholeSummary?.optLong("queries_blocked", piholeSummary?.optLong("ads_blocked_today", 0L) ?: 0L)}")
                                val pct = piholeSummary?.optDouble("percent_blocked", piholeSummary?.optDouble("ads_percentage_today", 0.0) ?: 0.0) ?: 0.0
                                InfoMetricRow("Tasa de bloqueo", String.format("%.1f%%", pct))
                            }
                        }
                    }
                }
                "lan" -> {
                    OutlinedTextField(
                        value = lanQuery,
                        onValueChange = { lanQuery = it },
                        label = { Text("Filtrar dispositivos LAN...") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )
                    val filtered = lanDevices.filter { d ->
                        val q = lanQuery.trim().lowercase()
                        q.isEmpty() ||
                            d.optString("name", "").lowercase().contains(q) ||
                            d.optString("ip", "").lowercase().contains(q) ||
                            d.optString("mac", "").lowercase().contains(q)
                    }
                    if (filtered.isEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Text("No se encontraron dispositivos LAN.", modifier = Modifier.padding(16.dp))
                        }
                    } else {
                        filtered.forEach { dev ->
                            val name = dev.optString("name", "").ifBlank { dev.optString("hostname", "Dispositivo") }
                            val ip = dev.optString("ip", "")
                            val mac = dev.optString("mac", "")
                            ElevatedCard(Modifier.fillMaxWidth()) {
                                Row(
                                    modifier = Modifier.fillMaxWidth().padding(14.dp),
                                    horizontalArrangement = Arrangement.SpaceBetween,
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    Column(Modifier.weight(1f)) {
                                        Text(name, style = MaterialTheme.typography.titleSmall, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                        Text("$ip · $mac", fontFamily = FontFamily.Monospace, fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                    }
                                    if (mac.isNotBlank()) {
                                        FilledTonalButton(onClick = {
                                            scope.launch {
                                                val (_, code) = apiService.apiPostJson(activeUrl, "/api/net/wol", mapOf("mac" to mac))
                                                onToast(if (code in 200..299) "Paquete WoL enviado a $name" else "Error enviando WoL")
                                            }
                                        }) {
                                            Text("WoL")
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
// 4. PROGRAMAS (PROCESOS / DOCKER / SERVICIOS / MULTIMEDIA / TELEGRAM)
// =========================================================================
@Composable
fun NativeProgramsTab(
    apiService: ApiService,
    activeUrl: String,
    rawMetrics: JSONObject?,
    isDark: Boolean,
    onToast: (String) -> Unit
) {
    val scope = rememberCoroutineScope()
    var subTab by remember { mutableStateOf("processes") }
    var procFilter by remember { mutableStateOf("") }
    var botStatus by remember { mutableStateOf<JSONObject?>(null) }
    var botMsg by remember { mutableStateOf("") }

    LaunchedEffect(activeUrl, subTab) {
        if (activeUrl.isNotBlank() && subTab == "telegram") {
            val (st, _) = apiService.apiGetJson(activeUrl, "/api/telegram/status")
            if (st != null) botStatus = st
        }
    }

    val procs = rawMetrics?.optJSONArray("processes").toObjectList()
    val docker = rawMetrics?.optJSONArray("docker").toObjectList()
    val services = rawMetrics?.optJSONArray("services").toObjectList()
    val emby = rawMetrics?.optJSONObject("emby")
    val torrents = rawMetrics?.optJSONObject("torrents")

    Column(modifier = Modifier.fillMaxSize()) {
        NativeSubTabRow(
            tabs = listOf(
                "processes" to "Procesos",
                "docker" to "Docker",
                "services" to "Servicios",
                "media" to "Multimedia",
                "telegram" to "Telegram"
            ),
            selected = subTab,
            onSelect = { subTab = it }
        )

        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            when (subTab) {
                "processes" -> {
                    OutlinedTextField(
                        value = procFilter,
                        onValueChange = { procFilter = it },
                        label = { Text("Buscar proceso o PID...") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )
                    val filtered = procs.filter { p ->
                        val q = procFilter.trim().lowercase()
                        q.isEmpty() || p.optString("name", "").lowercase().contains(q) || p.optString("pid", "").contains(q)
                    }.take(35)
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp)) {
                            filtered.forEach { p ->
                                val name = p.optString("name", "proc")
                                val pid = p.optInt("pid", 0)
                                val cpuP = p.optDouble("cpu_percent", 0.0).toFloat()
                                val memMb = p.optDouble("memory_mb", 0.0)
                                NativeHorizontalBarRow(
                                    label = "$name (#$pid)",
                                    percent = cpuP.coerceIn(0f, 100f),
                                    rightText = String.format("%.1f%% · %.0f MB", cpuP, memMb),
                                    isDark = isDark
                                )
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
                            ElevatedCard(Modifier.fillMaxWidth()) {
                                Column(Modifier.padding(14.dp)) {
                                    Text(c.optString("name", "Contenedor"), style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                                    InfoMetricRow("Imagen", c.optString("image", "—"))
                                    InfoMetricRow("Estado", c.optString("status", c.optString("state", "—")))
                                }
                            }
                        }
                    }
                }
                "services" -> {
                    if (services.isEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Text("Sin servicios systemd monitorizados.", modifier = Modifier.padding(16.dp))
                        }
                    } else {
                        services.forEach { s ->
                            val name = s.optString("name", s.optString("unit", ""))
                            val active = s.optString("status", s.optString("active", "unknown"))
                            ElevatedCard(Modifier.fillMaxWidth()) {
                                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                        Text(name, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                                        Text(active, fontFamily = FontFamily.Monospace, fontSize = 12.sp)
                                    }
                                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                        listOf("start" to "Iniciar", "restart" to "Reiniciar", "stop" to "Detener").forEach { (act, lbl) ->
                                            FilledTonalButton(
                                                onClick = {
                                                    scope.launch {
                                                        val (_, code) = apiService.apiPostJson(
                                                            activeUrl,
                                                            "/api/service/action",
                                                            mapOf("service" to name, "action" to act)
                                                        )
                                                        onToast(if (code in 200..299) "$name: $lbl OK" else "Error ejecutando $lbl en $name")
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
                            Text("Emby Media Server", style = MaterialTheme.typography.titleSmall)
                            Spacer(Modifier.height(6.dp))
                            val sessions = emby?.optJSONArray("sessions").toObjectList()
                            InfoMetricRow("Sesiones activas", "${sessions.size}")
                            sessions.forEach { sess ->
                                InfoMetricRow(
                                    sess.optString("user", "Usuario"),
                                    sess.optString("title", sess.optString("now_playing", "Reproduciendo"))
                                )
                            }
                        }
                    }
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp)) {
                            Text("Descargas Torrents", style = MaterialTheme.typography.titleSmall)
                            Spacer(Modifier.height(6.dp))
                            val items = torrents?.optJSONArray("items").toObjectList()
                            InfoMetricRow("Activos", "${items.size}")
                            items.take(12).forEach { t ->
                                val pct = t.optDouble("progress", 0.0).toFloat()
                                NativeHorizontalBarRow(
                                    label = t.optString("name", "Torrent"),
                                    percent = pct,
                                    rightText = String.format("%.0f%%", pct),
                                    isDark = isDark,
                                    level = "info"
                                )
                            }
                        }
                    }
                }
                "telegram" -> {
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text("Bot de Telegram", style = MaterialTheme.typography.titleSmall)
                            InfoMetricRow("Estado", if (botStatus?.optBoolean("running", false) == true) "Activo" else "Detenido")
                            OutlinedTextField(
                                value = botMsg,
                                onValueChange = { botMsg = it },
                                label = { Text("Enviar mensaje de prueba o aviso") },
                                modifier = Modifier.fillMaxWidth()
                            )
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                Button(
                                    enabled = botMsg.isNotBlank(),
                                    onClick = {
                                        val txt = botMsg.trim()
                                        scope.launch {
                                            val (_, code) = apiService.apiPostJson(activeUrl, "/api/telegram/send", mapOf("message" to txt))
                                            if (code in 200..299) {
                                                botMsg = ""
                                                onToast("Mensaje enviado")
                                            } else {
                                                onToast("Error enviando mensaje")
                                            }
                                        }
                                    }
                                ) {
                                    Text("Enviar")
                                }
                                FilledTonalButton(onClick = {
                                    scope.launch {
                                        val (_, code) = apiService.apiPostJson(activeUrl, "/api/telegram/test")
                                        onToast(if (code in 200..299) "Ping Telegram enviado" else "Error en ping Telegram")
                                    }
                                }) {
                                    Text("Test Ping")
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
// 5. SISTEMA (ACTUALIZACIONES / CERTIFICADOS / CONSOLA / MANUAL / AJUSTES)
// =========================================================================
@Composable
fun NativeSystemTab(
    apiService: ApiService,
    securePreferences: SecurePreferences,
    activeUrl: String,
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
    var subTab by remember { mutableStateOf("updates") }

    // Certs state
    var devices by remember { mutableStateOf<List<JSONObject>>(emptyList()) }

    // Console state
    var consoleLines by remember { mutableStateOf<List<String>>(emptyList()) }
    var aiSummary by remember { mutableStateOf("") }
    var aiBusy by remember { mutableStateOf(false) }

    // Manual expanded sections
    var expandedManualIdx by remember { mutableStateOf<Int?>(0) }

    fun loadDevices() {
        scope.launch {
            val (obj, _) = apiService.apiGetJson(activeUrl, "/api/auth/devices")
            devices = obj?.optJSONArray("devices").toObjectList()
        }
    }

    fun loadConsoleLogs() {
        scope.launch {
            val (obj, _) = apiService.apiGetJson(activeUrl, "/api/system/console-logs")
            val arr = obj?.optJSONArray("logs")
            consoleLines = buildList {
                if (arr != null) {
                    for (i in 0 until arr.length()) {
                        val el = arr.opt(i)
                        if (el is String) add(el)
                        else if (el is JSONObject) add("[${el.optString("level", "INFO")}] ${el.optString("message", el.toString())}")
                    }
                }
            }
        }
    }

    LaunchedEffect(activeUrl, subTab) {
        if (activeUrl.isBlank()) return@LaunchedEffect
        when (subTab) {
            "certs" -> loadDevices()
            "console" -> loadConsoleLogs()
        }
    }

    Column(modifier = Modifier.fillMaxSize()) {
        NativeSubTabRow(
            tabs = listOf(
                "updates" to "Actualizaciones",
                "certs" to "Certificados",
                "console" to "Consola",
                "manual" to "Manual",
                "prefs" to "Ajustes"
            ),
            selected = subTab,
            onSelect = { subTab = it }
        )

        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            when (subTab) {
                "updates" -> {
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text("App Nativa Android (Compose + Material You)", style = MaterialTheme.typography.titleSmall)
                            InfoMetricRow("Versión instalada", "v${BuildConfig.VERSION_NAME}")
                            InfoMetricRow("Última en GitHub", githubAndroidRelease?.let { "v${it.latestVersion}" } ?: "Al día")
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
                            }
                        }
                    }
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text("Servidor Recursos", style = MaterialTheme.typography.titleSmall)
                            InfoMetricRow("Versión servidor", if (serverVersion.isNotBlank()) "v$serverVersion" else "—")
                            InfoMetricRow("Endpoint activo", activeUrl)
                            FilledTonalButton(onClick = {
                                scope.launch {
                                    val (_, code) = apiService.apiPostJson(activeUrl, "/api/system/update")
                                    onToast(if (code in 200..299) "Actualización del servidor solicitada" else "Sin actualización pendiente")
                                }
                            }) {
                                Text("Comprobar actualización del servidor")
                            }
                        }
                    }
                }
                "certs" -> {
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        FilledTonalButton(onClick = { loadDevices() }) { Text("Actualizar") }
                        OutlinedButton(onClick = {
                            scope.launch {
                                val (_, code) = apiService.apiPostJson(activeUrl, "/api/auth/revoke-others")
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
                            val devId = d.optString("id", d.optString("token_id", ""))
                            val isCurrent = d.optBoolean("is_current", false)
                            ElevatedCard(Modifier.fillMaxWidth()) {
                                Row(
                                    modifier = Modifier.fillMaxWidth().padding(14.dp),
                                    horizontalArrangement = Arrangement.SpaceBetween,
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    Column(Modifier.weight(1f)) {
                                        Text(devName, style = MaterialTheme.typography.titleSmall)
                                        Text(
                                            "${d.optString("client_label", "")} · ${d.optString("ip", "")}",
                                            style = MaterialTheme.typography.bodySmall,
                                            color = MaterialTheme.colorScheme.onSurfaceVariant
                                        )
                                    }
                                    if (isCurrent) {
                                        AssistChip(onClick = {}, label = { Text("Actual") })
                                    } else if (devId.isNotBlank()) {
                                        OutlinedButton(onClick = {
                                            scope.launch {
                                                val (_, code) = apiService.apiPostJson(activeUrl, "/api/auth/revoke", mapOf("id" to devId))
                                                onToast(if (code in 200..299) "Dispositivo revocado" else "Error al revocar")
                                                loadDevices()
                                            }
                                        }) {
                                            Text("Revocar")
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
                "console" -> {
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        FilledTonalButton(onClick = { loadConsoleLogs() }) { Text("Refrescar") }
                        FilledTonalButton(
                            enabled = !aiBusy && consoleLines.isNotEmpty(),
                            onClick = {
                                scope.launch {
                                    aiBusy = true
                                    val (res, _) = apiService.apiPostJson(
                                        activeUrl,
                                        "/api/system/logs/ai-simplify",
                                        mapOf("logs" to consoleLines.takeLast(80))
                                    )
                                    aiBusy = false
                                    aiSummary = res?.optString("summary", res?.optString("explanation", "")) ?: ""
                                }
                            }
                        ) {
                            Text(if (aiBusy) "Analizando..." else "Resumen IA")
                        }
                        OutlinedButton(onClick = { consoleLines = emptyList(); aiSummary = "" }) {
                            Text("Limpiar")
                        }
                    }
                    if (aiSummary.isNotBlank()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp)) {
                                Text("Diagnóstico simplificado", style = MaterialTheme.typography.titleSmall)
                                Spacer(Modifier.height(4.dp))
                                Text(aiSummary, style = MaterialTheme.typography.bodySmall)
                            }
                        }
                    }
                    Surface(
                        color = MaterialTheme.colorScheme.surfaceVariant,
                        shape = RoundedCornerShape(14.dp),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Column(Modifier.padding(12.dp)) {
                            if (consoleLines.isEmpty()) {
                                Text("Sin registros recientes en consola.", fontFamily = FontFamily.Monospace, fontSize = 11.sp)
                            } else {
                                consoleLines.takeLast(80).forEach { line ->
                                    Text(line, fontFamily = FontFamily.Monospace, fontSize = 11.sp, lineHeight = 15.sp)
                                }
                            }
                        }
                    }
                }
                "manual" -> {
                    val sections = listOf(
                        "Arquitectura 100% Nativa" to "Esta aplicación Android y Android TV está construida íntegramente en Jetpack Compose y Material You sin WebView. Todas las gráficas y el mapa GeoIP se dibujan nativamente en Canvas GPU.",
                        "Zero-Trust y Reconexión Automática" to "Al abrir la app se busca el servidor guardado en LAN y WAN en paralelo. Las credenciales se protegen con Android KeyStore (EncryptedSharedPreferences) y las nuevas conexiones se certifican con la contraseña maestra.",
                        "Control de Red, Seguridad y WoL" to "Ejecuta Speedtest.net desde el servidor, consulta conexiones GeoIP interactivas con zoom táctil, gestiona bloqueos Fail2ban, actualiza DuckDNS y despierta equipos LAN con Wake-on-LAN.",
                        "Modo Android TV y Navegación" to "En pantallas grandes y televisores Android TV se activa automáticamente el raíl lateral izquierdo optimizado para cruceta D-Pad y lectura a distancia."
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
                            Text("Idiomas OTA disponibles", style = MaterialTheme.typography.titleSmall)
                            val locales = remember(I18nDictionary.catalogRevision) { I18nDictionary.getSupportedLocales(ctx) }
                            Text(
                                locales.joinToString(" · ") { "${it.second} (${it.first})" },
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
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
