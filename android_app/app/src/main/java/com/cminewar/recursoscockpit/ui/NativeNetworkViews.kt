package com.cminewar.recursoscockpit.ui

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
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
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.cminewar.recursoscockpit.data.ApiService
import com.cminewar.recursoscockpit.i18n.I18nDictionary
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import org.json.JSONObject

// =========================================================================
// 3. RED (TRÁFICO, SPEEDTEST, GEOIP MAPA, FAIL2BAN, DNS, LAN/ROUTER)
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
    initialSearchFilter: String = "",
    isDark: Boolean,
    onToast: (String) -> Unit
) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    val activeLocale = I18nDictionary.activeLocaleOverride

    var inspectorReq by remember { mutableStateOf<ChartInspectorRequest?>(null) }
    var confirmReq by remember { mutableStateOf<Triple<String, String, () -> Unit>?>(null) }

    // Tráfico 24h
    var analytics24h by remember { mutableStateOf<JSONObject?>(null) }

    // Speedtest
    var speedStatus by remember { mutableStateOf<JSONObject?>(null) }
    var speedHistory by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var runningWanTest by remember { mutableStateOf(false) }
    var runningLanTest by remember { mutableStateOf(false) }
    var lanTestResult by remember { mutableStateOf<JSONObject?>(null) }

    // GeoIP
    var geoHistory by remember { mutableStateOf<JSONObject?>(null) }
    var geoDirFilter by remember { mutableStateOf("") } // "", "incoming", "outgoing", "blocked"
    var geoSearch by remember(initialSearchFilter) { mutableStateOf(initialSearchFilter) }
    var selectedPin by remember { mutableStateOf<GeoPin?>(null) }
    var aiLoading by remember { mutableStateOf(false) }
    var aiInsights by remember { mutableStateOf<Map<String, JSONObject>>(emptyMap()) }

    // Fail2ban
    var f2bBanIp by remember { mutableStateOf("") }
    var f2bJail by remember { mutableStateOf("sshd") }
    var f2bHistory by remember { mutableStateOf<List<JSONObject>>(emptyList()) }

    // DNS
    var duckData by remember { mutableStateOf<JSONObject?>(null) }
    var dnsTraffic by remember { mutableStateOf<JSONObject?>(null) }

    // LAN + Router Config
    var lanFilter by remember { mutableStateOf("online") }
    var lanSearch by remember(initialSearchFilter) { mutableStateOf(initialSearchFilter) }
    var routerIp by remember { mutableStateOf("") }
    var routerUser by remember { mutableStateOf("") }
    var routerPort by remember { mutableStateOf("22") }
    var routerPass by remember { mutableStateOf("") }
    var routerConfigured by remember { mutableStateOf(false) }

    suspend fun reloadSpeedHistory() {
        val (h, _) = apiService.apiGetJson(activeUrl, "/api/net/speedtest/history?limit=25")
        speedHistory = (h?.optJSONArray("history") ?: h?.optJSONArray("tests") ?: h?.optJSONArray("items")).toObjectList()
    }

    suspend fun reloadGeo() {
        val (g, _) = apiService.apiGetJson(
            activeUrl,
            "/api/net/history?direction=${urlEnc(geoDirFilter)}&q=${urlEnc(geoSearch)}&limit=120",
            timeoutMs = 8000L
        )
        geoHistory = g
    }

    LaunchedEffect(activeUrl, selectedSubTab, geoDirFilter) {
        if (activeUrl.isBlank()) return@LaunchedEffect
        when (selectedSubTab) {
            "traffic" -> {
                val (a, _) = apiService.apiGetJson(activeUrl, "/api/metrics/history?window_sec=86400&limit=120")
                analytics24h = a
            }
            "speed" -> reloadSpeedHistory()
            "geo" -> reloadGeo()
            "security" -> {
                val (h, _) = apiService.apiGetJson(activeUrl, "/api/fail2ban/history")
                f2bHistory = (h?.optJSONArray("history") ?: h?.optJSONArray("entries")).toObjectList()
            }
            "dns" -> {
                val (dk, _) = apiService.apiGetJson(activeUrl, "/api/dns/duckdns")
                duckData = dk
                val (tr, _) = apiService.apiGetJson(activeUrl, "/api/dns/traffic?limit=80")
                dnsTraffic = tr
            }
            "lan" -> {
                val (rc, _) = apiService.apiGetJson(activeUrl, "/api/network/router-credentials")
                if (rc != null) {
                    routerConfigured = rc.optBoolean("configured", false)
                    val cfg = rc.optJSONObject("config") ?: rc
                    if (routerIp.isBlank()) routerIp = cfg.optString("router_ip", cfg.optString("ip", ""))
                    if (routerUser.isBlank()) routerUser = cfg.optString("router_user", cfg.optString("username", ""))
                    val prt = cfg.optInt("router_port", cfg.optInt("port", 22))
                    if (prt > 0) routerPort = prt.toString()
                }
            }
        }
    }

    LaunchedEffect(runningWanTest) {
        while (runningWanTest && activeUrl.isNotBlank()) {
            val (st, _) = apiService.apiGetJson(activeUrl, "/api/net/speedtest/status")
            speedStatus = st
            val phase = st?.optString("phase", "") ?: ""
            if (phase == "done" || phase == "error" || (phase == "idle" && st?.optBoolean("running", false) == false)) {
                runningWanTest = false
                reloadSpeedHistory()
                break
            }
            delay(1000)
        }
    }

    val net = rawMetrics?.optJSONObject("net") ?: rawMetrics?.optJSONObject("network")
    val wifiSum = rawMetrics?.optJSONObject("wifi_summary")
    val sec = rawMetrics?.optJSONObject("security")
    val f2b = sec?.optJSONObject("fail2ban")
    val pih = sec?.optJSONObject("pihole")
    val wifiClients = rawMetrics?.optJSONArray("wifi_clients").toObjectList()

    inspectorReq?.let { req ->
        NativeChartInspectorDialog(req, apiService, activeUrl, isDark) { inspectorReq = null }
    }
    confirmReq?.let { (title, msg, action) ->
        DestructiveConfirmDialog(title = title, message = msg, confirmLabel = "Confirmar", onConfirm = action) {
            confirmReq = null
        }
    }

    Column(modifier = Modifier.fillMaxSize()) {
        NativeSubTabRow(
            tabs = listOf(
                "traffic" to "Tráfico",
                "speed" to "Speedtest",
                "geo" to I18nDictionary.t(ctx, "network.subtabs.map", "Mapa GeoIP"),
                "security" to I18nDictionary.t(ctx, "network.subtabs.security", "Seguridad"),
                "dns" to I18nDictionary.t(ctx, "network.subtabs.dns", "DNS"),
                "lan" to I18nDictionary.t(ctx, "network.subtabs.devices", "LAN y Router")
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
                    val ifaces = net?.optJSONArray("interfaces_list").toObjectList()
                    val pingTargets = net?.optJSONObject("ping_latency")?.optJSONArray("targets").toObjectList()

                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp)) {
                            Text(I18nDictionary.t(ctx, "hardware.net.title", "Tráfico en vivo"), style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                            Spacer(Modifier.height(6.dp))
                            InfoMetricRow("WAN ↓ / ↑", "${formatRateNative(wanRx)} / ${formatRateNative(wanTx)}")
                            InfoMetricRow("LAN ↓ / ↑", "${formatRateNative(lanRx)} / ${formatRateNative(lanTx)}")
                            net?.optString("local_ip", "")?.takeIf { it.isNotBlank() }?.let { InfoMetricRow("IP", it) }
                        }
                    }

                    NativeAreaChart(
                        title = "WAN (KB/s)",
                        primaryValues = wanRxHistory.map { it / 1024f },
                        secondaryValues = wanTxHistory.map { it / 1024f },
                        unit = "KB/s",
                        isDark = isDark,
                        primaryLabel = "↓ DL",
                        secondaryLabel = "↑ UL",
                        onExpand = {
                            inspectorReq = ChartInspectorRequest(
                                title = "Tráfico WAN (SQLite)",
                                kind = "metrics",
                                specs = listOf(InspectorSeriesSpec("net_wan_rx", "DL", "MB/s", "nominal", false), InspectorSeriesSpec("net_wan_tx", "UL", "MB/s", "info", false)),
                                unit = "MB/s"
                            )
                        }
                    )

                    NativeAreaChart(
                        title = "LAN (KB/s)",
                        primaryValues = lanRxHistory.map { it / 1024f },
                        secondaryValues = lanTxHistory.map { it / 1024f },
                        unit = "KB/s",
                        isDark = isDark,
                        primaryLevel = "secondary",
                        secondaryLevel = "warning",
                        onExpand = {
                            inspectorReq = ChartInspectorRequest(
                                title = "Tráfico LAN (SQLite)",
                                kind = "metrics",
                                specs = listOf(InspectorSeriesSpec("net_lan_rx", "LAN DL", "MB/s", "secondary", false), InspectorSeriesSpec("net_lan_tx", "LAN UL", "MB/s", "warning", false)),
                                unit = "MB/s"
                            )
                        }
                    )

                    val aSer = analytics24h?.optJSONObject("series")
                    val aRx = aSer?.optJSONArray("net_wan_rx").toFloatList()
                    val aTx = aSer?.optJSONArray("net_wan_tx").toFloatList()
                    if (aRx.size >= 2) {
                        NativeAreaChart(
                            title = I18nDictionary.t(ctx, "overview.net_history_24h_title", "Histórico WAN 24h"),
                            primaryValues = aRx,
                            secondaryValues = aTx,
                            unit = "MB/s",
                            isDark = isDark
                        )
                    }

                    // Gráfica 20m del Router si está vinculada
                    val routerHistArr = wifiSum?.optJSONArray("router_history_20m")?.toObjectList().orEmpty()
                    val routerHistObj = wifiSum?.optJSONObject("router_history_20m")
                    val rDl = if (routerHistArr.isNotEmpty()) {
                        routerHistArr.map { ((it.optDouble("wan_rx", 0.0) * 8.0) / 1_000_000.0).toFloat() }
                    } else {
                        routerHistObj?.optJSONArray("dl_mbps")?.toFloatList() ?: emptyList()
                    }
                    val rUl = if (routerHistArr.isNotEmpty()) {
                        routerHistArr.map { ((it.optDouble("wan_tx", 0.0) * 8.0) / 1_000_000.0).toFloat() }
                    } else {
                        routerHistObj?.optJSONArray("ul_mbps")?.toFloatList() ?: emptyList()
                    }
                    if (rDl.size >= 2) {
                        NativeAreaChart(
                            title = I18nDictionary.t(ctx, "network.router_widget_title", "Router 20m"),
                            primaryValues = rDl,
                            secondaryValues = rUl,
                            unit = "Mbps",
                            isDark = isDark,
                            onExpand = {
                                inspectorReq = ChartInspectorRequest(
                                    title = "Router WAN",
                                    kind = "entity",
                                    specs = listOf(InspectorSeriesSpec("net_wan_rx", "WAN DL", "MB/s", "nominal", false), InspectorSeriesSpec("net_wan_tx", "WAN UL", "MB/s", "info", false)),
                                    unit = "MB/s",
                                    entityKind = "router",
                                    entityId = "main"
                                )
                            }
                        )
                    }

                    // NICs clicables
                    if (ifaces.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                Text(I18nDictionary.t(ctx, "hardware.net.iface_title", "Interfaces NIC", mapOf("name" to "NIC")), style = MaterialTheme.typography.titleSmall)
                                ifaces.forEach { nic ->
                                    val nicName = nic.optString("name", "eth0")
                                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                        Column(Modifier.weight(1f)) {
                                            Text("$nicName (${nic.optString("ip", "sin IP")})", fontFamily = FontFamily.Monospace, fontWeight = FontWeight.SemiBold, fontSize = 12.sp)
                                            Text("↓ ${formatRateNative(nic.optDouble("rx_bytes_sec", 0.0))} · ↑ ${formatRateNative(nic.optDouble("tx_bytes_sec", 0.0))}", fontFamily = FontFamily.Monospace, fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                        }
                                        TextButton(onClick = {
                                            inspectorReq = ChartInspectorRequest(
                                                title = "NIC $nicName",
                                                kind = "entity",
                                                specs = listOf(InspectorSeriesSpec("net_rx", "RX", "MB/s", "nominal", false), InspectorSeriesSpec("net_tx", "TX", "MB/s", "info", false)),
                                                unit = "MB/s",
                                                entityKind = "nic",
                                                entityId = nicName
                                            )
                                        }) { Text("Historial", fontSize = 11.sp) }
                                    }
                                }
                            }
                        }
                    }

                    // Latencia Ping multi-objetivo
                    if (pingTargets.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                Text(I18nDictionary.t(ctx, "network.ping_latency_title", "Latencia Ping"), style = MaterialTheme.typography.titleSmall)
                                pingTargets.forEach { pt ->
                                    val tgt = pt.optString("target", pt.optString("label", "Gateway"))
                                    val lbl = pt.optString("label", tgt)
                                    val ms = pt.optDouble("avg_ms", pt.optDouble("latency_ms", -1.0))
                                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                        Text(lbl, modifier = Modifier.weight(1f), style = MaterialTheme.typography.bodySmall)
                                        TextButton(onClick = {
                                            inspectorReq = ChartInspectorRequest(
                                                title = "Ping · $lbl",
                                                kind = "ping",
                                                specs = listOf(InspectorSeriesSpec("latency_ms", "Ping", "ms", "nominal", false), InspectorSeriesSpec("jitter_ms", "Jitter", "ms", "warning", false)),
                                                unit = "ms",
                                                pingTarget = tgt
                                            )
                                        }) {
                                            Text(if (ms >= 0) String.format("%.1f ms", ms) else "N/A", fontFamily = FontFamily.Monospace)
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                "speed" -> {
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                            Text("Test de Velocidad", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                Button(
                                    enabled = !runningWanTest,
                                    modifier = Modifier.weight(1f),
                                    onClick = {
                                        scope.launch {
                                            val (res, code) = apiService.apiPostJson(activeUrl, "/api/net/speedtest/run")
                                            if (code in 200..299) {
                                                runningWanTest = true
                                                onToast("Speedtest WAN iniciado...")
                                            } else {
                                                onToast(formatApiError(res, code))
                                            }
                                        }
                                    }
                                ) {
                                    Text(if (runningWanTest) "Ejecutando WAN..." else "Iniciar Speedtest WAN", fontSize = 11.sp)
                                }
                                OutlinedButton(
                                    enabled = !runningLanTest,
                                    modifier = Modifier.weight(1f),
                                    onClick = {
                                        scope.launch {
                                            runningLanTest = true
                                            lanTestResult = apiService.runLocalSpeedtest(activeUrl, 16)
                                            runningLanTest = false
                                        }
                                    }
                                ) {
                                    Text(if (runningLanTest) "Midiendo LAN..." else "Test Red Local", fontSize = 11.sp)
                                }
                            }

                            speedStatus?.takeIf { it.optDouble("download_mbps", 0.0) > 0.0 }?.let { st ->
                                HorizontalDivider()
                                InfoMetricRow("WAN Bajada", String.format("%.1f Mbps", st.optDouble("download_mbps", 0.0)))
                                InfoMetricRow("WAN Subida", String.format("%.1f Mbps", st.optDouble("upload_mbps", 0.0)))
                                InfoMetricRow("Ping / Jitter", "${String.format("%.1f", st.optDouble("ping_ms", 0.0))} / ${String.format("%.1f ms", st.optDouble("jitter_ms", 0.0))}")
                            }

                            lanTestResult?.let { lr ->
                                HorizontalDivider()
                                if (lr.optBoolean("ok", false)) {
                                    InfoMetricRow("LAN ↓ / ↑ (dispositivo ↔ servidor)", "${String.format("%.1f", lr.optDouble("download_mbps", 0.0))} / ${String.format("%.1f Mbps", lr.optDouble("upload_mbps", 0.0))}")
                                    InfoMetricRow("Latencia Local", "${String.format("%.1f ms", lr.optDouble("ping_ms", 0.0))} (jitter ${String.format("%.1f ms", lr.optDouble("jitter_ms", 0.0))})")
                                } else {
                                    Text(lr.optString("error", "Error LAN"), color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
                                }
                            }
                        }
                    }

                    if (speedHistory.isNotEmpty()) {
                        val dlSeries = speedHistory.reversed().map { it.optDouble("download_mbps", 0.0).toFloat() }
                        val ulSeries = speedHistory.reversed().map { it.optDouble("upload_mbps", 0.0).toFloat() }
                        NativeAreaChart(
                            title = I18nDictionary.t(ctx, "network.speedtest_history_title", "Historial Speedtest"),
                            primaryValues = dlSeries,
                            secondaryValues = ulSeries,
                            unit = "Mbps",
                            isDark = isDark,
                            primaryLabel = "DL",
                            secondaryLabel = "UL"
                        )
                    }

                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                Text("Registros (${speedHistory.size})", style = MaterialTheme.typography.titleSmall)
                                if (speedHistory.isNotEmpty()) {
                                    TextButton(onClick = {
                                        confirmReq = Triple(
                                            I18nDictionary.t(ctx, "network.speedtest_clear_history", "¿Limpiar historial?"),
                                            "Se borrarán todos los registros de speedtest en SQLite.",
                                            {
                                                scope.launch {
                                                    val (r, c) = apiService.apiDeleteJson(activeUrl, "/api/net/speedtest/history")
                                                    onToast(formatApiError(r, c, "Historial limpio"))
                                                    reloadSpeedHistory()
                                                }
                                            }
                                        )
                                    }) { Text("Limpiar", color = MaterialTheme.colorScheme.error, fontSize = 11.sp) }
                                }
                            }
                            if (speedHistory.isEmpty()) {
                                Text(I18nDictionary.t(ctx, "network.speedtest_history_empty", "Sin tests registrados aún."), style = MaterialTheme.typography.bodySmall)
                            } else {
                                speedHistory.take(15).forEach { row ->
                                    val rid = row.optInt("id", -1)
                                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                        Column(Modifier.weight(1f)) {
                                            Text("↓ ${String.format("%.1f", row.optDouble("download_mbps", 0.0))} · ↑ ${String.format("%.1f Mbps", row.optDouble("upload_mbps", 0.0))}", fontFamily = FontFamily.Monospace, fontWeight = FontWeight.SemiBold, fontSize = 12.sp)
                                            Text("${row.optString("server_name", row.optString("isp", ""))} · ${formatShortTs(row.opt("timestamp") ?: row.opt("created_at"))}", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                        }
                                        if (rid > 0) {
                                            IconButton(
                                                onClick = {
                                                    scope.launch {
                                                        val (r, c) = apiService.apiDeleteJson(activeUrl, "/api/net/speedtest/history?id=$rid")
                                                        onToast(formatApiError(r, c, "Registro eliminado"))
                                                        reloadSpeedHistory()
                                                    }
                                                },
                                                modifier = Modifier.size(30.dp)
                                            ) {
                                                Icon(Icons.Default.Delete, contentDescription = "Borrar", modifier = Modifier.size(16.dp))
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                "geo" -> {
                    val srvGeo = geoHistory?.optJSONObject("server_location")
                        ?: geoHistory?.optJSONObject("server_node")
                        ?: geoHistory?.optJSONObject("server")
                    val srvLat = srvGeo?.optDouble("lat", Double.NaN)?.takeIf { !it.isNaN() }?.toFloat()
                    val srvLon = srvGeo?.optDouble("lng", srvGeo.optDouble("lon", Double.NaN))?.takeIf { !it.isNaN() }?.toFloat()
                    val conns = geoHistory?.optJSONArray("connections")?.toObjectList()
                        ?: geoHistory?.optJSONArray("destinations").toObjectList()
                    val servicesCat = geoHistory?.optJSONArray("services_catalog").toObjectList()
                    val countriesCat = geoHistory?.optJSONArray("countries_catalog").toObjectList()

                    val qGeo = geoSearch.trim().lowercase()
                    val filteredConns = conns.filter { c ->
                        qGeo.isEmpty() ||
                            c.optString("remote_ip", c.optString("ip", "")).lowercase().contains(qGeo) ||
                            c.optString("country", "").lowercase().contains(qGeo) ||
                            c.optString("domain", "").lowercase().contains(qGeo) ||
                            c.optString("service", "").lowercase().contains(qGeo) ||
                            c.optString("isp", "").lowercase().contains(qGeo) ||
                            c.optString("process", "").lowercase().contains(qGeo)
                    }

                    val pins = remember(filteredConns) {
                        filteredConns.mapNotNull { c ->
                            val lat = c.optDouble("lat", Double.NaN)
                            val lon = c.optDouble("lng", c.optDouble("lon", Double.NaN))
                            if (lat.isNaN() || lon.isNaN()) null
                            else {
                                val ip = c.optString("remote_ip", c.optString("ip", ""))
                                val dir = c.optString("direction", "outgoing")
                                GeoPin(
                                    id = ip.ifBlank { "${lat}_${lon}" },
                                    label = "${c.optString("city", "")} · ${c.optString("country", "")} ($ip)".trim(' ', '·'),
                                    lat = lat.toFloat(),
                                    lon = lon.toFloat(),
                                    level = when {
                                        dir == "blocked" -> "critical"
                                        dir == "incoming" -> "warning"
                                        else -> "nominal"
                                    }
                                )
                            }
                        }
                    }

                    NativeGeoMapCanvas(
                        points = pins,
                        serverLat = srvLat,
                        serverLon = srvLon,
                        isDark = isDark,
                        selectedPinId = selectedPin?.id,
                        onSelectPin = { selectedPin = it }
                    )

                    selectedPin?.let { pin ->
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Row(Modifier.fillMaxWidth().padding(12.dp), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                Text(pin.label, style = MaterialTheme.typography.bodySmall, modifier = Modifier.weight(1f))
                                TextButton(onClick = { geoSearch = pin.id }) { Text("Filtrar IP", fontSize = 11.sp) }
                            }
                        }
                    }

                    // Filtros de dirección exactos de server.py
                    Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        listOf("" to "Todas", "incoming" to "Entrante", "outgoing" to "Saliente", "blocked" to "Bloqueada").forEach { (dId, lbl) ->
                            FilterChip(selected = geoDirFilter == dId, onClick = { geoDirFilter = dId }, label = { Text(lbl, fontSize = 11.sp) })
                        }
                    }

                    OutlinedTextField(
                        value = geoSearch,
                        onValueChange = { geoSearch = it },
                        placeholder = { Text(I18nDictionary.t(ctx, "network.map_search_placeholder", "Filtrar IP, dominio, país o servicio...")) },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )

                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedButton(
                            onClick = { scope.launch { reloadGeo() } },
                            modifier = Modifier.weight(1f)
                        ) { Text(I18nDictionary.t(ctx, "network.refresh", "Recargar"), fontSize = 11.sp) }

                        Button(
                            enabled = !aiLoading && filteredConns.isNotEmpty(),
                            modifier = Modifier.weight(1.3f),
                            onClick = {
                                scope.launch {
                                    aiLoading = true
                                    val payloadConns = filteredConns.take(10).map { c ->
                                        val dir = c.optString("direction", "outgoing")
                                        val proto = c.optString("protocol", "tcp")
                                        val lPort = c.optInt("local_port", 0)
                                        val rIp = c.optString("remote_ip", c.optString("ip", ""))
                                        val rPort = c.optInt("remote_port", 0)
                                        val dom = c.optString("domain", "")
                                        val svc = c.optString("service", "")
                                        val proc = c.optString("process", "")
                                        val isp = c.optString("isp", "")
                                        val sig = "$dir|$proto|$lPort|$rIp|$rPort|$dom|$svc|$proc|$isp"
                                        mapOf(
                                            "signature" to sig,
                                            "direction" to dir,
                                            "protocol" to proto,
                                            "local_port" to lPort,
                                            "remote_ip" to rIp,
                                            "remote_port" to rPort,
                                            "domain" to dom,
                                            "service" to svc,
                                            "process" to proc,
                                            "isp" to isp
                                        )
                                    }
                                    val (res, code) = apiService.apiPostJson(
                                        activeUrl,
                                        "/api/net/ai-identify",
                                        mapOf("connections" to payloadConns, "lang" to activeLocale.ifBlank { "es" }),
                                        timeoutMs = 20000L
                                    )
                                    aiLoading = false
                                    val ins = res?.optJSONObject("insights")
                                    if (ins != null) {
                                        val map = mutableMapOf<String, JSONObject>()
                                        ins.keys().forEach { k -> ins.optJSONObject(k)?.let { map[k] = it } }
                                        aiInsights = aiInsights + map
                                        onToast("IA identificó ${map.size} conexiones")
                                    } else {
                                        onToast(formatApiError(res, code))
                                    }
                                }
                            }
                        ) {
                            Text(if (aiLoading) "Analizando..." else "Identificar con IA", fontSize = 11.sp)
                        }
                    }

                    if (servicesCat.isNotEmpty() || countriesCat.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                if (servicesCat.isNotEmpty()) {
                                    Text(I18nDictionary.t(ctx, "network.top_services", "Top Servicios / Países"), style = MaterialTheme.typography.titleSmall)
                                    servicesCat.take(5).forEach { s ->
                                        val cc = s.optInt("connections_count", 0)
                                        val th = s.optInt("total_hits", 0)
                                        InfoMetricRow(s.optString("name", s.optString("service", "Servicio")), "$cc conns · $th hits")
                                    }
                                }
                                countriesCat.take(5).forEach { co ->
                                    val cc = co.optInt("connections_count", 0)
                                    val th = co.optInt("total_hits", 0)
                                    InfoMetricRow(co.optString("country", "País"), "$cc · $th hits")
                                }
                            }
                        }
                    }

                    filteredConns.take(40).forEach { c ->
                        val dir = c.optString("direction", "outgoing")
                        val proto = c.optString("protocol", "tcp")
                        val lPort = c.optInt("local_port", 0)
                        val rIp = c.optString("remote_ip", c.optString("ip", ""))
                        val rPort = c.optInt("remote_port", 0)
                        val dom = c.optString("domain", "")
                        val svc = c.optString("service", "")
                        val proc = c.optString("process", "")
                        val isp = c.optString("isp", "")
                        val sig = "$dir|$proto|$lPort|$rIp|$rPort|$dom|$svc|$proc|$isp"
                        val ai = aiInsights[sig]

                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                    Column(Modifier.weight(1f)) {
                                        Text("$rIp:$rPort (${dom.ifBlank { svc.ifBlank { proc } }})", fontFamily = FontFamily.Monospace, fontWeight = FontWeight.SemiBold, fontSize = 12.sp)
                                        Text(listOf(dir, c.optString("country", ""), isp, "${c.optInt("hit_count", 1)} hits").filter { it.isNotBlank() }.joinToString(" · "), fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                    }
                                    if (rIp.isNotBlank()) {
                                        TextButton(onClick = {
                                            confirmReq = Triple(
                                                "Bloquear IP $rIp",
                                                "¿Bloquear $rIp con Fail2ban ($f2bJail)?",
                                                {
                                                    scope.launch {
                                                        val (r, code) = apiService.apiPostJson(activeUrl, "/api/fail2ban/ban", mapOf("ip" to rIp, "jail" to f2bJail))
                                                        onToast(formatApiError(r, code, "IP $rIp bloqueada"))
                                                    }
                                                }
                                            )
                                        }) { Text("Bloquear", color = MaterialTheme.colorScheme.error, fontSize = 11.sp) }
                                    }
                                }
                                if (ai != null) {
                                    Text(
                                        "IA: ${ai.optString("app_name", "")} (${ai.optString("category", "")}) — ${ai.optString("summary", "")}",
                                        style = MaterialTheme.typography.bodySmall,
                                        color = MaterialTheme.colorScheme.primary
                                    )
                                }
                            }
                        }
                    }
                }

                "security" -> {
                    val active = f2b?.optBoolean("available", false) == true || f2b?.optBoolean("active", false) == true
                    val currBanned = f2b?.optInt("currently_banned", f2b.optInt("total_banned", 0)) ?: 0
                    val totBanned = f2b?.optInt("total_banned", currBanned) ?: currBanned
                    val jailsObj = f2b?.optJSONObject("jails")
                    val jailNames = remember(jailsObj) {
                        buildList {
                            jailsObj?.keys()?.forEach { add(it) }
                        }.ifEmpty { listOf("sshd", "caddy", "recidive") }
                    }
                    val bannedIps = f2b?.optJSONArray("banned_details")?.toObjectList().orEmpty()
                    val bannedIpStrings = f2b?.optJSONArray("banned_ips").toStringList()

                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Text(I18nDictionary.t(ctx, "network.firewall_title", "Seguridad Fail2ban"), style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                            InfoMetricRow("Estado", if (active) "Activo" else "Inactivo")
                            InfoMetricRow(I18nDictionary.t(ctx, "native_android.blocked_ips", "IPs bloqueadas ahora"), "$currBanned (total: $totBanned)")
                            Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                jailNames.forEach { j ->
                                    val jBanned = jailsObj?.optJSONObject(j)?.optInt("currently_banned", 0) ?: 0
                                    FilterChip(selected = f2bJail == j, onClick = { f2bJail = j }, label = { Text("$j ($jBanned)", fontSize = 11.sp) })
                                }
                            }
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                                OutlinedTextField(
                                    value = f2bBanIp,
                                    onValueChange = { f2bBanIp = it },
                                    placeholder = { Text("IPv4/IPv6 a bloquear") },
                                    singleLine = true,
                                    modifier = Modifier.weight(1f)
                                )
                                Button(
                                    enabled = f2bBanIp.isNotBlank(),
                                    onClick = {
                                        val ip = f2bBanIp.trim()
                                        confirmReq = Triple("Bloquear $ip", "Jail: $f2bJail", {
                                            scope.launch {
                                                val (r, c) = apiService.apiPostJson(activeUrl, "/api/fail2ban/ban", mapOf("ip" to ip, "jail" to f2bJail))
                                                onToast(formatApiError(r, c, "IP $ip bloqueada"))
                                                f2bBanIp = ""
                                                val (h, _) = apiService.apiGetJson(activeUrl, "/api/fail2ban/history")
                                                f2bHistory = (h?.optJSONArray("history") ?: h?.optJSONArray("entries")).toObjectList()
                                            }
                                        })
                                    }
                                ) { Text(I18nDictionary.t(ctx, "network.block", "Bloquear"), fontSize = 11.sp) }
                            }
                        }
                    }

                    if (bannedIps.isNotEmpty() || bannedIpStrings.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                Text("Bloqueos activos", style = MaterialTheme.typography.titleSmall)
                                if (bannedIps.isNotEmpty()) {
                                    bannedIps.take(30).forEach { b ->
                                        val ip = b.optString("ip", "")
                                        val j = b.optString("jail", f2bJail)
                                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                            Text("$ip · $j", fontFamily = FontFamily.Monospace, fontSize = 12.sp)
                                            TextButton(onClick = {
                                                scope.launch {
                                                    val (r, c) = apiService.apiPostJson(activeUrl, "/api/fail2ban/unban", mapOf("ip" to ip, "jail" to j))
                                                    onToast(formatApiError(r, c, "IP $ip desbloqueada"))
                                                }
                                            }) { Text(I18nDictionary.t(ctx, "network.unblock", "Desbloquear"), fontSize = 11.sp) }
                                        }
                                    }
                                } else {
                                    bannedIpStrings.take(30).forEach { ip ->
                                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                            Text(ip, fontFamily = FontFamily.Monospace, fontSize = 12.sp)
                                            TextButton(onClick = {
                                                scope.launch {
                                                    val (r, c) = apiService.apiPostJson(activeUrl, "/api/fail2ban/unban", mapOf("ip" to ip, "jail" to f2bJail))
                                                    onToast(formatApiError(r, c, "IP $ip desbloqueada"))
                                                }
                                            }) { Text(I18nDictionary.t(ctx, "network.unblock", "Desbloquear"), fontSize = 11.sp) }
                                        }
                                    }
                                }
                            }
                        }
                    }

                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Text("Historial de bloqueos (${f2bHistory.size})", style = MaterialTheme.typography.titleSmall)
                            if (f2bHistory.isEmpty()) {
                                Text(I18nDictionary.t(ctx, "network.no_banned_ips", "Sin bloqueos históricos."), style = MaterialTheme.typography.bodySmall)
                            } else {
                                f2bHistory.take(40).forEach { h ->
                                    val ip = h.optString("ip", "")
                                    val jail = h.optString("jail", "")
                                    val dt = h.optString("date", "")
                                    val cnt = h.optInt("bancount", 1)
                                    val act = h.optBoolean("is_active", false)
                                    InfoMetricRow("$ip · $jail (${if (act) "Activo" else "Exp."})", "${cnt}x · $dt")
                                }
                            }
                        }
                    }
                }

                "dns" -> {
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                Text(I18nDictionary.t(ctx, "network.ddns_title", "DuckDNS"), style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                                Button(onClick = {
                                    scope.launch {
                                        val (r, c) = apiService.apiPostJson(activeUrl, "/api/dns/duckdns/update")
                                        onToast(formatApiError(r, c, "DuckDNS actualizado"))
                                        val (dk, _) = apiService.apiGetJson(activeUrl, "/api/dns/duckdns")
                                        duckData = dk
                                    }
                                }) { Text(I18nDictionary.t(ctx, "network.update_now", "Actualizar ahora"), fontSize = 11.sp) }
                            }
                            val ddDom = duckData?.optString("full_domain", "")?.ifBlank { duckData?.optString("domain", "—").orEmpty() }?.ifBlank { "—" } ?: "—"
                            InfoMetricRow(I18nDictionary.t(ctx, "network.ddns_public_domain", "Dominio"), ddDom)
                            InfoMetricRow(I18nDictionary.t(ctx, "network.ddns_last_ip", "Última IP WAN"), duckData?.optString("last_registered_ip", "—")?.ifBlank { "—" } ?: "—")
                            InfoMetricRow(I18nDictionary.t(ctx, "network.ddns_last_check", "Última actualización"), formatShortTs(duckData?.opt("last_update_time")))
                        }
                    }

                    val piSummary = dnsTraffic?.optJSONObject("summary")
                    val topDomains = dnsTraffic?.optJSONArray("top_domains").toObjectList()
                    val dnsClients = dnsTraffic?.optJSONArray("clients").toObjectList()
                    val recentQueries = dnsTraffic?.optJSONArray("recent_queries").toObjectList()

                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Text(I18nDictionary.t(ctx, "network.pihole_title", "Pi-hole DNS"), style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                            val totQ = piSummary?.optInt("total_queries_24h", piSummary.optInt("total_queries", pih?.optInt("dns_queries_today", 0) ?: 0)) ?: (pih?.optInt("dns_queries_today", 0) ?: 0)
                            val blkQ = piSummary?.optInt("blocked_queries_24h", piSummary.optInt("blocked_queries", pih?.optInt("ads_blocked_today", 0) ?: 0)) ?: (pih?.optInt("ads_blocked_today", 0) ?: 0)
                            val pctB = piSummary?.optDouble("pct_blocked_24h", piSummary.optDouble("pct_blocked", pih?.optDouble("percent_blocked", 0.0) ?: 0.0)) ?: (pih?.optDouble("percent_blocked", 0.0) ?: 0.0)
                            InfoMetricRow(I18nDictionary.t(ctx, "network.queries_today", "Consultas"), "$totQ")
                            InfoMetricRow(I18nDictionary.t(ctx, "network.ads_blocked", "Bloqueadas"), "$blkQ (${String.format("%.1f%%", pctB)})")
                        }
                    }

                    if (dnsClients.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Text("Clientes DNS (${dnsClients.size})", style = MaterialTheme.typography.titleSmall)
                                dnsClients.take(15).forEach { cl ->
                                    val nm = cl.optString("name", cl.optString("ip", "Cliente")).ifBlank { cl.optString("ip", "Cliente") }
                                    InfoMetricRow(nm, "${cl.optInt("total", 0)} q · ${cl.optInt("blocked", 0)} blq")
                                }
                            }
                        }
                    }

                    if (topDomains.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Text("Top Dominios (${topDomains.size})", style = MaterialTheme.typography.titleSmall)
                                topDomains.take(15).forEach { dm ->
                                    InfoMetricRow(dm.optString("domain", ""), "${dm.optInt("count", 0)} · ${dm.optInt("blocked_count", 0)} blq")
                                }
                            }
                        }
                    }

                    if (recentQueries.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Text("Consultas recientes", style = MaterialTheme.typography.titleSmall)
                                recentQueries.take(20).forEach { q ->
                                    val st = q.optString("status", q.optString("action", "OK"))
                                    InfoMetricRow(q.optString("domain", ""), "${q.optString("client", "")} · $st")
                                }
                            }
                        }
                    }
                }

                "lan" -> {
                    Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        listOf("online" to "Conectados", "all" to "Todos").forEach { (id, lbl) ->
                            FilterChip(selected = lanFilter == id, onClick = { lanFilter = id }, label = { Text(lbl, fontSize = 11.sp) })
                        }
                    }
                    OutlinedTextField(
                        value = lanSearch,
                        onValueChange = { lanSearch = it },
                        placeholder = { Text(I18nDictionary.t(ctx, "network.search_devices", "Buscar dispositivo, IP o MAC...")) },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )

                    val ql = lanSearch.trim().lowercase()
                    val filteredLan = wifiClients.filter { c ->
                        val okOnl = lanFilter == "all" || c.optBoolean("online", false)
                        val okQ = ql.isEmpty() ||
                            c.optString("name", "").lowercase().contains(ql) ||
                            c.optString("ip", "").lowercase().contains(ql) ||
                            c.optString("mac", "").lowercase().contains(ql)
                        okOnl && okQ
                    }.sortedWith(compareByDescending<JSONObject> { it.optBoolean("online", false) }.thenByDescending { it.optDouble("wan_speed_down", it.optDouble("speed_down", 0.0)) })

                    filteredLan.take(50).forEach { c ->
                        val nm = c.optString("name", c.optString("hostname", c.optString("ip", "Equipo"))).ifBlank { "Equipo" }
                        val ip = c.optString("ip", "")
                        val mac = c.optString("mac", "")
                        val onl = c.optBoolean("online", false)
                        val wd = c.optDouble("wan_speed_down", c.optDouble("speed_down", 0.0))
                        val wu = c.optDouble("wan_speed_up", c.optDouble("speed_up", 0.0))
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Row(Modifier.fillMaxWidth().padding(12.dp), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                Column(Modifier.weight(1f)) {
                                    Text(nm, fontWeight = FontWeight.SemiBold, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                    Text("$ip · $mac · ${c.optString("band", "")}", fontFamily = FontFamily.Monospace, fontSize = 10.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                    Text("${if (onl) "Online" else "Offline"} · ↓ ${formatRateNative(wd)} ↑ ${formatRateNative(wu)}", fontFamily = FontFamily.Monospace, fontSize = 10.sp)
                                }
                                Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                                    if (mac.isNotBlank()) {
                                        TextButton(onClick = {
                                            scope.launch {
                                                val (r, code) = apiService.apiPostJson(activeUrl, "/api/wol/wake", mapOf("mac" to mac, "ip" to ip, "name" to nm))
                                                onToast(formatApiError(r, code, "WoL → $nm"))
                                            }
                                        }) { Text("WoL", fontSize = 11.sp) }
                                    }
                                    val isProtectedHost = c.optBoolean("is_server", false) || c.optBoolean("is_gateway", false)
                                    if (onl && ip.isNotBlank() && !isProtectedHost) {
                                        TextButton(onClick = {
                                            confirmReq = Triple(
                                                I18nDictionary.t(ctx, "status.power_confirm_title", "¿Apagar dispositivo?"),
                                                "$nm ($ip)",
                                                {
                                                    scope.launch {
                                                        val (r, code) = apiService.apiPostJson(activeUrl, "/api/wol/shutdown", mapOf("mac" to mac, "ip" to ip, "name" to nm))
                                                        onToast(formatApiError(r, code, "Apagado enviado a $nm"))
                                                    }
                                                }
                                            )
                                        }) { Text(I18nDictionary.t(ctx, "overview.sleep_btn", "Apagar"), color = MaterialTheme.colorScheme.error, fontSize = 11.sp) }
                                    }
                                }
                            }
                        }
                    }

                    // Configuración SSH del Router
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text(
                                "${I18nDictionary.t(ctx, "overview.router_cfg_title", "Router SSH")} (${if (routerConfigured) "Vinculado" else "Sin vincular"})",
                                style = MaterialTheme.typography.titleSmall,
                                fontWeight = FontWeight.Bold
                            )
                            OutlinedTextField(value = routerIp, onValueChange = { routerIp = it }, label = { Text("IP") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                OutlinedTextField(value = routerPort, onValueChange = { routerPort = it }, label = { Text("Puerto") }, singleLine = true, keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number), modifier = Modifier.weight(1f))
                                OutlinedTextField(value = routerUser, onValueChange = { routerUser = it }, label = { Text("Usuario") }, singleLine = true, modifier = Modifier.weight(1.5f))
                            }
                            OutlinedTextField(
                                value = routerPass,
                                onValueChange = { routerPass = it },
                                label = { Text("Contraseña SSH") },
                                singleLine = true,
                                visualTransformation = PasswordVisualTransformation(),
                                modifier = Modifier.fillMaxWidth()
                            )
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                OutlinedButton(
                                    onClick = {
                                        scope.launch {
                                            val payload = mapOf("action" to "test", "router_ip" to routerIp.trim(), "router_port" to (routerPort.toIntOrNull() ?: 22), "router_user" to routerUser.trim(), "router_pass" to routerPass)
                                            val (r, c) = apiService.apiPostJson(activeUrl, "/api/network/router-credentials", payload, timeoutMs = 15000L)
                                            onToast(formatApiError(r, c, "Conexión SSH correcta"))
                                        }
                                    },
                                    modifier = Modifier.weight(1f)
                                ) { Text("Probar", fontSize = 11.sp) }
                                Button(
                                    onClick = {
                                        scope.launch {
                                            val payload = mapOf("action" to "save", "router_ip" to routerIp.trim(), "router_port" to (routerPort.toIntOrNull() ?: 22), "router_user" to routerUser.trim(), "router_pass" to routerPass)
                                            val (r, c) = apiService.apiPostJson(activeUrl, "/api/network/router-credentials", payload)
                                            if (c in 200..299 && r?.optBoolean("ok", true) != false) routerConfigured = true
                                            onToast(formatApiError(r, c, "Router guardado"))
                                        }
                                    },
                                    modifier = Modifier.weight(1f)
                                ) { Text("Guardar", fontSize = 11.sp) }
                                OutlinedButton(
                                    onClick = {
                                        confirmReq = Triple("Desvincular Router SSH", "¿Eliminar credenciales guardadas del router?", {
                                            scope.launch {
                                                val (r, c) = apiService.apiPostJson(activeUrl, "/api/network/router-credentials", mapOf("action" to "clear"))
                                                if (c in 200..299 && r?.optBoolean("ok", true) != false) {
                                                    routerConfigured = false
                                                    routerPass = ""
                                                }
                                                onToast(formatApiError(r, c, "Router desvinculado"))
                                            }
                                        })
                                    },
                                    modifier = Modifier.weight(1f)
                                ) { Text("Borrar", color = MaterialTheme.colorScheme.error, fontSize = 11.sp) }
                            }
                        }
                    }
                }
            }
            Spacer(Modifier.height(16.dp))
        }
    }
}
