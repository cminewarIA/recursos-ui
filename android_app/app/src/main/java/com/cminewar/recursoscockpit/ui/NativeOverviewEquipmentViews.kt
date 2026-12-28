package com.cminewar.recursoscockpit.ui

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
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
import com.cminewar.recursoscockpit.data.ApiService
import com.cminewar.recursoscockpit.data.ConnectionMode
import com.cminewar.recursoscockpit.i18n.I18nDictionary
import kotlinx.coroutines.launch
import org.json.JSONObject

// =========================================================================
// 1. INICIO (RESUMEN EJECUTIVO)
// =========================================================================
@Composable
fun NativeOverviewTab(
    apiService: ApiService,
    rawMetrics: JSONObject?,
    cpuHistory: List<Float>,
    cpuTempHistory: List<Float>,
    gpuHistory: List<Float>,
    gpuTempHistory: List<Float>,
    wanRxHistory: List<Float>,
    wanTxHistory: List<Float>,
    lanRxHistory: List<Float>,
    lanTxHistory: List<Float>,
    connectionMode: ConnectionMode,
    activeUrl: String,
    isDark: Boolean,
    onNavigateSection: (Int, String?) -> Unit,
    onToast: (String) -> Unit
) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    val activeLocale = I18nDictionary.activeLocaleOverride

    var inspectorReq by remember { mutableStateOf<ChartInspectorRequest?>(null) }
    var devicesDialogTab by remember { mutableStateOf<String?>(null) }
    var shutdownConfirm by remember { mutableStateOf<Triple<String, String, String>?>(null) }
    var aiFaultSummary by remember { mutableStateOf<String?>(null) }
    var aiFaultErrorQuery by remember { mutableStateOf<String?>(null) }
    var aiFaultItems by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var aiLoading by remember { mutableStateOf(false) }

    val cpu = rawMetrics?.optJSONObject("cpu")
    val ram = rawMetrics?.optJSONObject("ram")
    val gpu = rawMetrics?.optJSONObject("gpu")
    val sys = rawMetrics?.optJSONObject("system")
    val sec = rawMetrics?.optJSONObject("security")
    val f2b = sec?.optJSONObject("fail2ban")
    val wifiSum = rawMetrics?.optJSONObject("wifi_summary")
    val sysErrs = rawMetrics?.optJSONObject("system_errors_summary") ?: rawMetrics?.optJSONObject("system_errors")
    val disksRaw = rawMetrics?.optJSONArray("disks").toObjectList()
    val wifiClients = rawMetrics?.optJSONArray("wifi_clients").toObjectList()

    // Deduplicación de discos por pool / dispositivo físico
    val dedupDisks = remember(disksRaw) {
        val seen = HashSet<String>()
        disksRaw.filter { d ->
            val key = d.optString("pool_id", d.optString("device", d.optString("mountpoint", ""))).ifBlank { d.optString("label", "") }
            seen.add(key)
        }
    }

    val cpuPct = (cpu?.optDouble("usage_percent", 0.0) ?: 0.0).toFloat()
    val cpuTemp = cpu?.optDouble("temp_c", Double.NaN) ?: Double.NaN
    val ramPct = (ram?.optDouble("percent", 0.0) ?: 0.0).toFloat()
    val ramUsedBytes = ram?.optDouble("used_bytes", 0.0) ?: 0.0
    val ramTotalBytes = ram?.optDouble("total_bytes", 0.0) ?: 0.0

    val gpuAvail = gpu?.optBoolean("available", false) == true || gpu?.optBoolean("active", false) == true
    val gpuPct = if (gpuAvail) {
        (gpu?.optDouble("gpu_util_percent", gpu.optDouble("usage_percent", 0.0)) ?: 0.0).toFloat()
    } else 0f
    val gpuTemp = gpu?.optDouble("temp_c", gpu.optDouble("temperature", Double.NaN)) ?: Double.NaN

    val rootDisk = dedupDisks.firstOrNull { it.optString("mountpoint") == "/" } ?: dedupDisks.firstOrNull()
    val diskPct = (rootDisk?.optDouble("percent", 0.0) ?: 0.0).toFloat()
    val diskFreeBytes = rootDisk?.optDouble("free_bytes", 0.0) ?: 0.0

    val routerAvail = wifiSum?.optBoolean("router_wan_available", false) == true
    val wanRx = if (routerAvail) wifiSum?.optDouble("router_wan_rx_bytes_sec", 0.0) ?: 0.0 else 0.0
    val wanTx = if (routerAvail) wifiSum?.optDouble("router_wan_tx_bytes_sec", 0.0) ?: 0.0 else 0.0

    val hostname = sys?.optString("hostname", "Servidor") ?: "Servidor"
    val osStr = sys?.optString("os", "") ?: ""
    val uptimeStr = sys?.optString("uptime_str", "")?.takeIf { it.isNotBlank() }
        ?: formatUptimeNative(sys?.optLong("uptime_seconds", 0L) ?: 0L)
    val kernel = sys?.optString("kernel", "") ?: ""
    val bannedCount = f2b?.optInt("total_banned", f2b.optInt("currently_banned", 0)) ?: 0
    val lanOnline = wifiSum?.optInt("online_clients", -1)?.takeIf { it >= 0 } ?: wifiClients.count { it.optBoolean("online", false) }
    val totalErrors = sysErrs?.optInt("total_errors", sysErrs.optInt("total", 0)) ?: 0
    val failedUnits = sysErrs?.optJSONArray("failed_units").toObjectList()
    val modeTag = if (connectionMode == ConnectionMode.CONNECTED_WAN) "WAN HTTPS" else "LAN Directa"

    val homeDevices = remember(wifiClients) {
        wifiClients.sortedWith(compareByDescending<JSONObject> { it.optBoolean("online", false) }.thenBy { it.optString("name", "") }).take(6)
    }

    inspectorReq?.let { req ->
        NativeChartInspectorDialog(req, apiService, activeUrl, isDark) { inspectorReq = null }
    }
    devicesDialogTab?.let { tabId ->
        NetworkDevicesDialog(tabId, rawMetrics, apiService, activeUrl, onToast) { devicesDialogTab = null }
    }
    shutdownConfirm?.let { (mac, ip, name) ->
        DestructiveConfirmDialog(
            title = I18nDictionary.t(ctx, "status.power_confirm_title", "¿Apagar dispositivo?"),
            message = "$name ($ip)",
            confirmLabel = I18nDictionary.t(ctx, "overview.sleep_btn", "Apagar"),
            onConfirm = {
                scope.launch {
                    val (r, c) = apiService.apiPostJson(activeUrl, "/api/wol/shutdown", mapOf("mac" to mac, "ip" to ip, "name" to name))
                    onToast(formatApiError(r, c, "Apagado enviado a $name"))
                }
            },
            onDismiss = { shutdownConfirm = null }
        )
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        // Banner de errores + botón Simplificar con IA
        if (totalErrors > 0 || failedUnits.isNotEmpty()) {
            ElevatedCard(
                modifier = Modifier.fillMaxWidth(),
                colors = CardDefaults.elevatedCardColors(containerColor = MaterialTheme.colorScheme.errorContainer)
            ) {
                Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                        Row(Modifier.weight(1f), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            Icon(Icons.Default.Warning, contentDescription = null, tint = MaterialTheme.colorScheme.error)
                            Column {
                                Text(
                                    I18nDictionary.t(ctx, "overview.errors_banner", "{count} aviso(s) reciente(s)", mapOf("count" to maxOf(totalErrors, failedUnits.size))),
                                    fontWeight = FontWeight.Bold,
                                    color = MaterialTheme.colorScheme.onErrorContainer
                                )
                                val names = failedUnits.take(3).mapNotNull { it.optString("unit", "").ifBlank { null } }
                                if (names.isNotEmpty()) {
                                    Text(names.joinToString(", "), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onErrorContainer)
                                }
                            }
                        }
                    }
                    AdaptiveActionFlow {
                        Button(
                            enabled = !aiLoading,
                            onClick = {
                                scope.launch {
                                    aiLoading = true
                                    aiFaultSummary = null
                                    aiFaultErrorQuery = null
                                    val faults = failedUnits.take(5).map { u ->
                                        mapOf(
                                            "unit" to u.optString("unit", "systemd"),
                                            "message" to u.optString("description", u.optString("sub", "fault"))
                                        )
                                    }
                                    val (res, code) = apiService.apiPostJson(
                                        activeUrl,
                                        "/api/system/logs/ai-simplify",
                                        mapOf("faults" to faults, "lang" to activeLocale.ifBlank { "es" }),
                                        timeoutMs = 20000L
                                    )
                                    aiLoading = false
                                    val errStr = res?.optString("error", "")?.trim().orEmpty()
                                    if (code != 200 || res == null || errStr.isNotBlank()) {
                                        val errMsg = errStr.ifBlank { formatApiError(res, code, "Error en la simplificación por IA") }
                                        aiFaultItems = emptyList()
                                        aiFaultSummary = errMsg
                                        aiFaultErrorQuery = sanitizeGoogleErrorQuery(
                                            res?.optString("google_query", "")?.takeIf { it.isNotBlank() }
                                                ?: "linux systemd $errMsg"
                                        )
                                    } else {
                                        val insights = res.optJSONObject("insights")
                                        val found = mutableListOf<JSONObject>()
                                        insights?.keys()?.forEach { k ->
                                            val it = insights.optJSONObject(k) ?: return@forEach
                                            found.add(it)
                                        }
                                        aiFaultItems = found.take(5)
                                        aiFaultSummary = if (found.isEmpty()) "Revisado" else null
                                        aiFaultErrorQuery = null
                                    }
                                }
                            }
                        ) {
                            Text(if (aiLoading) I18nDictionary.t(ctx, "more.ai_fault_simplifying", "Analizando...") else I18nDictionary.t(ctx, "more.ai_fault_simplify_btn", "Simplificar con IA"), fontSize = 11.sp)
                        }
                        OutlinedButton(onClick = { onNavigateSection(4, "console") }) {
                            Text(I18nDictionary.t(ctx, "overview.open_full_log", "Consola"), fontSize = 11.sp)
                        }
                    }
                    aiFaultItems.forEach { it ->
                        Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                            Text(
                                "[${it.optString("danger_level", "medium").uppercase()}] ${it.optString("title", it.optString("unit", ""))}: ${it.optString("summary", "")} → ${it.optString("solution", "")}",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onErrorContainer
                            )
                            TextButton(
                                onClick = {
                                    val q = it.optString("google_query", "").ifBlank {
                                        "${it.optString("unit", "")} ${it.optString("title", "")} ${it.optString("summary", "")}".trim()
                                    }
                                    openGoogleErrorSearch(ctx, q, onToast)
                                },
                                contentPadding = PaddingValues(horizontal = 6.dp, vertical = 0.dp)
                            ) {
                                Icon(Icons.Default.Search, contentDescription = null, modifier = Modifier.size(14.dp))
                                Spacer(Modifier.width(4.dp))
                                Text(I18nDictionary.t(ctx, "more.ai_fault_search_google", "Buscar en Google"), fontSize = 11.sp)
                            }
                        }
                    }
                    aiFaultSummary?.let { summary ->
                        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                            Text(summary, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onErrorContainer)
                            aiFaultErrorQuery?.let { errQ ->
                                OutlinedButton(
                                    onClick = { openGoogleErrorSearch(ctx, errQ, onToast) },
                                    contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp)
                                ) {
                                    Icon(Icons.Default.Search, contentDescription = null, modifier = Modifier.size(14.dp))
                                    Spacer(Modifier.width(4.dp))
                                    Text(I18nDictionary.t(ctx, "more.ai_fault_error_google_btn", "Buscar error en Google"), fontSize = 11.sp)
                                }
                            }
                        }
                    }
                }
            }
        }

        // Hero ejecutivo
        ElevatedCard(modifier = Modifier.fillMaxWidth(), shape = MaterialTheme.shapes.extraLarge) {
            Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            hostname,
                            style = MaterialTheme.typography.titleLarge,
                            fontWeight = FontWeight.Bold,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                        Text(
                            "${activeUrl.removePrefix("https://").removePrefix("http://")} · $modeTag",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            fontFamily = FontFamily.Monospace,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                    AssistChip(
                        onClick = { onNavigateSection(4, "updates") },
                        label = { Text(uptimeStr, fontFamily = FontFamily.Monospace, fontSize = 11.sp) }
                    )
                }
                val osLine = listOf(osStr, kernel).filter { it.isNotBlank() }.joinToString(" · ")
                if (osLine.isNotBlank()) {
                    Text(osLine, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
                Row(modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    AssistChip(
                        onClick = { devicesDialogTab = "devices" },
                        leadingIcon = { Icon(Icons.Default.Devices, contentDescription = null, modifier = Modifier.size(16.dp)) },
                        label = { Text("$lanOnline ${I18nDictionary.t(ctx, "network.subtabs.devices", "Dispositivos")}", fontSize = 11.sp) }
                    )
                    AssistChip(
                        onClick = { devicesDialogTab = "bandwidth" },
                        leadingIcon = { Icon(Icons.Default.Speed, contentDescription = null, modifier = Modifier.size(16.dp)) },
                        label = { Text("↓ ${formatRateNative(wanRx)} · ↑ ${formatRateNative(wanTx)}", fontFamily = FontFamily.Monospace, fontSize = 11.sp) }
                    )
                    AssistChip(
                        onClick = { onNavigateSection(2, "security") },
                        leadingIcon = { Icon(Icons.Default.Security, contentDescription = null, modifier = Modifier.size(16.dp)) },
                        label = { Text("$bannedCount Fail2ban", fontSize = 11.sp) }
                    )
                }
            }
        }

        // 4 Anillos radiales clicables (4 en fila en tablet/DeX/TV, 2x2 en móvil)
        AdaptiveFourUpGrid(
            a = { mod ->
                NativeRadialGauge(
                    title = "CPU",
                    percent = cpuPct,
                    centerText = String.format("%.0f%%", cpuPct),
                    subText = if (!cpuTemp.isNaN()) String.format("%.0f °C", cpuTemp) else "Uso",
                    isDark = isDark,
                    modifier = mod,
                    onClick = { onNavigateSection(1, "cpu") }
                )
            },
            b = { mod ->
                NativeRadialGauge(
                    title = "RAM",
                    percent = ramPct,
                    centerText = String.format("%.0f%%", ramPct),
                    subText = if (ramTotalBytes > 0) "${formatBytesNative(ramUsedBytes)}/${formatBytesNative(ramTotalBytes)}" else "Mem",
                    isDark = isDark,
                    modifier = mod,
                    onClick = { onNavigateSection(1, "ram") }
                )
            },
            c = { mod ->
                NativeRadialGauge(
                    title = "GPU",
                    percent = gpuPct,
                    centerText = if (gpuAvail) String.format("%.0f%%", gpuPct) else "—",
                    subText = if (!gpuTemp.isNaN()) String.format("%.0f °C", gpuTemp) else (gpu?.optString("name", "GPU")?.take(16) ?: "GPU"),
                    isDark = isDark,
                    modifier = mod,
                    onClick = { onNavigateSection(1, "gpu") }
                )
            },
            d = { mod ->
                NativeRadialGauge(
                    title = I18nDictionary.t(ctx, "overview.exec_storage", "Discos"),
                    percent = diskPct,
                    centerText = String.format("%.0f%%", diskPct),
                    subText = if (diskFreeBytes > 0) "${formatBytesNative(diskFreeBytes)} libres" else "/",
                    isDark = isDark,
                    modifier = mod,
                    onClick = { onNavigateSection(1, "storage") }
                )
            }
        )

        // 4 Gráficas en vivo Dual-Axis expandibles (2 columnas en tablet/DeX/TV, 1 en móvil)
        AdaptivePairRow(
            first = {
                NativeAreaChart(
                    title = I18nDictionary.t(ctx, "hardware.cpu.chart_live_title", "CPU + Temperatura"),
                    primaryValues = cpuHistory,
                    rightAxisValues = cpuTempHistory,
                    unit = "%",
                    rightAxisUnit = "°C",
                    isDark = isDark,
                    maxFixed = 100f,
                    primaryLabel = "CPU",
                    rightAxisLabel = "°C",
                    onExpand = {
                        inspectorReq = ChartInspectorRequest(
                            title = "CPU + Temperatura",
                            kind = "metrics",
                            specs = listOf(
                                InspectorSeriesSpec("cpu", "CPU", "%", "nominal", false),
                                InspectorSeriesSpec("cpu_temp", "Temp", "°C", "temp", true)
                            ),
                            unit = "%",
                            livePrimary = cpuHistory,
                            liveRight = cpuTempHistory
                        )
                    }
                )
            },
            second = {
                NativeAreaChart(
                    title = I18nDictionary.t(ctx, "hardware.gpu.chart_live_title", "GPU + Temperatura"),
                    primaryValues = gpuHistory,
                    rightAxisValues = gpuTempHistory,
                    unit = "%",
                    rightAxisUnit = "°C",
                    isDark = isDark,
                    maxFixed = 100f,
                    primaryLabel = "GPU",
                    rightAxisLabel = "°C",
                    onExpand = {
                        inspectorReq = ChartInspectorRequest(
                            title = "GPU + Temperatura",
                            kind = "metrics",
                            specs = listOf(
                                InspectorSeriesSpec("gpu", "GPU", "%", "secondary", false),
                                InspectorSeriesSpec("gpu_temp", "Temp", "°C", "temp", true)
                            ),
                            unit = "%",
                            livePrimary = gpuHistory,
                            liveRight = gpuTempHistory
                        )
                    }
                )
            }
        )

        AdaptivePairRow(
            first = {
                NativeAreaChart(
                    title = I18nDictionary.t(ctx, "hardware.net.chart_live_title", "Internet (WAN)"),
                    primaryValues = wanRxHistory.map { it / 1024f },
                    secondaryValues = wanTxHistory.map { it / 1024f },
                    unit = "KB/s",
                    isDark = isDark,
                    primaryLabel = "↓ DL",
                    secondaryLabel = "↑ UL",
                    onExpand = {
                        inspectorReq = ChartInspectorRequest(
                            title = "Internet (WAN)",
                            kind = "metrics",
                            specs = listOf(
                                InspectorSeriesSpec("net_wan_rx", "DL", "MB/s", "nominal", false),
                                InspectorSeriesSpec("net_wan_tx", "UL", "MB/s", "info", false)
                            ),
                            unit = "MB/s"
                        )
                    }
                )
            },
            second = {
                NativeAreaChart(
                    title = I18nDictionary.t(ctx, "hardware.net.local_net", "Red Local (LAN)"),
                    primaryValues = lanRxHistory.map { it / 1024f },
                    secondaryValues = lanTxHistory.map { it / 1024f },
                    unit = "KB/s",
                    isDark = isDark,
                    primaryLevel = "secondary",
                    secondaryLevel = "warning",
                    primaryLabel = "↓ LAN",
                    secondaryLabel = "↑ LAN",
                    onExpand = {
                        inspectorReq = ChartInspectorRequest(
                            title = "Red Local (LAN)",
                            kind = "metrics",
                            specs = listOf(
                                InspectorSeriesSpec("net_lan_rx", "LAN DL", "MB/s", "secondary", false),
                                InspectorSeriesSpec("net_lan_tx", "LAN UL", "MB/s", "warning", false)
                            ),
                            unit = "MB/s"
                        )
                    }
                )
            }
        )

        // Discos deduplicados por pool con historial individual
        if (dedupDisks.isNotEmpty()) {
            ElevatedCard(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                        Text(I18nDictionary.t(ctx, "hardware.storage.title", "Almacenamiento"), style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                        TextButton(onClick = { onNavigateSection(1, "storage") }) {
                            Text(I18nDictionary.t(ctx, "overview.see_equipment_detail", "Ver más"))
                        }
                    }
                    dedupDisks.take(5).forEach { d ->
                        val lbl = d.optString("label", d.optString("mountpoint", "/")).ifBlank { d.optString("device", "Disco") }
                        val devId = d.optString("device", d.optString("mountpoint", "/"))
                        val pct = d.optDouble("percent", 0.0).toFloat()
                        val freeB = d.optDouble("free_bytes", 0.0)
                        val tC = d.optDouble("temp_c", Double.NaN)
                        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            Box(Modifier.weight(1f)) {
                                NativeHorizontalBarRow(
                                    label = if (!tC.isNaN()) "$lbl (${String.format("%.0f°C", tC)})" else lbl,
                                    percent = pct,
                                    rightText = "${String.format("%.0f%%", pct)} · ${formatBytesNative(freeB)}",
                                    isDark = isDark
                                )
                            }
                            IconButton(
                                onClick = {
                                    inspectorReq = ChartInspectorRequest(
                                        title = lbl,
                                        kind = "entity",
                                        specs = listOf(
                                            InspectorSeriesSpec("disk_r", "Lectura", "MB/s", "nominal", false),
                                            InspectorSeriesSpec("disk_w", "Escritura", "MB/s", "info", false),
                                            InspectorSeriesSpec("disk_temp", "Temp", "°C", "temp", true)
                                        ),
                                        unit = "MB/s",
                                        entityKind = "disk",
                                        entityId = devId
                                    )
                                },
                                modifier = Modifier.size(30.dp)
                            ) {
                                Icon(Icons.Default.Timeline, contentDescription = "Historial", modifier = Modifier.size(16.dp))
                            }
                        }
                    }
                }
            }
        }

        // Aparatos domésticos LAN (WoL y Apagar)
        if (homeDevices.isNotEmpty()) {
            ElevatedCard(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                        Text(I18nDictionary.t(ctx, "overview.home_devices_title", "Aparatos Domésticos"), style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                        TextButton(onClick = { devicesDialogTab = "devices" }) {
                            Text(I18nDictionary.t(ctx, "overview.view_all", "Ver todos"))
                        }
                    }
                    homeDevices.forEach { d ->
                        val nm = d.optString("name", d.optString("hostname", d.optString("ip", "Equipo"))).ifBlank { "Equipo" }
                        val ip = d.optString("ip", "")
                        val mac = d.optString("mac", "")
                        val onl = d.optBoolean("online", false)
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                            Column(Modifier.weight(1f)) {
                                Text(nm, style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Medium, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                Text("$ip · ${if (onl) "Online" else "Offline"}", fontFamily = FontFamily.Monospace, fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                            Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                                if (mac.isNotBlank()) {
                                    OutlinedButton(
                                        onClick = {
                                            scope.launch {
                                                val (r, c) = apiService.apiPostJson(activeUrl, "/api/wol/wake", mapOf("mac" to mac, "ip" to ip, "name" to nm))
                                                onToast(formatApiError(r, c, "WoL → $nm"))
                                            }
                                        },
                                        contentPadding = PaddingValues(horizontal = 10.dp, vertical = 2.dp)
                                    ) { Text("WoL", fontSize = 11.sp) }
                                }
                                val isProtectedHost = d.optBoolean("is_server", false) || d.optBoolean("is_gateway", false)
                                if (onl && ip.isNotBlank() && !isProtectedHost) {
                                    TextButton(onClick = { shutdownConfirm = Triple(mac, ip, nm) }) {
                                        Text(I18nDictionary.t(ctx, "overview.sleep_btn", "Apagar"), color = MaterialTheme.colorScheme.error, fontSize = 11.sp)
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
        Spacer(Modifier.height(12.dp))
    }
}

// =========================================================================
// 2. EQUIPO (CPU, RAM, GPU, ALMACENAMIENTO)
// =========================================================================
@Composable
fun NativeEquipmentTab(
    apiService: ApiService,
    activeUrl: String,
    rawMetrics: JSONObject?,
    selectedSubTab: String,
    onSelectSubTab: (String) -> Unit,
    cpuHistory: List<Float>,
    cpuTempHistory: List<Float>,
    ramHistory: List<Float>,
    gpuHistory: List<Float>,
    gpuTempHistory: List<Float>,
    diskReadHistory: List<Float>,
    diskWriteHistory: List<Float>,
    isDark: Boolean
) {
    val ctx = LocalContext.current
    var windowSec by remember { mutableIntStateOf(3600) }
    var cpuMode by remember { mutableStateOf("usage") }
    var gpuMode by remember { mutableStateOf("usage") }
    var histSeries by remember { mutableStateOf<JSONObject?>(null) }
    var inspectorReq by remember { mutableStateOf<ChartInspectorRequest?>(null) }

    LaunchedEffect(activeUrl, selectedSubTab, windowSec) {
        if (activeUrl.isNotBlank()) {
            val (obj, _) = apiService.apiGetJson(activeUrl, "/api/metrics/history?window_sec=$windowSec&limit=180")
            histSeries = obj?.optJSONObject("series")
        }
    }

    val cpu = rawMetrics?.optJSONObject("cpu")
    val ram = rawMetrics?.optJSONObject("ram")
    val gpu = rawMetrics?.optJSONObject("gpu")
    val disksRaw = rawMetrics?.optJSONArray("disks").toObjectList()
    val procs = rawMetrics?.optJSONArray("system_processes").toObjectList()

    val dedupDisks = remember(disksRaw) {
        val seen = HashSet<String>()
        disksRaw.filter { d ->
            val key = d.optString("pool_id", d.optString("device", d.optString("mountpoint", ""))).ifBlank { d.optString("label", "") }
            seen.add(key)
        }
    }

    val windowLabel = when (windowSec) {
        1200 -> "20m"
        3600 -> "1h"
        21600 -> "6h"
        else -> "24h"
    }

    inspectorReq?.let { req ->
        NativeChartInspectorDialog(req, apiService, activeUrl, isDark) { inspectorReq = null }
    }

    Column(modifier = Modifier.fillMaxSize()) {
        NativeSubTabRow(
            tabs = listOf(
                "cpu" to "CPU",
                "ram" to "RAM",
                "gpu" to "GPU",
                "storage" to I18nDictionary.t(ctx, "hardware.storage.title", "Almacenamiento")
            ),
            selected = selectedSubTab,
            onSelect = onSelectSubTab
        )
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .horizontalScroll(rememberScrollState())
                .padding(horizontal = 16.dp, vertical = 2.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            listOf(1200 to "20m", 3600 to "1h", 21600 to "6h", 86400 to "24h").forEach { (secVal, lbl) ->
                FilterChip(selected = windowSec == secVal, onClick = { windowSec = secVal }, label = { Text(lbl, fontSize = 11.sp) })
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
                    val model = cpu?.optString("model", "CPU") ?: "CPU"
                    val pct = (cpu?.optDouble("usage_percent", 0.0) ?: 0.0).toFloat()
                    val freq = cpu?.optDouble("freq_mhz", 0.0) ?: 0.0
                    val temp = cpu?.optDouble("temp_c", Double.NaN) ?: Double.NaN
                    val phys = cpu?.optInt("physical_cores", 0) ?: 0
                    val logi = cpu?.optInt("logical_cores", 0) ?: 0
                    val load1 = cpu?.optDouble("load_1m", Double.NaN) ?: Double.NaN
                    val load5 = cpu?.optDouble("load_5m", 0.0) ?: 0.0
                    val load15 = cpu?.optDouble("load_15m", 0.0) ?: 0.0
                    val cores = (cpu?.optJSONArray("per_core_percent") ?: cpu?.optJSONArray("per_core")).toFloatList()
                    // Clave real en server.py es temp_sensors (fallback thermal_sensors)
                    val sensors = (cpu?.optJSONArray("temp_sensors") ?: cpu?.optJSONArray("thermal_sensors")).toObjectList()

                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp)) {
                            Text(model, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                            Spacer(Modifier.height(6.dp))
                            InfoMetricRow(I18nDictionary.t(ctx, "hardware.cpu.usage_current", "Carga total"), String.format("%.1f%%", pct))
                            InfoMetricRow(I18nDictionary.t(ctx, "hardware.cpu.cores_summary", "Núcleos / Hilos", mapOf("model" to model, "cores" to phys)), "$phys / $logi")
                            if (freq > 0) InfoMetricRow(I18nDictionary.t(ctx, "hardware.cpu.base_freq", "Frecuencia"), String.format("%.0f MHz", freq))
                            if (!temp.isNaN()) InfoMetricRow("Temperatura", String.format("%.1f °C", temp))
                            if (!load1.isNaN()) InfoMetricRow(
                                I18nDictionary.t(
                                    ctx,
                                    "hardware.cpu.load_avg",
                                    "Carga media",
                                    mapOf("l1" to String.format("%.2f", load1), "l5" to String.format("%.2f", load5), "l15" to String.format("%.2f", load15))
                                ),
                                String.format("%.2f / %.2f", load1, load5)
                            )
                        }
                    }

                    Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        listOf("usage" to "Uso + °C", "power" to "Potencia + °C", "freq" to "MHz", "times" to "User/Sys", "load" to "Load 1m/5m").forEach { (id, lbl) ->
                            FilterChip(selected = cpuMode == id, onClick = { cpuMode = id }, label = { Text(lbl, fontSize = 11.sp) })
                        }
                    }

                    val sPrimary = when (cpuMode) {
                        "power" -> histSeries?.optJSONArray("cpu_power").toFloatList()
                        "freq" -> histSeries?.optJSONArray("cpu_freq").toFloatList()
                        "times" -> histSeries?.optJSONArray("cpu_user").toFloatList()
                        "load" -> histSeries?.optJSONArray("cpu_load_1m").toFloatList()
                        else -> histSeries?.optJSONArray("cpu").toFloatList().ifEmpty { cpuHistory }
                    }
                    val sSecondary = when (cpuMode) {
                        "times" -> histSeries?.optJSONArray("cpu_system").toFloatList()
                        "load" -> histSeries?.optJSONArray("cpu_load_5m").toFloatList()
                        else -> emptyList()
                    }
                    val sRight = if (cpuMode in listOf("usage", "power")) histSeries?.optJSONArray("cpu_temp").toFloatList().ifEmpty { cpuTempHistory } else emptyList()
                    val unitCpu = when (cpuMode) { "power" -> "W"; "freq" -> "MHz"; "load" -> ""; else -> "%" }

                    NativeAreaChart(
                        title = "CPU ($windowLabel)",
                        primaryValues = sPrimary,
                        secondaryValues = sSecondary,
                        rightAxisValues = sRight,
                        unit = unitCpu,
                        rightAxisUnit = "°C",
                        isDark = isDark,
                        maxFixed = if (unitCpu == "%") 100f else null,
                        onExpand = {
                            inspectorReq = ChartInspectorRequest(
                                title = "CPU · $cpuMode",
                                kind = "metrics",
                                specs = buildList {
                                    when (cpuMode) {
                                        "power" -> { add(InspectorSeriesSpec("cpu_power", "W", "W", "nominal", false)); add(InspectorSeriesSpec("cpu_temp", "°C", "°C", "temp", true)) }
                                        "freq" -> add(InspectorSeriesSpec("cpu_freq", "MHz", "MHz", "info", false))
                                        "times" -> { add(InspectorSeriesSpec("cpu_user", "User", "%", "nominal", false)); add(InspectorSeriesSpec("cpu_system", "Sys", "%", "warning", false)) }
                                        "load" -> { add(InspectorSeriesSpec("cpu_load_1m", "1m", "", "nominal", false)); add(InspectorSeriesSpec("cpu_load_5m", "5m", "", "info", false)) }
                                        else -> { add(InspectorSeriesSpec("cpu", "CPU", "%", "nominal", false)); add(InspectorSeriesSpec("cpu_temp", "°C", "°C", "temp", true)) }
                                    }
                                },
                                unit = unitCpu
                            )
                        }
                    )

                    if (cores.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Text(I18nDictionary.t(ctx, "hardware.cpu.threads_load", "Uso por núcleo lógico", mapOf("cores" to logi)), style = MaterialTheme.typography.titleSmall)
                                cores.chunked(2).forEachIndexed { rowIdx, pair ->
                                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                                        pair.forEachIndexed { colIdx, cVal ->
                                            Box(Modifier.weight(1f)) {
                                                NativeHorizontalBarRow("Core ${rowIdx * 2 + colIdx}", cVal, String.format("%.0f%%", cVal), isDark)
                                            }
                                        }
                                        if (pair.size == 1) Spacer(Modifier.weight(1f))
                                    }
                                }
                            }
                        }
                    }

                    if (sensors.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                    Text(I18nDictionary.t(ctx, "hardware.cpu.graph_probes_title", "Sondas Térmicas"), style = MaterialTheme.typography.titleSmall)
                                    TextButton(onClick = {
                                        inspectorReq = ChartInspectorRequest(
                                            title = "Sondas CPU",
                                            kind = "entity",
                                            specs = listOf(InspectorSeriesSpec("temp_c", "°C", "°C", "temp", false)),
                                            unit = "°C",
                                            entityKind = "cpu_sensor",
                                            entityId = "*"
                                        )
                                    }) { Text("Comparar", fontSize = 11.sp) }
                                }
                                sensors.take(12).forEach { s ->
                                    val sLabel = s.optString("label", s.optString("name", "Sensor"))
                                    val sTemp = s.optDouble("temp_c", Double.NaN)
                                    if (!sTemp.isNaN()) {
                                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                            Text(sLabel, style = MaterialTheme.typography.bodySmall, modifier = Modifier.weight(1f))
                                            TextButton(onClick = {
                                                inspectorReq = ChartInspectorRequest(
                                                    title = sLabel,
                                                    kind = "entity",
                                                    specs = listOf(InspectorSeriesSpec("temp_c", sLabel, "°C", "temp", false)),
                                                    unit = "°C",
                                                    entityKind = "cpu_sensor",
                                                    entityId = sLabel
                                                )
                                            }) {
                                                Text(String.format("%.1f °C", sTemp), fontFamily = FontFamily.Monospace)
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }

                    if (procs.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Text("Top procesos CPU", style = MaterialTheme.typography.titleSmall)
                                val topP = procs.sortedByDescending { it.optDouble("cpu_norm_percent", it.optDouble("cpu_percent", 0.0)) }.take(8)
                                val maxCpu = topP.maxOfOrNull { it.optDouble("cpu_norm_percent", it.optDouble("cpu_percent", 0.0)).toFloat() }?.coerceAtLeast(10f) ?: 100f
                                topP.forEach { p ->
                                    val c = p.optDouble("cpu_norm_percent", p.optDouble("cpu_percent", 0.0)).toFloat()
                                    NativeHorizontalBarRow(p.optString("name", "proc"), c, String.format("%.1f%%", c), isDark, maxValue = maxCpu)
                                }
                            }
                        }
                    }
                }

                "ram" -> {
                    val pct = (ram?.optDouble("percent", 0.0) ?: 0.0).toFloat()
                    val usedB = ram?.optDouble("used_bytes", 0.0) ?: 0.0
                    val totB = ram?.optDouble("total_bytes", 0.0) ?: 0.0
                    val cacheB = ram?.optDouble("cached_bytes", 0.0) ?: 0.0
                    val swapPct = (ram?.optDouble("swap_percent", 0.0) ?: 0.0).toFloat()
                    val zram = ram?.optBoolean("zram_active", false) == true

                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp)) {
                            Text(I18nDictionary.t(ctx, "hardware.ram.title", "Memoria RAM"), style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                            Spacer(Modifier.height(6.dp))
                            InfoMetricRow(I18nDictionary.t(ctx, "hardware.ram.active_series", "Activa"), "${formatBytesNative(usedB)} (${String.format("%.1f%%", pct)})")
                            InfoMetricRow(I18nDictionary.t(ctx, "hardware.ram.installed_total", "Total"), formatBytesNative(totB))
                            InfoMetricRow(I18nDictionary.t(ctx, "hardware.ram.cached_fast", "Caché"), formatBytesNative(cacheB))
                            InfoMetricRow(I18nDictionary.t(ctx, "hardware.ram.disk_swap", "Swap"), "${String.format("%.1f%%", swapPct)} ${if (zram) "· ZRAM" else ""}".trim())
                        }
                    }

                    NativeAreaChart(
                        title = "RAM ($windowLabel)",
                        primaryValues = histSeries?.optJSONArray("ram").toFloatList().ifEmpty { ramHistory },
                        secondaryValues = histSeries?.optJSONArray("ram_total").toFloatList(),
                        unit = "%",
                        isDark = isDark,
                        maxFixed = 100f,
                        primaryLabel = "Activa",
                        secondaryLabel = "Con caché",
                        onExpand = {
                            inspectorReq = ChartInspectorRequest(
                                title = "Memoria RAM",
                                kind = "metrics",
                                specs = listOf(
                                    InspectorSeriesSpec("ram", "Activa", "%", "nominal", false),
                                    InspectorSeriesSpec("ram_total", "Con caché", "%", "info", false)
                                ),
                                unit = "%"
                            )
                        }
                    )

                    if (procs.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Text("Top procesos RAM", style = MaterialTheme.typography.titleSmall)
                                val topM = procs.sortedByDescending { it.optDouble("mem_percent", 0.0) }.take(8)
                                val maxM = topM.maxOfOrNull { it.optDouble("mem_percent", 0.0).toFloat() }?.coerceAtLeast(10f) ?: 100f
                                topM.forEach { p ->
                                    val m = p.optDouble("mem_percent", 0.0).toFloat()
                                    NativeHorizontalBarRow(p.optString("name", "proc"), m, String.format("%.1f%%", m), isDark, level = "info", maxValue = maxM)
                                }
                            }
                        }
                    }
                }

                "gpu" -> {
                    val gName = gpu?.optString("name", "GPU")?.ifBlank { "GPU" } ?: "GPU"
                    val util = (gpu?.optDouble("gpu_util_percent", gpu.optDouble("usage_percent", 0.0)) ?: 0.0).toFloat()
                    val vramUsed = gpu?.optDouble("memory_used_mb", (gpu.optDouble("memory_used", 0.0)) / (1024.0 * 1024.0)) ?: 0.0
                    val vramTot = gpu?.optDouble("memory_total_mb", (gpu.optDouble("memory_total", 0.0)) / (1024.0 * 1024.0)) ?: 0.0
                    val vramPct = if (vramTot > 0) ((vramUsed / vramTot) * 100.0).toFloat() else 0f
                    val gTemp = gpu?.optDouble("temp_c", gpu.optDouble("temperature", Double.NaN)) ?: Double.NaN
                    val gPower = gpu?.optDouble("power_draw_w", gpu.optDouble("power_w", Double.NaN)) ?: Double.NaN
                    val gDriver = gpu?.optString("driver_version", gpu.optString("driver", "")) ?: ""

                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Text(gName, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                            if (gDriver.isNotBlank()) InfoMetricRow("Driver", gDriver)
                            if (!gTemp.isNaN()) InfoMetricRow("Temperatura", String.format("%.0f °C", gTemp))
                            if (!gPower.isNaN()) InfoMetricRow(I18nDictionary.t(ctx, "hardware.gpu.power_draw", "Potencia"), String.format("%.1f W", gPower))
                            NativeHorizontalBarRow("GPU", util, String.format("%.0f%%", util), isDark)
                            NativeHorizontalBarRow("VRAM", vramPct, String.format("%.0f / %.0f MB", vramUsed, vramTot), isDark, level = "info")
                        }
                    }

                    Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        listOf("usage" to "Uso + °C", "vram" to "VRAM %", "clocks" to "Relojes", "power" to "Potencia", "enc" to "Enc/Dec", "pcie" to "PCIe").forEach { (id, lbl) ->
                            FilterChip(selected = gpuMode == id, onClick = { gpuMode = id }, label = { Text(lbl, fontSize = 11.sp) })
                        }
                    }

                    val gp1 = when (gpuMode) {
                        "vram" -> histSeries?.optJSONArray("gpu_vram_pct").toFloatList()
                        "clocks" -> histSeries?.optJSONArray("gpu_clk_gfx").toFloatList()
                        "power" -> histSeries?.optJSONArray("gpu_power").toFloatList()
                        "enc" -> histSeries?.optJSONArray("gpu_enc").toFloatList()
                        "pcie" -> histSeries?.optJSONArray("gpu_pcie_rx").toFloatList()
                        else -> histSeries?.optJSONArray("gpu").toFloatList().ifEmpty { gpuHistory }
                    }
                    val gp2 = when (gpuMode) {
                        "vram" -> histSeries?.optJSONArray("gpu_mem_ctrl").toFloatList()
                        "clocks" -> histSeries?.optJSONArray("gpu_clk_mem").toFloatList()
                        "enc" -> histSeries?.optJSONArray("gpu_dec").toFloatList()
                        "pcie" -> histSeries?.optJSONArray("gpu_pcie_tx").toFloatList()
                        else -> emptyList()
                    }
                    val gRight = if (gpuMode in listOf("usage", "power")) histSeries?.optJSONArray("gpu_temp").toFloatList().ifEmpty { gpuTempHistory } else emptyList()
                    val gUnit = when (gpuMode) { "clocks" -> "MHz"; "power" -> "W"; "pcie" -> "MB/s"; else -> "%" }

                    NativeAreaChart(
                        title = "GPU · $gpuMode ($windowLabel)",
                        primaryValues = gp1,
                        secondaryValues = gp2,
                        rightAxisValues = gRight,
                        unit = gUnit,
                        rightAxisUnit = "°C",
                        isDark = isDark,
                        primaryLevel = "secondary",
                        maxFixed = if (gUnit == "%") 100f else null,
                        onExpand = {
                            inspectorReq = ChartInspectorRequest(
                                title = "GPU · $gpuMode",
                                kind = "metrics",
                                specs = buildList {
                                    when (gpuMode) {
                                        "vram" -> {
                                            add(InspectorSeriesSpec("gpu_vram_pct", "VRAM %", "%", "secondary", false))
                                            add(InspectorSeriesSpec("gpu_mem_ctrl", "Mem Ctrl", "%", "info", false))
                                        }
                                        "clocks" -> {
                                            add(InspectorSeriesSpec("gpu_clk_gfx", "GFX", "MHz", "secondary", false))
                                            add(InspectorSeriesSpec("gpu_clk_mem", "MEM", "MHz", "info", false))
                                        }
                                        "power" -> {
                                            add(InspectorSeriesSpec("gpu_power", "W", "W", "secondary", false))
                                            add(InspectorSeriesSpec("gpu_temp", "°C", "°C", "temp", true))
                                        }
                                        "enc" -> {
                                            add(InspectorSeriesSpec("gpu_enc", "ENC", "%", "secondary", false))
                                            add(InspectorSeriesSpec("gpu_dec", "DEC", "%", "info", false))
                                        }
                                        "pcie" -> {
                                            add(InspectorSeriesSpec("gpu_pcie_rx", "PCIe RX", "MB/s", "secondary", false))
                                            add(InspectorSeriesSpec("gpu_pcie_tx", "PCIe TX", "MB/s", "info", false))
                                        }
                                        else -> {
                                            add(InspectorSeriesSpec("gpu", "GPU", "%", "secondary", false))
                                            add(InspectorSeriesSpec("gpu_temp", "°C", "°C", "temp", true))
                                        }
                                    }
                                },
                                unit = gUnit,
                                livePrimary = gp1,
                                liveSecondary = gp2,
                                liveRight = gRight
                            )
                        }
                    )

                    val gpuProcs = gpu?.optJSONArray("processes").toObjectList()
                    if (gpuProcs.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Text("Procesos GPU (${gpuProcs.size})", style = MaterialTheme.typography.titleSmall)
                                gpuProcs.take(10).forEach { gp ->
                                    val pName = gp.optString("name", gp.optString("command", "Proceso GPU"))
                                    val vMb = gp.optDouble("vram_mb", gp.optDouble("memory_used_mb", 0.0))
                                    InfoMetricRow(pName, String.format("%.0f MB", vMb))
                                }
                            }
                        }
                    }
                }

                "storage" -> {
                    val drSeries = histSeries?.optJSONArray("disk_r").toFloatList().ifEmpty { diskReadHistory.map { it / (1024f * 1024f) } }
                    val dwSeries = histSeries?.optJSONArray("disk_w").toFloatList().ifEmpty { diskWriteHistory.map { it / (1024f * 1024f) } }

                    NativeAreaChart(
                        title = "${I18nDictionary.t(ctx, "hardware.storage.read", "Lectura")} / ${I18nDictionary.t(ctx, "hardware.storage.write", "Escritura")} ($windowLabel)",
                        primaryValues = drSeries,
                        secondaryValues = dwSeries,
                        unit = "MB/s",
                        isDark = isDark,
                        primaryLabel = "Lectura",
                        secondaryLabel = "Escritura",
                        onExpand = {
                            inspectorReq = ChartInspectorRequest(
                                title = "E/S de Almacenamiento",
                                kind = "metrics",
                                specs = listOf(
                                    InspectorSeriesSpec("disk_r", "Lectura", "MB/s", "nominal", false),
                                    InspectorSeriesSpec("disk_w", "Escritura", "MB/s", "info", false)
                                ),
                                unit = "MB/s"
                            )
                        }
                    )

                    dedupDisks.forEach { d ->
                        val lbl = d.optString("label", d.optString("mountpoint", "/")).ifBlank { d.optString("device", "Disco") }
                        val dev = d.optString("device", d.optString("mountpoint", "/"))
                        val pct = d.optDouble("percent", 0.0).toFloat()
                        val used = d.optDouble("used_bytes", 0.0)
                        val tot = d.optDouble("total_bytes", 0.0)
                        val tempC = d.optDouble("temp_c", Double.NaN)
                        val rB = d.optDouble("read_bytes_sec", 0.0)
                        val wB = d.optDouble("write_bytes_sec", 0.0)
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                    Text(lbl, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f))
                                    TextButton(onClick = {
                                        inspectorReq = ChartInspectorRequest(
                                            title = lbl,
                                            kind = "entity",
                                            specs = listOf(
                                                InspectorSeriesSpec("disk_r", "Lectura", "MB/s", "nominal", false),
                                                InspectorSeriesSpec("disk_w", "Escritura", "MB/s", "info", false),
                                                InspectorSeriesSpec("disk_temp", "Temp", "°C", "temp", true)
                                            ),
                                            unit = "MB/s",
                                            entityKind = "disk",
                                            entityId = dev
                                        )
                                    }) { Text("Historial", fontSize = 11.sp) }
                                }
                                Text("${d.optString("mountpoint", "")} · $dev · ${d.optString("fstype", "")}", fontFamily = FontFamily.Monospace, fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                NativeHorizontalBarRow(I18nDictionary.t(ctx, "hardware.storage.used_space", "Espacio"), pct, "${formatBytesNative(used)} / ${formatBytesNative(tot)}", isDark)
                                InfoMetricRow("E/S", "R ${formatRateNative(rB)} · W ${formatRateNative(wB)}")
                                if (!tempC.isNaN()) InfoMetricRow("Temperatura", String.format("%.0f °C", tempC))
                            }
                        }
                    }

                    if (procs.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Text("Top procesos E/S", style = MaterialTheme.typography.titleSmall)
                                val topIo = procs.sortedByDescending { it.optDouble("io_read_mb_s", 0.0) + it.optDouble("io_write_mb_s", 0.0) }.take(6)
                                topIo.forEach { p ->
                                    val r = p.optDouble("io_read_mb_s", 0.0)
                                    val w = p.optDouble("io_write_mb_s", 0.0)
                                    if (r + w > 0.01) {
                                        InfoMetricRow(p.optString("name", "proc"), String.format("R %.1f · W %.1f MB/s", r, w))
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
