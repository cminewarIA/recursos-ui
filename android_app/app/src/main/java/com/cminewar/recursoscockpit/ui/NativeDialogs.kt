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
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.cminewar.recursoscockpit.data.ApiService
import com.cminewar.recursoscockpit.i18n.I18nDictionary
import kotlinx.coroutines.launch
import org.json.JSONObject

data class InspectorSeriesSpec(
    val key: String,
    val label: String,
    val unit: String = "%",
    val level: String = "nominal",
    val isRightAxis: Boolean = false
)

data class ChartInspectorRequest(
    val title: String,
    val kind: String, // "metrics", "entity", "ping"
    val specs: List<InspectorSeriesSpec>,
    val unit: String = "%",
    val rightUnit: String = "°C",
    val entityKind: String = "",
    val entityId: String = "",
    val pingTarget: String = "",
    val livePrimary: List<Float> = emptyList(),
    val liveSecondary: List<Float> = emptyList(),
    val liveRight: List<Float> = emptyList()
)

@Composable
internal fun DestructiveConfirmDialog(
    title: String,
    message: String,
    confirmLabel: String,
    onConfirm: () -> Unit,
    onDismiss: () -> Unit
) {
    val ctx = LocalContext.current
    AlertDialog(
        onDismissRequest = onDismiss,
        icon = { Icon(Icons.Default.Warning, contentDescription = null, tint = MaterialTheme.colorScheme.error) },
        title = { Text(title, fontWeight = FontWeight.Bold) },
        text = { Text(message, style = MaterialTheme.typography.bodyMedium) },
        confirmButton = {
            Button(
                onClick = {
                    onDismiss()
                    onConfirm()
                },
                colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.error)
            ) {
                Text(confirmLabel)
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) {
                Text(I18nDictionary.t(ctx, "status.power_confirm_cancel", "Cancelar"))
            }
        }
    )
}

