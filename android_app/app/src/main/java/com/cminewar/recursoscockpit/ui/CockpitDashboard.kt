package com.cminewar.recursoscockpit.ui

import androidx.activity.compose.BackHandler
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.cminewar.recursoscockpit.BuildConfig
import com.cminewar.recursoscockpit.R
import com.cminewar.recursoscockpit.data.*
import com.cminewar.recursoscockpit.i18n.I18nDictionary
import kotlinx.coroutines.launch
import org.json.JSONObject
import java.util.Locale

private data class NativeNavItem(val label: String, val icon: ImageVector)

private data class GlobalSearchHit(
    val title: String,
    val subtitle: String,
    val category: String,
    val targetTab: Int,
    val targetSubTab: String? = null
)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun CockpitDashboard(
    apiService: ApiService,
    securePreferences: SecurePreferences,
    connectionMode: ConnectionMode,
    activeUrl: String,
    rawMetrics: JSONObject?,
    scanningMessage: String,
    isDarkTheme: Boolean,
    uiThemePref: String = "",
    serverVersion: String = "",
    githubAndroidRelease: GithubAndroidReleaseInfo? = null,
    apkUpdateProgress: Int? = null,
    apkUpdateStatus: String = "",
    showServerDiscoverer: Boolean = false,
    isDiscoveringServers: Boolean = false,
    discoveredServers: List<DiscoveredServerNode> = emptyList(),
    discovererError: String = "",
    masterPasswordPromptUrl: String = "",
    masterPasswordError: String = "",
    isUnlockingMasterPassword: Boolean = false,
    onSubmitMasterPassword: (String, String) -> Unit = { _, _ -> },
    onDismissMasterPasswordPrompt: () -> Unit = {},
    onRequestMasterPasswordUnlock: () -> Unit = {},
    onSelectDiscoveredServer: (String) -> Unit = {},
    onRescanLocalServers: () -> Unit = {},
    onTriggerApkUpdate: (GithubAndroidReleaseInfo) -> Unit = {},
    activeThemeId: String = "alethia-matrix",
    activeInterfaceId: String = "editorial-dock",
    themesCatalog: List<RemoteThemeItem> = DEFAULT_ANDROID_THEMES,
    onSelectTheme: (String) -> Unit = {},
    onSelectInterface: (String) -> Unit = {},
    onSyncThemesOta: () -> Unit = {},
    onThemeChanged: (String) -> Unit,
    onRefresh: () -> Unit
) {
    val context = LocalContext.current
    val config = LocalConfiguration.current
    val scope = rememberCoroutineScope()
    val snackbarHostState = remember { SnackbarHostState() }
    val dictRev = I18nDictionary.catalogRevision
    val activeLang = I18nDictionary.activeLocaleOverride

    val isTvDevice = remember(apiService) { apiService.isTelevisionDevice() }
    val resolvedInterfaceId = normalizeAndroidInterfaceId(activeInterfaceId)
    val isWideScreen = isTvDevice || config.screenWidthDp >= 720

    var selectedTab by remember { mutableIntStateOf(0) }
    var equipmentSubTab by remember { mutableStateOf("cpu") }
    var networkSubTab by remember { mutableStateOf("traffic") }
    var programsSubTab by remember { mutableStateOf("processes") }
    var systemSubTab by remember { mutableStateOf("updates") }

    var showGlobalSearch by remember { mutableStateOf(false) }
    var globalSearchQuery by remember { mutableStateOf("") }
    var forwardedSearchQuery by remember { mutableStateOf("") }

    BackHandler(enabled = showGlobalSearch || selectedTab != 0) {
        when {
            showGlobalSearch -> showGlobalSearch = false
            selectedTab != 0 -> selectedTab = 0
        }
    }

    var manualHostInput by remember { mutableStateOf(securePreferences.savedHost) }
    var masterPasswordInput by remember(masterPasswordPromptUrl) { mutableStateOf("") }
    var masterPasswordVisible by remember(masterPasswordPromptUrl) { mutableStateOf(false) }

    val availableApkVer = if (githubAndroidRelease?.updateAvailable == true) githubAndroidRelease.latestVersion else ""
    var updateBannerDismissed by remember(availableApkVer) { mutableStateOf(false) }

    // Series en vivo para gráficas nativas Canvas (usando las claves reales de server.py)
    val cpuHistory = remember { mutableStateListOf<Float>() }
    val ramHistory = remember { mutableStateListOf<Float>() }
    val gpuHistory = remember { mutableStateListOf<Float>() }
    val diskReadHistory = remember { mutableStateListOf<Float>() }
    val diskWriteHistory = remember { mutableStateListOf<Float>() }
    val cpuTempHistory = remember { mutableStateListOf<Float>() }
    val gpuTempHistory = remember { mutableStateListOf<Float>() }
    val wanRxHistory = remember { mutableStateListOf<Float>() }
    val wanTxHistory = remember { mutableStateListOf<Float>() }
    val lanRxHistory = remember { mutableStateListOf<Float>() }
    val lanTxHistory = remember { mutableStateListOf<Float>() }

    LaunchedEffect(activeUrl) {
        cpuHistory.clear()
        ramHistory.clear()
        gpuHistory.clear()
        diskReadHistory.clear()
        diskWriteHistory.clear()
        cpuTempHistory.clear()
        gpuTempHistory.clear()
        wanRxHistory.clear()
        wanTxHistory.clear()
        lanRxHistory.clear()
        lanTxHistory.clear()
    }

    LaunchedEffect(rawMetrics) {
        val m = rawMetrics ?: return@LaunchedEffect
        val cpuObj = m.optJSONObject("cpu")
        val cpuPct = cpuObj?.optDouble("usage_percent", 0.0)?.toFloat() ?: 0f
        val cpuTemp = (cpuObj?.optDouble("temp_c", Double.NaN) ?: Double.NaN).toFloat()
        val ramPct = m.optJSONObject("ram")?.optDouble("percent", 0.0)?.toFloat() ?: 0f
        val gpuObj = m.optJSONObject("gpu")
        val gpuAvail = gpuObj?.optBoolean("available", false) == true || gpuObj?.optBoolean("active", false) == true
        val gpuPct = if (gpuAvail) {
            (gpuObj?.optDouble("gpu_util_percent", gpuObj.optDouble("usage_percent", 0.0)) ?: 0.0).toFloat()
        } else 0f
        val gpuTemp = (gpuObj?.optDouble("temp_c", gpuObj.optDouble("temperature", Double.NaN)) ?: Double.NaN).toFloat()

        // disk Read/Write desde net / disks (preferimos MB/s o bytes/s uniformes: aquí Bytes/s)
        var diskR = 0.0
        var diskW = 0.0
        val disksArr = m.optJSONArray("disks")
        val seenPools = HashSet<String>()
        if (disksArr != null) {
            for (i in 0 until disksArr.length()) {
                val d = disksArr.optJSONObject(i) ?: continue
                val poolKey = d.optString("pool_id", d.optString("device", "$i"))
                if (!seenPools.add(poolKey)) continue
                diskR += d.optDouble("read_bytes_sec", 0.0)
                diskW += d.optDouble("write_bytes_sec", 0.0)
            }
        }

        // Clave real en server.py es "net" (fallback "network" por compatibilidad)
        val net = m.optJSONObject("net") ?: m.optJSONObject("network")
        val wanRx = net?.optDouble(
            "wan_rx_bytes_sec",
            net.optDouble("rx_bytes_sec", net.optDouble("wan_rx_bps", 0.0))
        )?.toFloat() ?: 0f
        val wanTx = net?.optDouble(
            "wan_tx_bytes_sec",
            net.optDouble("tx_bytes_sec", net.optDouble("wan_tx_bps", 0.0))
        )?.toFloat() ?: 0f
        val lanRx = net?.optDouble("lan_rx_bytes_sec", net.optDouble("lan_rx_bps", 0.0))?.toFloat() ?: 0f
        val lanTx = net?.optDouble("lan_tx_bytes_sec", net.optDouble("lan_tx_bps", 0.0))?.toFloat() ?: 0f

        fun push(list: MutableList<Float>, v: Float) {
            list.add(if (v.isNaN() || v.isInfinite()) 0f else v)
            if (list.size > 48) list.removeAt(0)
        }
        push(cpuHistory, cpuPct)
        if (!cpuTemp.isNaN()) push(cpuTempHistory, cpuTemp)
        push(ramHistory, ramPct)
        push(gpuHistory, gpuPct)
        if (!gpuTemp.isNaN()) push(gpuTempHistory, gpuTemp)
        push(diskReadHistory, diskR.toFloat())
        push(diskWriteHistory, diskW.toFloat())
        push(wanRxHistory, wanRx)
        push(wanTxHistory, wanTx)
        push(lanRxHistory, lanRx)
        push(lanTxHistory, lanTx)
    }

    val navItems = remember(dictRev, activeLang) {
        listOf(
            NativeNavItem(I18nDictionary.t(context, "nav.inicio", "Inicio"), Icons.Default.Dashboard),
            NativeNavItem(I18nDictionary.t(context, "nav.equipo", "Equipo"), Icons.Default.Memory),
            NativeNavItem(I18nDictionary.t(context, "nav.red", "Red"), Icons.Default.Hub),
            NativeNavItem(I18nDictionary.t(context, "nav.programas", "Programas"), Icons.Default.Apps),
            NativeNavItem(I18nDictionary.t(context, "nav.mas", "Sistema"), Icons.Default.Settings)
        )
    }

    val navigateToSection: (Int, String?) -> Unit = { tab, sub ->
        selectedTab = tab.coerceIn(0, 4)
        if (!sub.isNullOrBlank()) {
            when (selectedTab) {
                1 -> equipmentSubTab = sub
                2 -> networkSubTab = sub
                3 -> programsSubTab = sub
                4 -> systemSubTab = sub
            }
        }
    }

    val isCertifiedConnected =
        masterPasswordPromptUrl.isBlank() &&
            !showServerDiscoverer &&
            activeUrl.isNotBlank() &&
            (connectionMode == ConnectionMode.CONNECTED_LAN || connectionMode == ConnectionMode.CONNECTED_WAN)

    val showToast: (String) -> Unit = { msg ->
        scope.launch { snackbarHostState.showSnackbar(msg) }
    }

    val sysErrObj = rawMetrics?.optJSONObject("system_errors_summary")
        ?: rawMetrics?.optJSONObject("system_errors")
    val systemErrorCount = sysErrObj?.optInt("total_errors", sysErrObj.optInt("total", 0)) ?: 0

    // Resultados de búsqueda global nativa
    val globalSearchResults = remember(globalSearchQuery, rawMetrics, showGlobalSearch) {
        if (!showGlobalSearch) return@remember emptyList<GlobalSearchHit>()
        val q = globalSearchQuery.trim().lowercase()
        val hits = mutableListOf<GlobalSearchHit>()

        // Vistas rápidas siempre accesibles
        val quickViews = listOf(
            GlobalSearchHit("CPU y Sensores Térmicos", "Equipo · Núcleos, frecuencia y temperatura", "Vista", 1, "cpu"),
            GlobalSearchHit("Memoria RAM y Swap/ZRAM", "Equipo · Uso físico, caché y swap", "Vista", 1, "ram"),
            GlobalSearchHit("GPU y VRAM", "Equipo · Uso, relojes, potencia y procesos", "Vista", 1, "gpu"),
            GlobalSearchHit("Almacenamiento y Discos", "Equipo · Particiones, espacio libre y E/S", "Vista", 1, "storage"),
            GlobalSearchHit("Tráfico WAN/LAN y Ping", "Red · Interfaces, velocidad y latencia", "Vista", 2, "traffic"),
            GlobalSearchHit("Test de Velocidad (Speedtest)", "Red · WAN, Red Local e historial SQLite", "Vista", 2, "speed"),
            GlobalSearchHit("Mapa GeoIP y Conexiones", "Red · Mapa interactivo, IA y filtros", "Vista", 2, "geo"),
            GlobalSearchHit("Seguridad Fail2ban", "Red · Bloqueos activos e historial", "Vista", 2, "security"),
            GlobalSearchHit("DNS, DuckDNS y Pi-hole", "Red · Dominios, clientes y logs", "Vista", 2, "dns"),
            GlobalSearchHit("Dispositivos LAN, WoL y Router", "Red · Wake-on-LAN, apagado y SSH router", "Vista", 2, "lan"),
            GlobalSearchHit("Procesos del Sistema", "Programas · Consumo CPU y RAM", "Vista", 3, "processes"),
            GlobalSearchHit("Contenedores Docker", "Programas · Iniciar, reiniciar y detener", "Vista", 3, "docker"),
            GlobalSearchHit("Servicios Systemd", "Programas · Control de unidades", "Vista", 3, "services"),
            GlobalSearchHit("Multimedia (Emby y Torrents)", "Programas · Streams y descargas", "Vista", 3, "media"),
            GlobalSearchHit("ImmichVideoFace", "Programas · Caras IA, progreso y recursos", "Vista", 3, "media"),
            GlobalSearchHit("Doblaje IA (ImmichDubbing)", "Programas · Traducción de vídeos, subtítulos y re-doblaje IA", "Vista", 3, "media"),
            GlobalSearchHit("Bot de Telegram", "Programas · Mensajes, avisos y lista blanca", "Vista", 3, "telegram"),
            GlobalSearchHit("Actualizaciones y Versiones", "Sistema · Web, GitHub, Ubuntu y Android", "Vista", 4, "updates"),
            GlobalSearchHit("Dispositivos Certificados", "Sistema · Renombrar y revocar accesos", "Vista", 4, "certs"),
            GlobalSearchHit("Consola en Vivo y Fallos IA", "Sistema · Logs 24h y diagnóstico IA", "Vista", 4, "console"),
            GlobalSearchHit("Logs de Apps Nativas", "Sistema · Registros Ubuntu, Android y TV", "Vista", 4, "native-logs"),
            GlobalSearchHit("Manual y Ajustes", "Sistema · Tema, idioma OTA y servidor", "Vista", 4, "prefs")
        )
        quickViews.filter {
            q.isEmpty() || it.title.lowercase().contains(q) || it.subtitle.lowercase().contains(q)
        }.take(if (q.isEmpty()) 8 else 6).forEach { hits.add(it) }

        if (q.isNotEmpty() && rawMetrics != null) {
            val procs = rawMetrics.optJSONArray("system_processes")
            if (procs != null) {
                for (i in 0 until procs.length()) {
                    val p = procs.optJSONObject(i) ?: continue
                    val name = p.optString("name", "")
                    val pid = p.optString("pid", "")
                    if (name.lowercase(Locale.ROOT).contains(q) || pid.contains(q)) {
                        hits.add(GlobalSearchHit(name, "PID $pid · ${String.format(Locale.ROOT, "%.1f%% CPU", p.optDouble("cpu_norm_percent", p.optDouble("cpu_percent", 0.0)))}", "Proceso", 3, "processes"))
                        if (hits.size >= 24) break
                    }
                }
            }
            val dockers = rawMetrics.optJSONArray("docker_activities")
            if (dockers != null) {
                for (i in 0 until dockers.length()) {
                    val c = dockers.optJSONObject(i) ?: continue
                    val name = c.optString("name", "")
                    val img = c.optString("image", "")
                    if (name.lowercase().contains(q) || img.lowercase().contains(q)) {
                        hits.add(GlobalSearchHit(name, img, "Docker", 3, "docker"))
                    }
                }
            }
            val svcs = rawMetrics.optJSONArray("systemd_services")
            if (svcs != null) {
                for (i in 0 until svcs.length()) {
                    val s = svcs.optJSONObject(i) ?: continue
                    val name = s.optString("name", s.optString("unit", ""))
                    if (name.lowercase().contains(q)) {
                        hits.add(GlobalSearchHit(name, s.optString("unit", ""), "Servicio", 3, "services"))
                    }
                }
            }
            val disks = rawMetrics.optJSONArray("disks")
            if (disks != null) {
                for (i in 0 until disks.length()) {
                    val d = disks.optJSONObject(i) ?: continue
                    val lbl = d.optString("label", d.optString("mountpoint", ""))
                    val dev = d.optString("device", "")
                    if (lbl.lowercase(Locale.ROOT).contains(q) || dev.lowercase(Locale.ROOT).contains(q)) {
                        hits.add(GlobalSearchHit(lbl, "$dev · ${String.format(Locale.ROOT, "%.0f%%", d.optDouble("percent", 0.0))}", "Disco", 1, "storage"))
                    }
                }
            }
            val wifiClients = rawMetrics.optJSONArray("wifi_clients")
            if (wifiClients != null) {
                for (i in 0 until wifiClients.length()) {
                    val w = wifiClients.optJSONObject(i) ?: continue
                    val name = w.optString("name", w.optString("hostname", ""))
                    val ip = w.optString("ip", "")
                    val mac = w.optString("mac", "")
                    if (name.lowercase().contains(q) || ip.lowercase().contains(q) || mac.lowercase().contains(q)) {
                        hits.add(GlobalSearchHit(name.ifBlank { ip }, "$ip · $mac", "LAN", 2, "lan"))
                    }
                }
            }
        }
        hits.take(25)
    }

    Box(
        modifier = Modifier
            .fillMaxSize()
            .background(MaterialTheme.colorScheme.background)
            .systemBarsPadding()
    ) {
        if (isCertifiedConnected) {
            Scaffold(
                snackbarHost = { SnackbarHost(snackbarHostState) },
                topBar = {
                    if (resolvedInterfaceId == "kiosk-dense") {
                        // Modo Kiosco: barra superior ultra-compacta con navegación integrada
                        Surface(
                            color = MaterialTheme.colorScheme.surface,
                            tonalElevation = 2.dp,
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Column {
                                Row(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .padding(horizontal = 10.dp, vertical = 6.dp),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                                ) {
                                    Row(
                                        modifier = Modifier
                                            .weight(1f)
                                            .horizontalScroll(rememberScrollState()),
                                        horizontalArrangement = Arrangement.spacedBy(4.dp),
                                        verticalAlignment = Alignment.CenterVertically
                                    ) {
                                        navItems.forEachIndexed { idx, item ->
                                            val isSel = selectedTab == idx
                                            Surface(
                                                shape = MaterialTheme.shapes.small,
                                                color = if (isSel) MaterialTheme.colorScheme.primary else Color.Transparent,
                                                modifier = Modifier
                                                    .clip(MaterialTheme.shapes.small)
                                                    .clickable { selectedTab = idx }
                                            ) {
                                                Row(
                                                    modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp),
                                                    verticalAlignment = Alignment.CenterVertically,
                                                    horizontalArrangement = Arrangement.spacedBy(5.dp)
                                                ) {
                                                    Icon(
                                                        item.icon,
                                                        contentDescription = item.label,
                                                        tint = if (isSel) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurfaceVariant,
                                                        modifier = Modifier.size(16.dp)
                                                    )
                                                    Text(
                                                        item.label,
                                                        fontSize = 12.sp,
                                                        fontWeight = if (isSel) FontWeight.Bold else FontWeight.Medium,
                                                        color = if (isSel) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurfaceVariant,
                                                        maxLines = 1
                                                    )
                                                }
                                            }
                                        }
                                    }
                                    if (systemErrorCount > 0) {
                                        IconButton(onClick = { navigateToSection(4, "console") }, modifier = Modifier.size(32.dp)) {
                                            Icon(Icons.Default.Warning, contentDescription = null, tint = MaterialTheme.colorScheme.error, modifier = Modifier.size(18.dp))
                                        }
                                    }
                                    IconButton(onClick = { globalSearchQuery = ""; showGlobalSearch = true }, modifier = Modifier.size(32.dp)) {
                                        Icon(Icons.Default.Search, contentDescription = "Buscar", modifier = Modifier.size(18.dp))
                                    }
                                    IconButton(onClick = onRefresh, modifier = Modifier.size(32.dp)) {
                                        Icon(Icons.Default.Refresh, contentDescription = "Actualizar", modifier = Modifier.size(18.dp))
                                    }
                                }
                                HorizontalDivider(color = MaterialTheme.colorScheme.outline.copy(alpha = 0.45f))
                            }
                        }
                    } else {
                        Column {
                            TopAppBar(
                                title = {
                                    Row(
                                        verticalAlignment = Alignment.CenterVertically,
                                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                                    ) {
                                        Text(
                                            text = navItems[selectedTab].label,
                                            fontWeight = FontWeight.Bold,
                                            maxLines = 1,
                                            overflow = TextOverflow.Ellipsis
                                        )
                                        AssistChip(
                                            onClick = onRescanLocalServers,
                                            label = {
                                                Text(
                                                    text = if (connectionMode == ConnectionMode.CONNECTED_WAN) "WAN" else "LAN",
                                                    fontFamily = FontFamily.Monospace,
                                                    fontSize = 10.sp
                                                )
                                            }
                                        )
                                    }
                                },
                                actions = {
                                    if (systemErrorCount > 0) {
                                        AssistChip(
                                            onClick = { navigateToSection(4, "console") },
                                            leadingIcon = {
                                                Icon(
                                                    Icons.Default.Warning,
                                                    contentDescription = null,
                                                    tint = MaterialTheme.colorScheme.error,
                                                    modifier = Modifier.size(16.dp)
                                                )
                                            },
                                            label = {
                                                Text(
                                                    "$systemErrorCount",
                                                    color = MaterialTheme.colorScheme.error,
                                                    fontFamily = FontFamily.Monospace,
                                                    fontSize = 11.sp
                                                )
                                            }
                                        )
                                    }
                                    IconButton(onClick = {
                                        globalSearchQuery = ""
                                        showGlobalSearch = true
                                    }) {
                                        Icon(Icons.Default.Search, contentDescription = "Buscar")
                                    }
                                    IconButton(onClick = onRefresh) {
                                        Icon(Icons.Default.Refresh, contentDescription = "Actualizar")
                                    }
                                }
                            )
                            if (resolvedInterfaceId == "tactical-corner") {
                                HorizontalDivider(thickness = 2.dp, color = MaterialTheme.colorScheme.primary)
                            }
                            if (resolvedInterfaceId == "top-command") {
                                ScrollableTabRow(
                                    selectedTabIndex = selectedTab,
                                    edgePadding = 12.dp,
                                    containerColor = MaterialTheme.colorScheme.surfaceVariant,
                                    contentColor = MaterialTheme.colorScheme.primary
                                ) {
                                    navItems.forEachIndexed { idx, item ->
                                        Tab(
                                            selected = selectedTab == idx,
                                            onClick = { selectedTab = idx },
                                            text = { Text(item.label, maxLines = 1, overflow = TextOverflow.Ellipsis) },
                                            icon = { Icon(item.icon, contentDescription = item.label, modifier = Modifier.size(18.dp)) }
                                        )
                                    }
                                }
                            }
                        }
                    }
                },
                bottomBar = {
                    if (!isWideScreen && resolvedInterfaceId in setOf("editorial-dock", "pro-sidebar", "right-modular")) {
                        NavigationBar(
                            containerColor = MaterialTheme.colorScheme.surface,
                            tonalElevation = 3.dp
                        ) {
                            navItems.forEachIndexed { idx, item ->
                                NavigationBarItem(
                                    selected = selectedTab == idx,
                                    onClick = { selectedTab = idx },
                                    icon = { Icon(item.icon, contentDescription = item.label) },
                                    label = { Text(item.label, maxLines = 1, overflow = TextOverflow.Ellipsis) }
                                )
                            }
                        }
                    }
                }
            ) { innerPadding ->
                Box(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(innerPadding)
                ) {
                    Row(modifier = Modifier.fillMaxSize()) {
                        // Panel Lateral Pro: NavigationRail a la izquierda en pantallas anchas/TV
                        if (resolvedInterfaceId == "pro-sidebar" && isWideScreen) {
                            NavigationRail(
                                containerColor = MaterialTheme.colorScheme.surfaceVariant
                            ) {
                                Spacer(Modifier.height(8.dp))
                                navItems.forEachIndexed { idx, item ->
                                    NavigationRailItem(
                                        selected = selectedTab == idx,
                                        onClick = { selectedTab = idx },
                                        icon = { Icon(item.icon, contentDescription = item.label) },
                                        label = { Text(item.label, maxLines = 1, overflow = TextOverflow.Ellipsis) }
                                    )
                                }
                            }
                        }

                        Column(
                            modifier = Modifier
                                .weight(1f)
                                .fillMaxHeight()
                                .padding(
                                    bottom = when {
                                        resolvedInterfaceId == "tactical-corner" -> 70.dp
                                        resolvedInterfaceId == "editorial-dock" && isWideScreen -> 74.dp
                                        else -> 0.dp
                                    }
                                )
                        ) {
                        // Banner OTA de actualización APK disponible
                        AnimatedVisibility(
                            visible = githubAndroidRelease?.updateAvailable == true && !updateBannerDismissed,
                            enter = fadeIn(),
                            exit = fadeOut()
                        ) {
                            githubAndroidRelease?.let { rel ->
                                ElevatedCard(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .padding(horizontal = 16.dp, vertical = 6.dp),
                                    colors = CardDefaults.elevatedCardColors(
                                        containerColor = MaterialTheme.colorScheme.primaryContainer
                                    )
                                ) {
                                    Row(
                                        modifier = Modifier.fillMaxWidth().padding(12.dp),
                                        verticalAlignment = Alignment.CenterVertically,
                                        horizontalArrangement = Arrangement.spacedBy(10.dp)
                                    ) {
                                        Icon(Icons.Default.Download, contentDescription = null)
                                        Column(Modifier.weight(1f)) {
                                            Text(
                                                I18nDictionary.t(
                                                    context,
                                                    "native_android.new_version_banner",
                                                    "Nueva versión v{ver}",
                                                    mapOf("ver" to rel.latestVersion)
                                                ),
                                                style = MaterialTheme.typography.labelLarge,
                                                fontWeight = FontWeight.Bold
                                            )
                                            if (apkUpdateStatus.isNotBlank()) {
                                                Text(apkUpdateStatus, style = MaterialTheme.typography.bodySmall)
                                            }
                                        }
                                        Button(onClick = { onTriggerApkUpdate(rel) }) {
                                            Text(I18nDictionary.t(context, "native_android.update_btn", "Actualizar"))
                                        }
                                        IconButton(onClick = { updateBannerDismissed = true }) {
                                            Icon(Icons.Default.Close, contentDescription = I18nDictionary.t(context, "network.close_btn", "Cerrar"))
                                        }
                                    }
                                }
                            }
                        }

                        when (selectedTab) {
                            0 -> NativeOverviewTab(
                                apiService = apiService,
                                rawMetrics = rawMetrics,
                                cpuHistory = cpuHistory,
                                cpuTempHistory = cpuTempHistory,
                                gpuHistory = gpuHistory,
                                gpuTempHistory = gpuTempHistory,
                                wanRxHistory = wanRxHistory,
                                wanTxHistory = wanTxHistory,
                                lanRxHistory = lanRxHistory,
                                lanTxHistory = lanTxHistory,
                                connectionMode = connectionMode,
                                activeUrl = activeUrl,
                                isDark = isDarkTheme,
                                onNavigateSection = navigateToSection,
                                onToast = showToast
                            )
                            1 -> NativeEquipmentTab(
                                apiService = apiService,
                                activeUrl = activeUrl,
                                rawMetrics = rawMetrics,
                                selectedSubTab = equipmentSubTab,
                                onSelectSubTab = { equipmentSubTab = it },
                                cpuHistory = cpuHistory,
                                cpuTempHistory = cpuTempHistory,
                                ramHistory = ramHistory,
                                gpuHistory = gpuHistory,
                                gpuTempHistory = gpuTempHistory,
                                diskReadHistory = diskReadHistory,
                                diskWriteHistory = diskWriteHistory,
                                isDark = isDarkTheme
                            )
                            2 -> NativeNetworkTab(
                                apiService = apiService,
                                activeUrl = activeUrl,
                                rawMetrics = rawMetrics,
                                selectedSubTab = networkSubTab,
                                onSelectSubTab = { networkSubTab = it },
                                wanRxHistory = wanRxHistory,
                                wanTxHistory = wanTxHistory,
                                lanRxHistory = lanRxHistory,
                                lanTxHistory = lanTxHistory,
                                initialSearchFilter = forwardedSearchQuery,
                                isDark = isDarkTheme,
                                onToast = showToast
                            )
                            3 -> NativeProgramsTab(
                                apiService = apiService,
                                activeUrl = activeUrl,
                                rawMetrics = rawMetrics,
                                selectedSubTab = programsSubTab,
                                onSelectSubTab = { programsSubTab = it },
                                initialSearchFilter = forwardedSearchQuery,
                                isDark = isDarkTheme,
                                onToast = showToast
                            )
                            4 -> NativeSystemTab(
                                apiService = apiService,
                                securePreferences = securePreferences,
                                activeUrl = activeUrl,
                                rawMetrics = rawMetrics,
                                selectedSubTab = systemSubTab,
                                onSelectSubTab = { systemSubTab = it },
                                serverVersion = serverVersion,
                                githubAndroidRelease = githubAndroidRelease,
                                apkUpdateProgress = apkUpdateProgress,
                                apkUpdateStatus = apkUpdateStatus,
                                onTriggerApkUpdate = onTriggerApkUpdate,
                                activeThemeId = activeThemeId,
                                activeInterfaceId = resolvedInterfaceId,
                                themesCatalog = themesCatalog,
                                isDarkTheme = isDarkTheme,
                                uiThemePref = uiThemePref,
                                onSelectTheme = onSelectTheme,
                                onSelectInterface = onSelectInterface,
                                onSyncThemesOta = onSyncThemesOta,
                                onThemeChanged = onThemeChanged,
                                onRescanServers = onRescanLocalServers,
                                onToast = showToast
                            )
                        }
                        }

                        // Vista Dividida Modular: NavigationRail a la derecha en pantallas anchas/TV
                        if (resolvedInterfaceId == "right-modular" && isWideScreen) {
                            NavigationRail(
                                containerColor = MaterialTheme.colorScheme.surfaceVariant
                            ) {
                                Spacer(Modifier.height(8.dp))
                                navItems.forEachIndexed { idx, item ->
                                    NavigationRailItem(
                                        selected = selectedTab == idx,
                                        onClick = { selectedTab = idx },
                                        icon = { Icon(item.icon, contentDescription = item.label) },
                                        label = { Text(item.label, maxLines = 1, overflow = TextOverflow.Ellipsis) }
                                    )
                                }
                            }
                        }
                    }

                    // Dock flotante inferior centrado para Editorial Dock en pantallas grandes / TV
                    if (resolvedInterfaceId == "editorial-dock" && isWideScreen) {
                        Surface(
                            shape = RoundedCornerShape(999.dp),
                            color = MaterialTheme.colorScheme.surface,
                            tonalElevation = 6.dp,
                            shadowElevation = 8.dp,
                            modifier = Modifier
                                .align(Alignment.BottomCenter)
                                .padding(bottom = 14.dp)
                                .border(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.6f), RoundedCornerShape(999.dp))
                        ) {
                            Row(
                                modifier = Modifier
                                    .horizontalScroll(rememberScrollState())
                                    .padding(horizontal = 8.dp, vertical = 6.dp),
                                horizontalArrangement = Arrangement.spacedBy(4.dp),
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                navItems.forEachIndexed { idx, item ->
                                    val isSel = selectedTab == idx
                                    Surface(
                                        shape = RoundedCornerShape(999.dp),
                                        color = if (isSel) MaterialTheme.colorScheme.primary else Color.Transparent,
                                        modifier = Modifier
                                            .clip(RoundedCornerShape(999.dp))
                                            .clickable { selectedTab = idx }
                                    ) {
                                        Row(
                                            modifier = Modifier.padding(horizontal = 14.dp, vertical = 8.dp),
                                            verticalAlignment = Alignment.CenterVertically,
                                            horizontalArrangement = Arrangement.spacedBy(6.dp)
                                        ) {
                                            Icon(
                                                item.icon,
                                                contentDescription = item.label,
                                                tint = if (isSel) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurfaceVariant,
                                                modifier = Modifier.size(18.dp)
                                            )
                                            Text(
                                                item.label,
                                                fontSize = 12.sp,
                                                fontWeight = if (isSel) FontWeight.Bold else FontWeight.Medium,
                                                color = if (isSel) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurfaceVariant
                                            )
                                        }
                                    }
                                }
                            }
                        }
                    }

                    // Cockpit Táctico GTA VI: Dock flotante en esquina inferior izquierda con borde de acento
                    if (resolvedInterfaceId == "tactical-corner") {
                        Surface(
                            shape = MaterialTheme.shapes.medium,
                            color = MaterialTheme.colorScheme.surface.copy(alpha = 0.96f),
                            tonalElevation = 8.dp,
                            shadowElevation = 10.dp,
                            modifier = Modifier
                                .align(Alignment.BottomStart)
                                .padding(start = 12.dp, bottom = 12.dp, end = 12.dp)
                                .border(1.5.dp, MaterialTheme.colorScheme.primary, MaterialTheme.shapes.medium)
                        ) {
                            Row(
                                modifier = Modifier
                                    .horizontalScroll(rememberScrollState())
                                    .padding(horizontal = 6.dp, vertical = 6.dp),
                                horizontalArrangement = Arrangement.spacedBy(4.dp),
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                navItems.forEachIndexed { idx, item ->
                                    val isSel = selectedTab == idx
                                    Surface(
                                        shape = MaterialTheme.shapes.small,
                                        color = if (isSel) MaterialTheme.colorScheme.primary else Color.Transparent,
                                        modifier = Modifier
                                            .clip(MaterialTheme.shapes.small)
                                            .clickable { selectedTab = idx }
                                    ) {
                                        Row(
                                            modifier = Modifier.padding(horizontal = 10.dp, vertical = 7.dp),
                                            verticalAlignment = Alignment.CenterVertically,
                                            horizontalArrangement = Arrangement.spacedBy(5.dp)
                                        ) {
                                            Icon(
                                                item.icon,
                                                contentDescription = item.label,
                                                tint = if (isSel) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurfaceVariant,
                                                modifier = Modifier.size(16.dp)
                                            )
                                            if (isSel || isWideScreen) {
                                                Text(
                                                    item.label,
                                                    fontSize = 11.sp,
                                                    fontWeight = FontWeight.Bold,
                                                    color = if (isSel) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurfaceVariant,
                                                    maxLines = 1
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

            // Modal de Búsqueda Global Nativa
            if (showGlobalSearch) {
                AlertDialog(
                    onDismissRequest = { showGlobalSearch = false },
                    title = { Text(I18nDictionary.t(context, "native_android.search_title", "Búsqueda global")) },
                    text = {
                        Column(
                            modifier = Modifier.fillMaxWidth().heightIn(max = 420.dp),
                            verticalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            OutlinedTextField(
                                value = globalSearchQuery,
                                onValueChange = { globalSearchQuery = it },
                                placeholder = { Text(I18nDictionary.t(context, "native_android.search_placeholder", "Buscar vistas, procesos, Docker, servicios, discos, LAN...")) },
                                leadingIcon = { Icon(Icons.Default.Search, contentDescription = null) },
                                singleLine = true,
                                modifier = Modifier.fillMaxWidth()
                            )
                            Column(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .verticalScroll(rememberScrollState()),
                                verticalArrangement = Arrangement.spacedBy(4.dp)
                            ) {
                                if (globalSearchResults.isEmpty()) {
                                    Text(
                                        "${I18nDictionary.t(context, "apps.no_results", "Sin resultados")}: \"$globalSearchQuery\".",
                                        style = MaterialTheme.typography.bodySmall,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                        modifier = Modifier.padding(8.dp)
                                    )
                                } else {
                                    globalSearchResults.forEach { hit ->
                                        var rowFocused by remember { mutableStateOf(false) }
                                        Surface(
                                            shape = RoundedCornerShape(12.dp),
                                            color = MaterialTheme.colorScheme.surfaceVariant,
                                            modifier = Modifier
                                                .fillMaxWidth()
                                                .clip(RoundedCornerShape(12.dp))
                                                .then(
                                                    if (rowFocused) Modifier.border(2.dp, MaterialTheme.colorScheme.primary, RoundedCornerShape(12.dp))
                                                    else Modifier
                                                )
                                                .onFocusChanged { rowFocused = it.hasFocus }
                                                .clickable {
                                                    forwardedSearchQuery = if (hit.category != "Vista") hit.title else ""
                                                    showGlobalSearch = false
                                                    navigateToSection(hit.targetTab, hit.targetSubTab)
                                                }
                                        ) {
                                            Row(
                                                modifier = Modifier.fillMaxWidth().padding(10.dp),
                                                horizontalArrangement = Arrangement.SpaceBetween,
                                                verticalAlignment = Alignment.CenterVertically
                                            ) {
                                                Column(Modifier.weight(1f)) {
                                                    Text(
                                                        hit.title,
                                                        style = MaterialTheme.typography.labelLarge,
                                                        maxLines = 1,
                                                        overflow = TextOverflow.Ellipsis
                                                    )
                                                    if (hit.subtitle.isNotBlank()) {
                                                        Text(
                                                            hit.subtitle,
                                                            style = MaterialTheme.typography.bodySmall,
                                                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                                                            maxLines = 1,
                                                            overflow = TextOverflow.Ellipsis
                                                        )
                                                    }
                                                }
                                                Spacer(Modifier.width(8.dp))
                                                Text(
                                                    hit.category,
                                                    fontFamily = FontFamily.Monospace,
                                                    fontSize = 10.sp,
                                                    color = MaterialTheme.colorScheme.primary
                                                )
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    },
                    confirmButton = {
                        TextButton(onClick = { showGlobalSearch = false }) {
                            Text(I18nDictionary.t(context, "network.close_btn", "Cerrar"))
                        }
                    }
                )
            }
        } else {
            // Puerta Zero-Trust nativa Material 3 (descubrimiento, selección o contraseña maestra)
            val isMasterPrompt = masterPasswordPromptUrl.isNotBlank()
            val isBusy = isDiscoveringServers || isUnlockingMasterPassword ||
                connectionMode == ConnectionMode.SCANNING_LAN || connectionMode == ConnectionMode.CONNECTING

            Box(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(20.dp),
                contentAlignment = Alignment.Center
            ) {
                ElevatedCard(
                    modifier = Modifier.widthIn(max = 440.dp),
                    shape = RoundedCornerShape(28.dp)
                ) {
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .verticalScroll(rememberScrollState())
                            .padding(24.dp),
                        horizontalAlignment = Alignment.CenterHorizontally
                    ) {
                        Image(
                            painter = painterResource(id = R.drawable.app_logo),
                            contentDescription = "Recursos",
                            modifier = Modifier.size(76.dp)
                        )
                        Spacer(Modifier.height(12.dp))
                        Surface(
                            shape = RoundedCornerShape(8.dp),
                            color = MaterialTheme.colorScheme.surfaceVariant
                        ) {
                            Text(
                                text = "Material You · v${BuildConfig.VERSION_NAME}",
                                fontFamily = FontFamily.Monospace,
                                fontSize = 11.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                modifier = Modifier.padding(horizontal = 10.dp, vertical = 4.dp)
                            )
                        }
                        Spacer(Modifier.height(12.dp))
                        Text(
                            text = when {
                                isMasterPrompt -> I18nDictionary.t(context, "native_android.master_pwd_title", "Certificar dispositivo")
                                connectionMode == ConnectionMode.REVOKED -> I18nDictionary.t(context, "native_android.revoked_title", "Acceso revocado")
                                showServerDiscoverer -> I18nDictionary.t(context, "native_android.discoverer_title", "Servidores Recursos")
                                else -> I18nDictionary.t(context, "native_android.connecting", "Conectando al servidor")
                            },
                            style = MaterialTheme.typography.titleLarge,
                            fontWeight = FontWeight.Bold,
                            textAlign = TextAlign.Center
                        )
                        Spacer(Modifier.height(6.dp))
                        Text(
                            text = when {
                                isMasterPrompt -> masterPasswordError.ifBlank {
                                    I18nDictionary.t(
                                        context,
                                        "native_android.master_pwd_desc",
                                        "Introduce la contraseña maestra para certificar este dispositivo."
                                    )
                                }
                                else -> discovererError.ifBlank { scanningMessage }
                            },
                            style = MaterialTheme.typography.bodyMedium,
                            color = if ((isMasterPrompt && masterPasswordError.isNotBlank()) || (!isMasterPrompt && discovererError.isNotBlank())) {
                                MaterialTheme.colorScheme.error
                            } else {
                                MaterialTheme.colorScheme.onSurfaceVariant
                            },
                            textAlign = TextAlign.Center
                        )

                        if (isBusy && !isMasterPrompt) {
                            Spacer(Modifier.height(14.dp))
                            CircularProgressIndicator(modifier = Modifier.size(32.dp), strokeWidth = 3.dp)
                        }

                        if (isMasterPrompt) {
                            Spacer(Modifier.height(14.dp))
                            Surface(
                                color = MaterialTheme.colorScheme.surfaceVariant,
                                shape = RoundedCornerShape(12.dp),
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Row(
                                    modifier = Modifier.padding(10.dp),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                                ) {
                                    Icon(Icons.Default.Key, contentDescription = null, modifier = Modifier.size(16.dp))
                                    Text(
                                        text = masterPasswordPromptUrl.removePrefix("https://").removePrefix("http://"),
                                        fontFamily = FontFamily.Monospace,
                                        fontSize = 12.sp
                                    )
                                }
                            }
                            Spacer(Modifier.height(12.dp))
                            OutlinedTextField(
                                value = masterPasswordInput,
                                onValueChange = { masterPasswordInput = it },
                                singleLine = true,
                                enabled = !isUnlockingMasterPassword,
                                label = { Text(I18nDictionary.t(context, "native_android.master_pwd_label", "Contraseña maestra")) },
                                visualTransformation = if (masterPasswordVisible) VisualTransformation.None else PasswordVisualTransformation(),
                                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password, imeAction = ImeAction.Done),
                                keyboardActions = KeyboardActions(onDone = {
                                    if (masterPasswordInput.isNotBlank() && !isUnlockingMasterPassword) {
                                        onSubmitMasterPassword(masterPasswordPromptUrl, masterPasswordInput)
                                    }
                                }),
                                trailingIcon = {
                                    IconButton(onClick = { masterPasswordVisible = !masterPasswordVisible }) {
                                        Icon(
                                            if (masterPasswordVisible) Icons.Default.VisibilityOff else Icons.Default.Visibility,
                                            contentDescription = null
                                        )
                                    }
                                },
                                modifier = Modifier.fillMaxWidth()
                            )
                            Spacer(Modifier.height(14.dp))
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                                OutlinedButton(
                                    onClick = {
                                        masterPasswordInput = ""
                                        onDismissMasterPasswordPrompt()
                                    },
                                    enabled = !isUnlockingMasterPassword,
                                    modifier = Modifier.weight(1f)
                                ) {
                                    Text("Volver")
                                }
                                Button(
                                    onClick = { onSubmitMasterPassword(masterPasswordPromptUrl, masterPasswordInput) },
                                    enabled = !isUnlockingMasterPassword && masterPasswordInput.isNotBlank(),
                                    modifier = Modifier.weight(1.3f)
                                ) {
                                    if (isUnlockingMasterPassword) {
                                        CircularProgressIndicator(
                                            modifier = Modifier.size(16.dp),
                                            strokeWidth = 2.dp,
                                            color = MaterialTheme.colorScheme.onPrimary
                                        )
                                        Spacer(Modifier.width(8.dp))
                                        Text(I18nDictionary.t(context, "native_android.authorizing_btn", "Verificando..."))
                                    } else {
                                        Text(I18nDictionary.t(context, "native_android.authorize_btn", "Autorizar"))
                                    }
                                }
                            }
                        } else {
                            Spacer(Modifier.height(14.dp))
                            if (discoveredServers.isNotEmpty()) {
                                Column(
                                    modifier = Modifier.fillMaxWidth(),
                                    verticalArrangement = Arrangement.spacedBy(8.dp)
                                ) {
                                    discoveredServers.forEach { node ->
                                        var focused by remember(node.url) { mutableStateOf(false) }
                                        Surface(
                                            color = MaterialTheme.colorScheme.surfaceVariant,
                                            shape = RoundedCornerShape(14.dp),
                                            modifier = Modifier
                                                .fillMaxWidth()
                                                .clip(RoundedCornerShape(14.dp))
                                                .then(
                                                    if (focused) Modifier.border(2.dp, MaterialTheme.colorScheme.primary, RoundedCornerShape(14.dp))
                                                    else Modifier
                                                )
                                                .onFocusChanged { focused = it.hasFocus }
                                                .clickable { onSelectDiscoveredServer(node.url) }
                                        ) {
                                            Row(
                                                modifier = Modifier.padding(12.dp),
                                                verticalAlignment = Alignment.CenterVertically,
                                                horizontalArrangement = Arrangement.spacedBy(10.dp)
                                            ) {
                                                Icon(Icons.Default.Dns, contentDescription = null, tint = MaterialTheme.colorScheme.primary)
                                                Column(Modifier.weight(1f)) {
                                                    Text("${node.host}:${node.port}", fontFamily = FontFamily.Monospace, fontWeight = FontWeight.Bold, fontSize = 13.sp)
                                                    if (node.serverVersion.isNotBlank()) {
                                                        Text("Recursos v${node.serverVersion}", style = MaterialTheme.typography.labelSmall)
                                                    }
                                                }
                                                Text(I18nDictionary.t(context, "native_android.connect_btn", "Conectar"), color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.Bold, fontSize = 12.sp)
                                            }
                                        }
                                    }
                                }
                                Spacer(Modifier.height(12.dp))
                            }

                            OutlinedTextField(
                                value = manualHostInput,
                                onValueChange = { manualHostInput = it },
                                singleLine = true,
                                label = { Text(I18nDictionary.t(context, "native_android.host_input_label", "IP o dominio del servidor")) },
                                placeholder = { Text(I18nDictionary.t(context, "native_android.host_input_hint", "IP LAN (:8085) o dominio HTTPS")) },
                                modifier = Modifier.fillMaxWidth()
                            )
                            Spacer(Modifier.height(10.dp))
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                OutlinedButton(onClick = onRescanLocalServers, modifier = Modifier.weight(1f)) {
                                    Icon(Icons.Default.Search, contentDescription = null, modifier = Modifier.size(16.dp))
                                    Spacer(Modifier.width(6.dp))
                                    Text(I18nDictionary.t(context, "native_android.search_btn", "Buscar"))
                                }
                                Button(
                                    onClick = { if (manualHostInput.isNotBlank()) onSelectDiscoveredServer(manualHostInput.trim()) },
                                    enabled = manualHostInput.isNotBlank(),
                                    modifier = Modifier.weight(1f)
                                ) {
                                    Text(I18nDictionary.t(context, "native_android.connect_btn", "Conectar"))
                                }
                            }
                            if (connectionMode == ConnectionMode.REVOKED && activeUrl.isNotBlank()) {
                                Spacer(Modifier.height(8.dp))
                                TextButton(onClick = onRequestMasterPasswordUnlock) {
                                    Icon(Icons.Default.Lock, contentDescription = null, modifier = Modifier.size(16.dp))
                                    Spacer(Modifier.width(6.dp))
                                    Text(I18nDictionary.t(context, "native_android.enter_master_pwd_btn", "Introducir contraseña maestra"))
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
