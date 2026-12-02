package com.cminewar.recursoscockpit.ui

import android.app.UiModeManager
import android.content.Context
import android.content.pm.PackageManager
import android.content.res.Configuration
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.focusable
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
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.cminewar.recursoscockpit.BuildConfig
import com.cminewar.recursoscockpit.R
import com.cminewar.recursoscockpit.data.*
import com.cminewar.recursoscockpit.i18n.I18nDictionary
import kotlinx.coroutines.launch
import org.json.JSONObject

private fun detectTelevisionMode(context: Context): Boolean {
    val uiModeManager = context.getSystemService(Context.UI_MODE_SERVICE) as? UiModeManager
    val isTvMode = uiModeManager?.currentModeType == Configuration.UI_MODE_TYPE_TELEVISION
    val pm = context.packageManager
    val hasLeanback = pm.hasSystemFeature(PackageManager.FEATURE_LEANBACK)
    @Suppress("DEPRECATION")
    val hasTelevisionFeature = pm.hasSystemFeature(PackageManager.FEATURE_TELEVISION)
    return isTvMode || hasLeanback || hasTelevisionFeature
}

private data class NativeNavItem(val label: String, val icon: ImageVector)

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
    onThemeChanged: (String) -> Unit,
    onRefresh: () -> Unit
) {
    val context = LocalContext.current
    val config = LocalConfiguration.current
    val scope = rememberCoroutineScope()
    val snackbarHostState = remember { SnackbarHostState() }

    val isTvDevice = remember(context) { detectTelevisionMode(context) }
    val useRail = isTvDevice || config.screenWidthDp >= 720

    var selectedTab by remember { mutableIntStateOf(0) }
    var manualHostInput by remember { mutableStateOf(securePreferences.savedHost) }
    var masterPasswordInput by remember(masterPasswordPromptUrl) { mutableStateOf("") }
    var masterPasswordVisible by remember(masterPasswordPromptUrl) { mutableStateOf(false) }

    val availableApkVer = if (githubAndroidRelease?.updateAvailable == true) githubAndroidRelease.latestVersion else ""
    var updateBannerDismissed by remember(availableApkVer) { mutableStateOf(false) }

    // Series en vivo para gráficas nativas Canvas
    val cpuHistory = remember { mutableStateListOf<Float>() }
    val ramHistory = remember { mutableStateListOf<Float>() }
    val wanRxHistory = remember { mutableStateListOf<Float>() }
    val wanTxHistory = remember { mutableStateListOf<Float>() }
    val lanRxHistory = remember { mutableStateListOf<Float>() }
    val lanTxHistory = remember { mutableStateListOf<Float>() }

    LaunchedEffect(rawMetrics) {
        val m = rawMetrics ?: return@LaunchedEffect
        val cpuPct = m.optJSONObject("cpu")?.optDouble("usage_percent", 0.0)?.toFloat() ?: 0f
        val ramPct = m.optJSONObject("ram")?.optDouble("percent", 0.0)?.toFloat() ?: 0f
        val net = m.optJSONObject("network")
        val wanRx = net?.optDouble("wan_rx_bps", net.optDouble("rx_bps", 0.0))?.toFloat() ?: 0f
        val wanTx = net?.optDouble("wan_tx_bps", net.optDouble("tx_bps", 0.0))?.toFloat() ?: 0f
        val lanRx = net?.optDouble("lan_rx_bps", 0.0)?.toFloat() ?: 0f
        val lanTx = net?.optDouble("lan_tx_bps", 0.0)?.toFloat() ?: 0f

        fun push(list: MutableList<Float>, v: Float) {
            list.add(v)
            if (list.size > 48) list.removeAt(0)
        }
        push(cpuHistory, cpuPct)
        push(ramHistory, ramPct)
        push(wanRxHistory, wanRx)
        push(wanTxHistory, wanTx)
        push(lanRxHistory, lanRx)
        push(lanTxHistory, lanTx)
    }

    val navItems = remember {
        listOf(
            NativeNavItem("Inicio", Icons.Default.Dashboard),
            NativeNavItem("Equipo", Icons.Default.Memory),
            NativeNavItem("Red", Icons.Default.Hub),
            NativeNavItem("Programas", Icons.Default.Apps),
            NativeNavItem("Sistema", Icons.Default.Settings)
        )
    }

    val isCertifiedConnected =
        masterPasswordPromptUrl.isBlank() &&
            !showServerDiscoverer &&
            activeUrl.isNotBlank() &&
            (connectionMode == ConnectionMode.CONNECTED_LAN || connectionMode == ConnectionMode.CONNECTED_WAN)

    val showToast: (String) -> Unit = { msg ->
        scope.launch { snackbarHostState.showSnackbar(msg) }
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
                    TopAppBar(
                        title = {
                            Row(
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(8.dp)
                            ) {
                                Text(
                                    text = navItems[selectedTab].label,
                                    fontWeight = FontWeight.Bold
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
                            IconButton(onClick = onRefresh) {
                                Icon(Icons.Default.Refresh, contentDescription = "Actualizar")
                            }
                        }
                    )
                },
                bottomBar = {
                    if (!useRail) {
                        NavigationBar {
                            navItems.forEachIndexed { idx, item ->
                                NavigationBarItem(
                                    selected = selectedTab == idx,
                                    onClick = { selectedTab = idx },
                                    icon = { Icon(item.icon, contentDescription = item.label) },
                                    label = { Text(item.label, maxLines = 1) }
                                )
                            }
                        }
                    }
                }
            ) { innerPadding ->
                Row(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(innerPadding)
                ) {
                    if (useRail) {
                        NavigationRail {
                            Spacer(Modifier.height(8.dp))
                            navItems.forEachIndexed { idx, item ->
                                NavigationRailItem(
                                    selected = selectedTab == idx,
                                    onClick = { selectedTab = idx },
                                    icon = { Icon(item.icon, contentDescription = item.label) },
                                    label = { Text(item.label) }
                                )
                            }
                        }
                    }

                    Column(modifier = Modifier.weight(1f).fillMaxHeight()) {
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
                                                "Nueva versión v${rel.latestVersion}",
                                                style = MaterialTheme.typography.labelLarge,
                                                fontWeight = FontWeight.Bold
                                            )
                                            if (apkUpdateStatus.isNotBlank()) {
                                                Text(apkUpdateStatus, style = MaterialTheme.typography.bodySmall)
                                            }
                                        }
                                        Button(onClick = { onTriggerApkUpdate(rel) }) {
                                            Text("Actualizar")
                                        }
                                        IconButton(onClick = { updateBannerDismissed = true }) {
                                            Icon(Icons.Default.Close, contentDescription = "Cerrar")
                                        }
                                    }
                                }
                            }
                        }

                        when (selectedTab) {
                            0 -> NativeOverviewTab(
                                rawMetrics = rawMetrics,
                                cpuHistory = cpuHistory,
                                ramHistory = ramHistory,
                                wanRxHistory = wanRxHistory,
                                wanTxHistory = wanTxHistory,
                                connectionMode = connectionMode,
                                activeUrl = activeUrl,
                                isDark = isDarkTheme,
                                onNavigateTab = { selectedTab = it }
                            )
                            1 -> NativeEquipmentTab(
                                apiService = apiService,
                                activeUrl = activeUrl,
                                rawMetrics = rawMetrics,
                                cpuHistory = cpuHistory,
                                ramHistory = ramHistory,
                                isDark = isDarkTheme
                            )
                            2 -> NativeNetworkTab(
                                apiService = apiService,
                                activeUrl = activeUrl,
                                rawMetrics = rawMetrics,
                                wanRxHistory = wanRxHistory,
                                wanTxHistory = wanTxHistory,
                                lanRxHistory = lanRxHistory,
                                lanTxHistory = lanTxHistory,
                                isDark = isDarkTheme,
                                onToast = showToast
                            )
                            3 -> NativeProgramsTab(
                                apiService = apiService,
                                activeUrl = activeUrl,
                                rawMetrics = rawMetrics,
                                isDark = isDarkTheme,
                                onToast = showToast
                            )
                            4 -> NativeSystemTab(
                                apiService = apiService,
                                securePreferences = securePreferences,
                                activeUrl = activeUrl,
                                serverVersion = serverVersion,
                                githubAndroidRelease = githubAndroidRelease,
                                apkUpdateProgress = apkUpdateProgress,
                                apkUpdateStatus = apkUpdateStatus,
                                onTriggerApkUpdate = onTriggerApkUpdate,
                                onThemeChanged = onThemeChanged,
                                onRescanServers = onRescanLocalServers,
                                onToast = showToast
                            )
                        }
                    }
                }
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
                        AssistChip(
                            onClick = {},
                            label = {
                                Text(
                                    text = "Nativo Material You · v${BuildConfig.VERSION_NAME}",
                                    fontFamily = FontFamily.Monospace,
                                    fontSize = 11.sp
                                )
                            }
                        )
                        Spacer(Modifier.height(12.dp))
                        Text(
                            text = when {
                                isMasterPrompt -> I18nDictionary.t(context, "native_android.master_pwd_title", "Certificar dispositivo")
                                connectionMode == ConnectionMode.REVOKED -> "Acceso revocado"
                                showServerDiscoverer -> I18nDictionary.t(context, "native_android.discoverer_title", "Servidores Recursos")
                                else -> "Conectando al servidor"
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
                                        Text("Verificando...")
                                    } else {
                                        Text("Autorizar")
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
                                                .border(
                                                    width = if (focused) 2.dp else 0.dp,
                                                    color = MaterialTheme.colorScheme.primary,
                                                    shape = RoundedCornerShape(14.dp)
                                                )
                                                .onFocusChanged { focused = it.isFocused }
                                                .focusable()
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
                                                Text("Conectar", color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.Bold, fontSize = 12.sp)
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
                                label = { Text("IP o dominio del servidor") },
                                placeholder = { Text("192.168.1.50:8085") },
                                modifier = Modifier.fillMaxWidth()
                            )
                            Spacer(Modifier.height(10.dp))
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                OutlinedButton(onClick = onRescanLocalServers, modifier = Modifier.weight(1f)) {
                                    Icon(Icons.Default.Search, contentDescription = null, modifier = Modifier.size(16.dp))
                                    Spacer(Modifier.width(6.dp))
                                    Text("Buscar")
                                }
                                Button(
                                    onClick = { if (manualHostInput.isNotBlank()) onSelectDiscoveredServer(manualHostInput.trim()) },
                                    enabled = manualHostInput.isNotBlank(),
                                    modifier = Modifier.weight(1f)
                                ) {
                                    Text("Conectar")
                                }
                            }
                            if (connectionMode == ConnectionMode.REVOKED && activeUrl.isNotBlank()) {
                                Spacer(Modifier.height(8.dp))
                                TextButton(onClick = onRequestMasterPasswordUnlock) {
                                    Icon(Icons.Default.Lock, contentDescription = null, modifier = Modifier.size(16.dp))
                                    Spacer(Modifier.width(6.dp))
                                    Text("Introducir contraseña maestra")
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