@Composable
internal fun NativeChartInspectorDialog(
    request: ChartInspectorRequest,
    apiService: ApiService,
    activeUrl: String,
    isDark: Boolean,
    onDismiss: () -> Unit
) {
    val ctx = LocalContext.current
    var preset by remember(request) { mutableStateOf("3600") }
    var beforeTs by remember(request) { mutableStateOf<Double?>(null) }
    var loading by remember { mutableStateOf(false) }
    var primaryVals by remember(request) { mutableStateOf(request.livePrimary) }
    var secondaryVals by remember(request) { mutableStateOf(request.liveSecondary) }
    var rightVals by remember(request) { mutableStateOf(request.liveRight) }
    var firstTsText by remember { mutableStateOf("") }
    var lastTsText by remember { mutableStateOf("") }
    var earliestTs by remember { mutableStateOf<Double?>(null) }
    var latestTs by remember { mutableStateOf<Double?>(null) }
    var oldestLimitTs by remember { mutableStateOf<Double?>(null) }

    LaunchedEffect(request, preset, beforeTs, activeUrl) {
        if (preset == "live") {
            primaryVals = request.livePrimary
            secondaryVals = request.liveSecondary
            rightVals = request.liveRight
            firstTsText = ""
            lastTsText = I18nDictionary.t(ctx, "charts.presets.live", "En vivo")
            return@LaunchedEffect
        }
        if (activeUrl.isBlank()) return@LaunchedEffect
        loading = true
        val windowParam = if (preset == "all") "all" else preset
        val befQuery = beforeTs?.let { "&before_ts=${it.toLong()}" } ?: ""
        val path = when (request.kind) {
            "entity" -> "/api/metrics/entity-history?kind=${urlEnc(request.entityKind)}&id=${urlEnc(request.entityId)}&window_sec=$windowParam&limit=240$befQuery"
            "ping" -> "/api/net/ping-history?window_sec=$windowParam&limit=240$befQuery"
            else -> "/api/metrics/history?window_sec=$windowParam&limit=240$befQuery"
        }
        val (obj, _) = apiService.apiGetJson(activeUrl, path, timeoutMs = 9000L)
        loading = false
        if (obj != null) {
            val ser = obj.optJSONObject("series") ?: obj
            val tsArr = obj.optJSONArray("timestamps") ?: ser.optJSONArray("timestamps")
            val epochArr = ser.optJSONArray("epoch_ts") ?: obj.optJSONArray("epoch_ts")
            val tsCount = tsArr?.length() ?: 0
            if (tsCount > 0 && tsArr != null) {
                firstTsText = formatShortTs(tsArr.opt(0))
                lastTsText = formatShortTs(tsArr.opt(tsCount - 1))
            }
            val winStart = obj.optDouble("window_start_ts", Double.NaN)
            val winEnd = obj.optDouble("window_end_ts", Double.NaN)
            val e0 = if (!winStart.isNaN() && winStart > 0) winStart
                else if (epochArr != null && epochArr.length() > 0) epochArr.optDouble(0, 0.0)
                else if (tsCount > 0 && tsArr != null) parseIsoEpochSec(tsArr.opt(0)) else 0.0
            val e1 = if (!winEnd.isNaN() && winEnd > 0) winEnd
                else if (epochArr != null && epochArr.length() > 0) epochArr.optDouble(epochArr.length() - 1, 0.0)
                else if (tsCount > 0 && tsArr != null) parseIsoEpochSec(tsArr.opt(tsCount - 1)) else 0.0
            if (e0 > 0) earliestTs = e0
            if (e1 > 0) latestTs = e1
            val metaOld = obj.optDouble("oldest_ts", obj.optJSONObject("meta")?.optDouble("oldest_ts", Double.NaN) ?: Double.NaN)
            if (!metaOld.isNaN() && metaOld > 0) oldestLimitTs = metaOld

            val leftSpecs = request.specs.filter { !it.isRightAxis }
            val rightSpec = request.specs.firstOrNull { it.isRightAxis }

            if (request.kind == "ping") {
                val pingTargets = ser.optJSONArray("targets").toObjectList()
                val matched = pingTargets.firstOrNull { pt ->
                    request.pingTarget.isNotBlank() && (
                        pt.optString("id") == request.pingTarget ||
                        pt.optString("ip") == request.pingTarget ||
                        pt.optString("label") == request.pingTarget
                    )
                } ?: pingTargets.firstOrNull()
                primaryVals = matched?.optJSONArray("data")?.toFloatList()
                    ?: ser.optJSONArray("latency_ms")?.toFloatList()
                    ?: ser.optJSONArray("avg_ms").toFloatList()
                secondaryVals = ser.optJSONArray("jitter_ms").toFloatList()
            } else {
                primaryVals = leftSpecs.getOrNull(0)?.let { ser.optJSONArray(it.key).toFloatList() } ?: emptyList()
                secondaryVals = leftSpecs.getOrNull(1)?.let { ser.optJSONArray(it.key).toFloatList() } ?: emptyList()
            }
            rightVals = rightSpec?.let { ser.optJSONArray(it.key).toFloatList() } ?: emptyList()
        }
    }

    Dialog(
        onDismissRequest = onDismiss,
        properties = DialogProperties(usePlatformDefaultWidth = false)
    ) {
        ElevatedCard(
            modifier = Modifier
                .fillMaxWidth(0.94f)
                .widthIn(max = 920.dp)
                .fillMaxHeight(0.90f),
            shape = RoundedCornerShape(24.dp)
        ) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .verticalScroll(rememberScrollState())
                    .padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column(Modifier.weight(1f)) {
                        Text(request.title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                        if (firstTsText.isNotBlank() || lastTsText.isNotBlank()) {
                            Text(
                                listOf(firstTsText, lastTsText).filter { it.isNotBlank() }.joinToString(" → "),
                                fontFamily = FontFamily.Monospace,
                                fontSize = 11.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }
                    IconButton(onClick = onDismiss) {
                        Icon(Icons.Default.Close, contentDescription = I18nDictionary.t(ctx, "network.close_btn", "Cerrar"))
                    }
                }

                // Selector de ventanas temporales
                Row(
                    modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    val presets = listOf(
                        "live" to I18nDictionary.t(ctx, "charts.presets.live", "En vivo"),
                        "1200" to I18nDictionary.t(ctx, "charts.presets.1200", "20m"),
                        "3600" to I18nDictionary.t(ctx, "charts.presets.3600", "1h"),
                        "21600" to I18nDictionary.t(ctx, "charts.presets.21600", "6h"),
                        "86400" to I18nDictionary.t(ctx, "charts.presets.86400", "24h"),
                        "all" to I18nDictionary.t(ctx, "charts.presets.all", "Todo")
                    )
                    presets.forEach { (id, lbl) ->
                        FilterChip(
                            selected = preset == id,
                            onClick = {
                                preset = id
                                beforeTs = null
                            },
                            label = { Text(lbl, fontSize = 11.sp) }
                        )
                    }
                }

                // Navegación histórica SQLite (más antiguo / atrás / adelante / volver a vivo)
                if (preset != "live") {
                    Row(
                        modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        val stepSec = preset.toDoubleOrNull() ?: 3600.0
                        OutlinedButton(
                            onClick = {
                                val baseOld = oldestLimitTs ?: earliestTs
                                if (baseOld != null && preset != "all") beforeTs = baseOld + stepSec
                            },
                            enabled = (oldestLimitTs != null || earliestTs != null) && preset != "all"
                        ) {
                            Text(I18nDictionary.t(ctx, "charts.oldest", "Inicio"), fontSize = 11.sp)
                        }
                        OutlinedButton(
                            onClick = { earliestTs?.let { beforeTs = it } },
                            enabled = earliestTs != null && preset != "all"
                        ) {
                            Text(I18nDictionary.t(ctx, "charts.step_back", "◀ Atrás"), fontSize = 11.sp)
                        }
                        OutlinedButton(
                            onClick = {
                                val curB = beforeTs
                                if (curB != null) {
                                    val nextB = curB + stepSec
                                    beforeTs = if (nextB >= (System.currentTimeMillis() / 1000.0)) null else nextB
                                }
                            },
                            enabled = beforeTs != null && preset != "all"
                        ) {
                            Text(I18nDictionary.t(ctx, "charts.step_forward", "Adelante ▶"), fontSize = 11.sp)
                        }
                        if (beforeTs != null) {
                            FilledTonalButton(onClick = { beforeTs = null }) {
                                Text(I18nDictionary.t(ctx, "charts.back_to_live", "Ahora"), fontSize = 11.sp)
                            }
                        }
                    }
                }

                if (loading) {
                    LinearProgressIndicator(Modifier.fillMaxWidth())
                }

                val leftSpecs = request.specs.filter { !it.isRightAxis }
                val rightSpec = request.specs.firstOrNull { it.isRightAxis }
                NativeAreaChart(
                    title = "${request.title} (${primaryVals.size})",
                    primaryValues = primaryVals,
                    secondaryValues = secondaryVals,
                    unit = request.unit,
                    isDark = isDark,
                    primaryLevel = leftSpecs.getOrNull(0)?.level ?: "nominal",
                    secondaryLevel = leftSpecs.getOrNull(1)?.level ?: "info",
                    maxFixed = if (request.unit == "%") 100f else null,
                    rightAxisValues = rightVals,
                    rightAxisUnit = rightSpec?.unit ?: request.rightUnit,
                    primaryLabel = leftSpecs.getOrNull(0)?.label.orEmpty(),
                    secondaryLabel = leftSpecs.getOrNull(1)?.label.orEmpty(),
                    rightAxisLabel = rightSpec?.label.orEmpty()
                )

                if (primaryVals.isNotEmpty()) {
                    val minV = primaryVals.minOrNull() ?: 0f
                    val avgV = primaryVals.average().toFloat()
                    val maxV = primaryVals.maxOrNull() ?: 0f
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Row(
                            Modifier.fillMaxWidth().padding(12.dp),
                            horizontalArrangement = Arrangement.SpaceEvenly
                        ) {
                            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                                Text(I18nDictionary.t(ctx, "charts.min_val", "Mínimo", mapOf("val" to String.format("%.1f %s", minV, request.unit).trim())), fontFamily = FontFamily.Monospace, fontWeight = FontWeight.Bold, fontSize = 12.sp)
                            }
                            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                                Text(I18nDictionary.t(ctx, "charts.avg_val", "Media", mapOf("val" to String.format("%.1f %s", avgV, request.unit).trim())), fontFamily = FontFamily.Monospace, fontWeight = FontWeight.Bold, fontSize = 12.sp)
                            }
                            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                                Text(I18nDictionary.t(ctx, "charts.max_val", "Máximo", mapOf("val" to String.format("%.1f", maxV), "unit" to request.unit)).trim(), fontFamily = FontFamily.Monospace, fontWeight = FontWeight.Bold, fontSize = 12.sp)
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
internal fun NetworkDevicesDialog(
    initialTab: String,
    rawMetrics: JSONObject?,
    apiService: ApiService,
    activeUrl: String,
    onToast: (String) -> Unit,
    onDismiss: () -> Unit
) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    var activeTab by remember(initialTab) { mutableStateOf(initialTab) }
    var sourceFilter by remember { mutableStateOf("online") }
    var search by remember { mutableStateOf("") }
    var dbDevices by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var dbSourcesStatus by remember { mutableStateOf<JSONObject?>(null) }
    var dbTelemetryHealth by remember { mutableStateOf("") }
    var shutdownConfirm by remember { mutableStateOf<Triple<String, String, String>?>(null) }

    LaunchedEffect(activeUrl, sourceFilter, search) {
        if (activeUrl.isBlank()) return@LaunchedEffect
        val (obj, _) = apiService.apiGetJson(
            activeUrl,
            "/api/network/devices-db?source=${urlEnc(sourceFilter)}&q=${urlEnc(search)}&limit=120"
        )
        val arr = obj?.optJSONArray("devices")?.toObjectList()
        dbDevices = arr ?: emptyList()
        dbSourcesStatus = obj?.optJSONObject("sources_status")
        dbTelemetryHealth = obj?.optString("telemetry_health", "").orEmpty()
    }

    val liveDevices = rawMetrics?.optJSONArray("wifi_clients").toObjectList()
    val mergedDevices = remember(dbDevices, liveDevices, search, sourceFilter) {
        val base = dbDevices.ifEmpty { liveDevices }
        val q = search.trim().lowercase()
        base.filter { d ->
            val onl = d.optBoolean("online", false)
            val srcOk = when (sourceFilter) {
                "online" -> onl || dbDevices.isNotEmpty()
                else -> true
            }
            val hit = q.isEmpty() ||
                d.optString("name", "").lowercase().contains(q) ||
                d.optString("ip", "").lowercase().contains(q) ||
                d.optString("mac", "").lowercase().contains(q)
            srcOk && hit
        }
    }

    shutdownConfirm?.let { (mac, ip, name) ->
        DestructiveConfirmDialog(
            title = I18nDictionary.t(ctx, "status.power_confirm_title", "¿Apagar dispositivo?"),
            message = "$name ($ip)",
            confirmLabel = I18nDictionary.t(ctx, "overview.sleep_btn", "Apagar"),
            onConfirm = {
                scope.launch {
                    val (res, code) = apiService.apiPostJson(activeUrl, "/api/wol/shutdown", mapOf("mac" to mac, "ip" to ip, "name" to name))
                    onToast(formatApiError(res, code, "Apagado enviado a $name"))
                }
            },
            onDismiss = { shutdownConfirm = null }
        )
    }

    Dialog(
        onDismissRequest = onDismiss,
        properties = DialogProperties(usePlatformDefaultWidth = false)
    ) {
        ElevatedCard(
            modifier = Modifier
                .fillMaxWidth(0.95f)
                .widthIn(max = 920.dp)
                .fillMaxHeight(0.90f),
            shape = RoundedCornerShape(24.dp)
        ) {
            Column(modifier = Modifier.fillMaxSize().padding(14.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        if (activeTab == "devices") I18nDictionary.t(ctx, "overview.devices_modal_title", "Dispositivos de Red")
                        else I18nDictionary.t(ctx, "overview.bandwidth_modal_title", "Velocidad Global en Vivo"),
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.weight(1f)
                    )
                    IconButton(onClick = onDismiss) {
                        Icon(Icons.Default.Close, contentDescription = I18nDictionary.t(ctx, "network.close_btn", "Cerrar"))
                    }
                }

                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(
                        selected = activeTab == "devices",
                        onClick = { activeTab = "devices" },
                        label = { Text(I18nDictionary.t(ctx, "overview.tab_devices_db", "Dispositivos")) }
                    )
                    FilterChip(
                        selected = activeTab == "bandwidth",
                        onClick = { activeTab = "bandwidth" },
                        label = { Text(I18nDictionary.t(ctx, "overview.tab_bandwidth_live", "Velocidad en vivo")) }
                    )
                }

                val effectiveSources = dbSourcesStatus ?: rawMetrics?.optJSONObject("wifi_summary")?.optJSONObject("sources_status")
                val effectiveHealth = dbTelemetryHealth.ifBlank { rawMetrics?.optJSONObject("wifi_summary")?.optString("telemetry_health", "").orEmpty() }
                val asusLabel = formatTelemetrySourceStatus(ctx, effectiveSources?.optJSONObject("asus"))
                val piholeLabel = formatTelemetrySourceStatus(ctx, effectiveSources?.optJSONObject("pihole"))

                Spacer(Modifier.height(6.dp))
                Text(
                    "Router Asus: $asusLabel · Pi-hole: $piholeLabel",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                if (effectiveHealth == "degraded") {
                    Text(
                        I18nDictionary.t(ctx, "creds.degraded_banner", "Telemetría en modo degradado: se muestran datos en caché de la fuente afectada."),
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.error
                    )
                }
                Spacer(Modifier.height(8.dp))

                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .heightIn(max = 460.dp)
                        .verticalScroll(rememberScrollState()),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    if (activeTab == "devices") {
                        Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            listOf("online" to "Online", "all" to "Todos", "asus" to "Router Asus", "pihole" to "Pi-hole").forEach { (id, lbl) ->
                                FilterChip(selected = sourceFilter == id, onClick = { sourceFilter = id }, label = { Text(lbl, fontSize = 11.sp) })
                            }
                        }
                        OutlinedTextField(
                            value = search,
                            onValueChange = { search = it },
                            placeholder = { Text(I18nDictionary.t(ctx, "network.search_devices", "Buscar dispositivo, IP o MAC...")) },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth()
                        )
                        if (mergedDevices.isEmpty()) {
                            Text(I18nDictionary.t(ctx, "overview.db_empty", "Sin dispositivos registrados"), style = MaterialTheme.typography.bodySmall)
                        } else {
                            mergedDevices.take(80).forEach { d ->
                                val nm = d.optString("name", d.optString("hostname", d.optString("ip", "Equipo"))).ifBlank { "Equipo" }
                                val ip = d.optString("ip", "")
                                val mac = d.optString("mac", "")
                                val onl = d.optBoolean("online", false)
                                val band = d.optString("band", "")
                                ElevatedCard(Modifier.fillMaxWidth()) {
                                    Row(
                                        Modifier.fillMaxWidth().padding(10.dp),
                                        horizontalArrangement = Arrangement.SpaceBetween,
                                        verticalAlignment = Alignment.CenterVertically
                                    ) {
                                        Column(Modifier.weight(1f)) {
                                            Text(nm, fontWeight = FontWeight.SemiBold, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                            Text(
                                                listOf(ip, mac, if (onl) "Online" else "Offline", band).filter { it.isNotBlank() }.joinToString(" · "),
                                                fontFamily = FontFamily.Monospace,
                                                fontSize = 11.sp,
                                                color = MaterialTheme.colorScheme.onSurfaceVariant
                                            )
                                        }
                                        Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                                            if (mac.isNotBlank()) {
                                                TextButton(onClick = {
                                                    scope.launch {
                                                        val (r, c) = apiService.apiPostJson(activeUrl, "/api/wol/wake", mapOf("mac" to mac, "ip" to ip, "name" to nm))
                                                        onToast(formatApiError(r, c, "WoL → $nm"))
                                                    }
                                                }) { Text("WoL", fontSize = 11.sp) }
                                            }
                                            if (onl && ip.isNotBlank() && !d.optBoolean("is_server", false) && !d.optBoolean("is_gateway", false)) {
                                                TextButton(onClick = { shutdownConfirm = Triple(mac, ip, nm) }) {
                                                    Text(I18nDictionary.t(ctx, "overview.sleep_btn", "Apagar"), color = MaterialTheme.colorScheme.error, fontSize = 11.sp)
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    } else {
                        val sorted = liveDevices.sortedByDescending {
                            it.optDouble("wan_speed_down", it.optDouble("speed_down", 0.0)) +
                                it.optDouble("wan_speed_up", it.optDouble("speed_up", 0.0)) +
                                it.optDouble("lan_speed_down", 0.0)
                        }
                        if (sorted.isEmpty()) {
                            Text(I18nDictionary.t(ctx, "overview.bw_no_active_traffic", "Sin tráfico registrado"), style = MaterialTheme.typography.bodySmall)
                        } else {
                            sorted.take(60).forEach { d ->
                                val nm = d.optString("name", d.optString("ip", "Equipo"))
                                val wd = d.optDouble("wan_speed_down", d.optDouble("speed_down", 0.0))
                                val wu = d.optDouble("wan_speed_up", d.optDouble("speed_up", 0.0))
                                val lan = d.optDouble("lan_speed_down", 0.0) + d.optDouble("lan_speed_up", 0.0)
                                ElevatedCard(Modifier.fillMaxWidth()) {
                                    Row(Modifier.fillMaxWidth().padding(10.dp), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                        Column(Modifier.weight(1f)) {
                                            Text(nm, fontWeight = FontWeight.SemiBold, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                            Text("${d.optString("ip", "")} · ${d.optString("band", "")}".trim(' ', '·'), fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                        }
                                        Text(
                                            "↓ ${formatRateNative(wd)}  ↑ ${formatRateNative(wu)} · LAN ${formatRateNative(lan)}",
                                            fontFamily = FontFamily.Monospace,
                                            fontSize = 10.sp
                                        )
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
