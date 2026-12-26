package com.cminewar.recursoscockpit.ui

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.security.KeyChain
import android.util.Base64
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.cminewar.recursoscockpit.BuildConfig
import com.cminewar.recursoscockpit.data.ApiService
import com.cminewar.recursoscockpit.data.DEFAULT_ANDROID_THEMES
import com.cminewar.recursoscockpit.data.GithubAndroidReleaseInfo
import com.cminewar.recursoscockpit.data.NativeLogUploader
import com.cminewar.recursoscockpit.data.RemoteThemeItem
import com.cminewar.recursoscockpit.data.SecurePreferences
import com.cminewar.recursoscockpit.i18n.I18nDictionary
import com.cminewar.recursoscockpit.theme.parseThemeHexColor
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import org.json.JSONObject
import java.net.URLEncoder
import java.util.Locale

private val GOOGLE_ERROR_SECRET_REGEXES: List<Pair<Regex, String>> = listOf(
    Regex("(?i)authorization\\s*[:=]\\s*(?:bearer|basic|token)\\s+[^\\s,;\"']+"),
    Regex("(?i)\\bbearer\\s+[a-z0-9._\\-+/=]{8,}"),
    Regex("\\beyJ[A-Za-z0-9_\\-]{8,}\\.[A-Za-z0-9_\\-]{8,}\\.[A-Za-z0-9_\\-]{8,}\\b"),
    Regex("\\bAIza[0-9A-Za-z\\-_]{20,}\\b"),
    Regex("\\b(?:ghp|gho|ghu|ghs|ghr|github_pat)_[0-9A-Za-z_]{16,}\\b"),
    Regex("\\bsk-[0-9A-Za-z_\\-]{16,}\\b"),
    Regex("(?i)(?:set-)?cookie\\s*[:=]\\s*[^\\r\\n]+"),
    Regex("(?i)(?:password|passwd|pwd|pass|secret|token|api[_-]?key|access[_-]?key|session[_-]?id|sid|csrf|master[_-]?key|private[_-]?key)\\s*[:=]\\s*[^\\s,;\"'&]+"),
    Regex("(?i)[a-z][a-z0-9+.-]*://[^\\s/@]+:[^\\s/@]+@[^\\s]+"),
    Regex("(?i)https?://(?:10\\.\\d{1,3}\\.\\d{1,3}\\.\\d{1,3}|192\\.168\\.\\d{1,3}\\.\\d{1,3}|172\\.(?:1[6-9]|2\\d|3[01])\\.\\d{1,3}\\.\\d{1,3}|127\\.\\d{1,3}\\.\\d{1,3}\\.\\d{1,3}|localhost|[^\\s/:]+\\.(?:local|lan|home|internal))(?::\\d+)?[^\\s]*"),
    Regex("\\b(?:10\\.\\d{1,3}\\.\\d{1,3}\\.\\d{1,3}|192\\.168\\.\\d{1,3}\\.\\d{1,3}|172\\.(?:1[6-9]|2\\d|3[01])\\.\\d{1,3}\\.\\d{1,3}|127\\.\\d{1,3}\\.\\d{1,3}\\.\\d{1,3})\\b"),
    Regex("(?i)\\b[a-z0-9_-]+\\.(?:local|lan|home|internal)\\b"),
    Regex("(?i)\\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}\\b"),
    Regex("(?i)\\b(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\\b"),
    Regex("(?i)\\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\\b"),
    Regex("\\b\\d{4}-\\d{2}-\\d{2}[T ]\\d{2}:\\d{2}:\\d{2}(?:\\.\\d+)?(?:Z|[+-]\\d{2}:?\\d{2})?\\b")
).map { it to " " }

fun sanitizeGoogleErrorQuery(rawQuery: String): String {
    var clean = rawQuery.replace('\n', ' ').replace('\r', ' ').trim()
    GOOGLE_ERROR_SECRET_REGEXES.forEach { (rx, repl) ->
        clean = rx.replace(clean, repl)
    }
    clean = Regex("https?://\\S+", RegexOption.IGNORE_CASE).replace(clean, " ")
    clean = Regex("\\s+").replace(clean, " ").trim()
    return clean.take(160).ifBlank { "linux system error troubleshooting" }
}

fun openGoogleErrorSearch(ctx: Context, rawQuery: String, onToast: (String) -> Unit) {
    val q = sanitizeGoogleErrorQuery(rawQuery)
    val url = "https://www.google.com/search?q=${Uri.encode(q)}"
    runCatching {
        val intent = Intent(Intent.ACTION_VIEW, Uri.parse(url)).apply {
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }
        ctx.startActivity(intent)
    }.onFailure {
        onToast("No se pudo abrir el navegador")
    }
}

internal fun formatTelemetrySourceStatus(ctx: Context, src: JSONObject?): String {
    if (src == null) return I18nDictionary.t(ctx, "creds.status_offline", "Sin conexión")
    val state = src.optString("state", "").lowercase(Locale.ROOT)
    val staleAge = src.optInt("stale_age_sec", 0)
    return when {
        state == "healthy" || (state.isBlank() && src.optBoolean("available", false)) ->
            I18nDictionary.t(ctx, "creds.status_online", "Activo")
        state == "stale" || src.optBoolean("stale", false) -> {
            val base = I18nDictionary.t(ctx, "creds.status_stale", "Caché temporal")
            if (staleAge > 0) "$base (${staleAge}s)" else base
        }
        state == "unconfigured" || (src.has("configured") && !src.optBoolean("configured", true)) ->
            I18nDictionary.t(ctx, "creds.status_unconfigured", "Sin configurar")
        else ->
            I18nDictionary.t(ctx, "creds.status_offline", "Sin conexión")
    }
}

private fun parseColorHex(hex: String, fallbackIdx: Int): Color {
    val palette = listOf(
        Color(0xFF1E6B38),
        Color(0xFF0E7490),
        Color(0xFFD97706),
        Color(0xFF7C3AED),
        Color(0xFFDC2626),
        Color(0xFF2563EB),
        Color(0xFF059669),
        Color(0xFF6B7280)
    )
    return try {
        val clean = hex.trim()
        if (clean.startsWith("#") && (clean.length == 7 || clean.length == 9)) {
            Color(android.graphics.Color.parseColor(clean))
        } else palette[fallbackIdx % palette.size]
    } catch (_: Exception) {
        palette[fallbackIdx % palette.size]
    }
}

// =========================================================================
// 4. PROGRAMAS (PROCESOS 24H, DOCKER, SYSTEMD, MULTIMEDIA, TELEGRAM)
// =========================================================================
@Composable
fun NativeProgramsTab(
    apiService: ApiService,
    activeUrl: String,
    rawMetrics: JSONObject?,
    selectedSubTab: String,
    onSelectSubTab: (String) -> Unit,
    initialSearchFilter: String = "",
    isDark: Boolean,
    onToast: (String) -> Unit
) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()

    var searchQuery by remember(initialSearchFilter) { mutableStateOf(initialSearchFilter) }
    var procMetric by remember { mutableStateOf("cpu") }
    var stackedRes by remember { mutableStateOf<JSONObject?>(null) }
    var systemdFilter by remember { mutableStateOf("all") }
    var botConfig by remember { mutableStateOf<JSONObject?>(null) }
    var botMessage by remember { mutableStateOf("") }
    var botNewUserId by remember { mutableStateOf("") }
    var confirmReq by remember { mutableStateOf<Triple<String, String, () -> Unit>?>(null) }

    LaunchedEffect(activeUrl, selectedSubTab, procMetric) {
        if (activeUrl.isBlank()) return@LaunchedEffect
        when (selectedSubTab) {
            "processes" -> {
                val (res, _) = apiService.fetchProcessHistory(activeUrl, metric = procMetric, hours = 24)
                stackedRes = res
            }
            "telegram" -> {
                val (cfg, _) = apiService.apiGetJson(activeUrl, "/api/telegram_bot")
                botConfig = cfg
            }
        }
    }

    val procs = rawMetrics?.optJSONArray("system_processes").toObjectList()
    val dockers = rawMetrics?.optJSONArray("docker_activities").toObjectList()
    val services = rawMetrics?.optJSONArray("systemd_services").toObjectList()
    val emby = rawMetrics?.optJSONObject("emby")
    val videoface = rawMetrics?.optJSONObject("videoface")
    val torrentsArr = rawMetrics?.optJSONArray("torrents")?.toObjectList()
        ?: rawMetrics?.optJSONObject("torrents")?.optJSONArray("items").toObjectList()
    val torrentStats = rawMetrics?.optJSONObject("torrent_stats")

    confirmReq?.let { (title, msg, action) ->
        DestructiveConfirmDialog(title = title, message = msg, confirmLabel = "Confirmar", onConfirm = action) {
            confirmReq = null
        }
    }

    Column(modifier = Modifier.fillMaxSize()) {
        NativeSubTabRow(
            tabs = listOf(
                "processes" to I18nDictionary.t(ctx, "apps.subtabs.processes", "Procesos"),
                "docker" to I18nDictionary.t(ctx, "apps.subtabs.containers", "Docker"),
                "services" to I18nDictionary.t(ctx, "apps.subtabs.services", "Servicios"),
                "media" to I18nDictionary.t(ctx, "apps.subtabs.media", "Multimedia"),
                "videoface" to I18nDictionary.t(ctx, "apps.subtabs.videoface", "Reconocimiento facial"),
                "dubbing" to I18nDictionary.t(ctx, "apps.subtabs.dubbing", "Traductor IA"),
                "telegram" to I18nDictionary.t(ctx, "apps.subtabs.bots", "Telegram")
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
            if (selectedSubTab in listOf("processes", "docker", "services")) {
                OutlinedTextField(
                    value = searchQuery,
                    onValueChange = { searchQuery = it },
                    placeholder = { Text(I18nDictionary.t(ctx, "apps.filter_placeholder", "Filtrar...")) },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth()
                )
            }

            val q = searchQuery.trim().lowercase()

            when (selectedSubTab) {
                "processes" -> {
                    Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        listOf("cpu" to "CPU", "ram" to "RAM", "vram" to "VRAM", "io" to "Disco E/S").forEach { (id, lbl) ->
                            FilterChip(selected = procMetric == id, onClick = { procMetric = id }, label = { Text(lbl, fontSize = 11.sp) })
                        }
                    }

                    val stSeries = remember(stackedRes) {
                        stackedRes?.optJSONArray("series").toObjectList().mapIndexed { idx, s ->
                            StackedSeriesItem(
                                label = s.optString("label", s.optString("id", "proc")),
                                values = s.optJSONArray("data").toFloatList(),
                                color = parseColorHex(s.optString("color", ""), idx),
                                avg = s.optDouble("avg", 0.0).toFloat(),
                                peak = s.optDouble("peak", 0.0).toFloat(),
                                last = s.optDouble("last", 0.0).toFloat()
                            )
                        }
                    }
                    NativeStackedAreaChart(
                        title = "Procesos 24h · ${procMetric.uppercase()}",
                        series = stSeries,
                        unit = stackedRes?.optString("unit", "%") ?: "%",
                        isDark = isDark
                    )

                    val sortedProcs = procs.filter {
                        q.isEmpty() || it.optString("name", "").lowercase().contains(q) || it.optString("pid", "").contains(q)
                    }.sortedByDescending {
                        when (procMetric) {
                            "ram" -> it.optDouble("mem_percent", 0.0)
                            "vram" -> it.optDouble("gpu_vram_mb", 0.0)
                            "io" -> it.optDouble("io_read_mb_s", 0.0) + it.optDouble("io_write_mb_s", 0.0)
                            else -> it.optDouble("cpu_norm_percent", it.optDouble("cpu_percent", 0.0))
                        }
                    }.take(45)

                    val maxVal = when (procMetric) {
                        "ram" -> sortedProcs.maxOfOrNull { it.optDouble("mem_percent", 0.0).toFloat() }?.coerceAtLeast(10f) ?: 100f
                        "vram" -> sortedProcs.maxOfOrNull { it.optDouble("gpu_vram_mb", 0.0).toFloat() }?.coerceAtLeast(128f) ?: 1024f
                        "io" -> sortedProcs.maxOfOrNull { (it.optDouble("io_read_mb_s", 0.0) + it.optDouble("io_write_mb_s", 0.0)).toFloat() }?.coerceAtLeast(1f) ?: 100f
                        else -> sortedProcs.maxOfOrNull { it.optDouble("cpu_norm_percent", it.optDouble("cpu_percent", 0.0)).toFloat() }?.coerceAtLeast(10f) ?: 100f
                    }

                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                            Text("Procesos activos (${sortedProcs.size})", style = MaterialTheme.typography.titleSmall)
                            sortedProcs.forEach { p ->
                                val nm = p.optString("name", "proc")
                                val pid = p.optString("pid", "")
                                val v = when (procMetric) {
                                    "ram" -> p.optDouble("mem_percent", 0.0).toFloat()
                                    "vram" -> p.optDouble("gpu_vram_mb", 0.0).toFloat()
                                    "io" -> (p.optDouble("io_read_mb_s", 0.0) + p.optDouble("io_write_mb_s", 0.0)).toFloat()
                                    else -> p.optDouble("cpu_norm_percent", p.optDouble("cpu_percent", 0.0)).toFloat()
                                }
                                val right = when (procMetric) {
                                    "ram" -> String.format("%.1f%% RAM", v)
                                    "vram" -> String.format("%.0f MB", v)
                                    "io" -> String.format("%.1f MB/s", v)
                                    else -> String.format("%.1f%% CPU", v)
                                }
                                NativeHorizontalBarRow("$nm ($pid)", v, right, isDark, maxValue = maxVal)
                            }
                        }
                    }
                }

                "docker" -> {
                    val filtered = dockers.filter {
                        q.isEmpty() || it.optString("name", "").lowercase().contains(q) || it.optString("image", "").lowercase().contains(q)
                    }
                    if (filtered.isEmpty()) {
                        Text(I18nDictionary.t(ctx, "apps.containers_empty", "Sin contenedores Docker."), style = MaterialTheme.typography.bodySmall)
                    } else {
                        filtered.forEach { c ->
                            val id = c.optString("id", c.optString("name", ""))
                            val nm = c.optString("name", id)
                            val st = c.optString("status", c.optString("state", "unknown"))
                            val running = c.optBoolean("running", st.lowercase().contains("running") || st.lowercase().startsWith("up"))
                            val cpuP = c.optDouble("cpu_percent", -1.0)
                            val memMb = c.optDouble("mem_used_mb", -1.0)

                            ElevatedCard(Modifier.fillMaxWidth()) {
                                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                        Column(Modifier.weight(1f)) {
                                            Text(nm, fontWeight = FontWeight.Bold, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                            Text(c.optString("image", ""), fontFamily = FontFamily.Monospace, fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                        }
                                        Text(
                                            if (running) I18nDictionary.t(ctx, "apps.container_running", "Activo") else I18nDictionary.t(ctx, "apps.container_stopped", "Detenido"),
                                            fontFamily = FontFamily.Monospace,
                                            fontSize = 11.sp,
                                            color = if (running) statusSemanticColor("nominal", isDark) else statusSemanticColor("warning", isDark)
                                        )
                                    }
                                    if (running && cpuP >= 0 && memMb > 0) {
                                        Text("CPU ${String.format("%.1f%%", cpuP)} · RAM ${String.format("%.1f MB", memMb)}", fontFamily = FontFamily.Monospace, fontSize = 11.sp)
                                    }
                                    Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                        if (!running) {
                                            Button(onClick = {
                                                scope.launch {
                                                    val (r, code) = apiService.apiPostJson(activeUrl, "/api/service/action", mapOf("type" to "docker", "target" to nm, "action" to "start"))
                                                    onToast(formatApiError(r, code, "Iniciando $nm"))
                                                }
                                            }) { Text(I18nDictionary.t(ctx, "apps.start", "Iniciar"), fontSize = 11.sp) }
                                        } else {
                                            OutlinedButton(onClick = {
                                                confirmReq = Triple("Reiniciar $nm", "El contenedor se reiniciará brevemente.", {
                                                    scope.launch {
                                                        val (r, code) = apiService.apiPostJson(activeUrl, "/api/service/action", mapOf("type" to "docker", "target" to nm, "action" to "restart"))
                                                        onToast(formatApiError(r, code, "Reiniciando $nm"))
                                                    }
                                                })
                                            }) { Text(I18nDictionary.t(ctx, "apps.restart", "Reiniciar"), fontSize = 11.sp) }
                                            TextButton(onClick = {
                                                confirmReq = Triple("Detener $nm", "¿Detener el contenedor Docker?", {
                                                    scope.launch {
                                                        val (r, code) = apiService.apiPostJson(activeUrl, "/api/service/action", mapOf("type" to "docker", "target" to nm, "action" to "stop"))
                                                        onToast(formatApiError(r, code, "Detenido $nm"))
                                                    }
                                                })
                                            }) { Text(I18nDictionary.t(ctx, "apps.stop", "Detener"), color = MaterialTheme.colorScheme.error, fontSize = 11.sp) }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                "services" -> {
                    Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        listOf("all" to "Todos", "active" to "Activos", "failed" to "Con error").forEach { (id, lbl) ->
                            FilterChip(selected = systemdFilter == id, onClick = { systemdFilter = id }, label = { Text(lbl, fontSize = 11.sp) })
                        }
                    }

                    val filteredSvc = services.filter { s ->
                        val activeState = s.optString("active", s.optString("state", "")).lowercase()
                        val okFilter = when (systemdFilter) {
                            "active" -> activeState == "active" || activeState == "running"
                            "failed" -> activeState == "failed" || activeState == "error"
                            else -> true
                        }
                        val okQ = q.isEmpty() || s.optString("name", "").lowercase().contains(q) || s.optString("unit", "").lowercase().contains(q)
                        okFilter && okQ
                    }.take(60)

                    if (filteredSvc.isEmpty()) {
                        Text(I18nDictionary.t(ctx, "apps.systemd_empty", "Sin servicios coincidentes."), style = MaterialTheme.typography.bodySmall)
                    } else {
                        filteredSvc.forEach { s ->
                            val unit = s.optString("unit", s.optString("name", ""))
                            val activeState = s.optString("active", s.optString("state", "unknown"))
                            val isActive = activeState.lowercase() in listOf("active", "running")
                            ElevatedCard(Modifier.fillMaxWidth()) {
                                Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                        Column(Modifier.weight(1f)) {
                                            Text(s.optString("name", unit), fontWeight = FontWeight.SemiBold, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                            Text("$unit · ${s.optString("sub", activeState)}", fontFamily = FontFamily.Monospace, fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                        }
                                        Text(
                                            activeState,
                                            fontFamily = FontFamily.Monospace,
                                            fontSize = 11.sp,
                                            color = if (isActive) statusSemanticColor("nominal", isDark) else statusSemanticColor("critical", isDark)
                                        )
                                    }
                                    Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                        if (!isActive) {
                                            Button(onClick = {
                                                scope.launch {
                                                    val (r, code) = apiService.apiPostJson(activeUrl, "/api/service/action", mapOf("type" to "systemd", "target" to unit, "action" to "start"))
                                                    onToast(formatApiError(r, code, "Iniciado $unit"))
                                                }
                                            }) { Text(I18nDictionary.t(ctx, "apps.start", "Iniciar"), fontSize = 11.sp) }
                                        } else {
                                            OutlinedButton(onClick = {
                                                confirmReq = Triple("Reiniciar $unit", "¿Reiniciar servicio systemd?", {
                                                    scope.launch {
                                                        val (r, code) = apiService.apiPostJson(activeUrl, "/api/service/action", mapOf("type" to "systemd", "target" to unit, "action" to "restart"))
                                                        onToast(formatApiError(r, code, "Reiniciado $unit"))
                                                    }
                                                })
                                            }) { Text(I18nDictionary.t(ctx, "apps.restart", "Reiniciar"), fontSize = 11.sp) }
                                            TextButton(onClick = {
                                                confirmReq = Triple("Detener $unit", "¿Detener servicio systemd?", {
                                                    scope.launch {
                                                        val (r, code) = apiService.apiPostJson(activeUrl, "/api/service/action", mapOf("type" to "systemd", "target" to unit, "action" to "stop"))
                                                        onToast(formatApiError(r, code, "Detenido $unit"))
                                                    }
                                                })
                                            }) { Text(I18nDictionary.t(ctx, "apps.stop", "Detener"), color = MaterialTheme.colorScheme.error, fontSize = 11.sp) }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                "media" -> {
                    val online = emby?.optBoolean("online", emby.optBoolean("available", false)) == true
                    val embyName = emby?.optString("server_name", "Emby Media Server")?.ifBlank { "Emby Media Server" } ?: "Emby Media Server"
                    val sessions = emby?.optJSONArray("sessions").toObjectList()
                    val recentMedia = emby?.optJSONArray("recent_media").toObjectList()

                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Text(embyName, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                            if (online) {
                                InfoMetricRow(
                                    I18nDictionary.t(ctx, "apps.movies", "Catálogo"),
                                    "Películas ${emby?.optInt("movies_count", 0)} · Series ${emby?.optInt("series_count", 0)} · Ep ${emby?.optInt("episodes_count", 0)}"
                                )
                                val activeStreams = emby?.optInt("active_streams", sessions.size) ?: sessions.size
                                InfoMetricRow(
                                    I18nDictionary.t(ctx, "apps.emby_streams", "Streams activos", mapOf("name" to embyName, "count" to activeStreams)),
                                    "$activeStreams"
                                )
                                sessions.take(6).forEach { s ->
                                    InfoMetricRow(s.optString("user", "Usuario"), "${s.optString("title", s.optString("now_playing", ""))} (${s.optString("client", "")})")
                                }
                                if (recentMedia.isNotEmpty()) {
                                    HorizontalDivider()
                                    Text("Recientes en Emby", style = MaterialTheme.typography.labelLarge)
                                    recentMedia.take(5).forEach { rm ->
                                        InfoMetricRow(rm.optString("name", rm.optString("title", "Media")), rm.optString("type", ""))
                                    }
                                }
                            } else {
                                Text(I18nDictionary.t(ctx, "apps.emby_unavailable", "Servidor Emby no conectado"), style = MaterialTheme.typography.bodySmall)
                            }
                        }
                    }

                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Text("${I18nDictionary.t(ctx, "apps.downloads_title", "Torrents")} (${torrentsArr.size})", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                            torrentStats?.let { ts ->
                                val dlStr = formatRateNative(ts.optDouble("dl_info_speed", ts.optDouble("download_speed", 0.0)))
                                val ulStr = formatRateNative(ts.optDouble("up_info_speed", ts.optDouble("upload_speed", 0.0)))
                                InfoMetricRow(
                                    I18nDictionary.t(ctx, "apps.dl_speeds", "Velocidad global", mapOf("dl" to dlStr, "up" to ulStr)),
                                    "↓ $dlStr · ↑ $ulStr"
                                )
                            }
                            if (torrentsArr.isEmpty()) {
                                Text(I18nDictionary.t(ctx, "apps.downloads_empty", "Sin torrents activos."), style = MaterialTheme.typography.bodySmall)
                            } else {
                                torrentsArr.take(25).forEach { t ->
                                    val pct = t.optDouble("progress", 0.0).toFloat().coerceIn(0f, 100f)
                                    val dl = t.optDouble("dlspeed", t.optDouble("dl_speed", 0.0))
                                    val ul = t.optDouble("upspeed", t.optDouble("ul_speed", 0.0))
                                    val ratio = t.optDouble("ratio", 0.0)
                                    NativeHorizontalBarRow(
                                        label = t.optString("name", "Torrent"),
                                        percent = pct,
                                        rightText = "${String.format("%.1f%%", pct)} · ↓${formatRateNative(dl)} ↑${formatRateNative(ul)} · R:${String.format("%.2f", ratio)}",
                                        isDark = isDark
                                    )
                                }
                            }
                        }
                    }
                }

                "videoface" -> {
                    NativeVideoFaceSection(
                        apiService = apiService,
                        activeUrl = activeUrl,
                        summaryFallback = videoface,
                        isDark = isDark,
                        onToast = onToast
                    )
                }

                "dubbing" -> {
                    NativeDubbingSection(
                        apiService = apiService,
                        activeUrl = activeUrl,
                        summaryFallback = rawMetrics?.optJSONObject("dubbing"),
                        isDark = isDark,
                        onToast = onToast
                    )
                }

                "telegram" -> {
                    val bot = botConfig
                    val botStatus = bot?.optJSONObject("bot_status") ?: bot
                    val botCfg = bot?.optJSONObject("config") ?: bot
                    val online = botStatus?.optBoolean("online", botStatus.optBoolean("running", false)) == true
                    val notifyTorrents = botCfg?.optBoolean("notify_completed_torrents", false) == true
                    val notifyNetChanges = botCfg?.optBoolean("notify_network_changes", true) == true
                    val allowedUsers = (bot?.optJSONArray("allowed_users") ?: botStatus?.optJSONArray("allowed_users"))?.let { arr ->
                        (0 until arr.length()).map { arr.optString(it, "").trim() }.filter { it.isNotEmpty() }
                    } ?: emptyList()

                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text(I18nDictionary.t(ctx, "apps.bot_status_title", "Bot de Telegram"), style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                            InfoMetricRow("Estado", if (online) I18nDictionary.t(ctx, "apps.bot_online", "En línea") else I18nDictionary.t(ctx, "apps.bot_offline", "Detenido"))
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                Text("Avisar torrents completados", style = MaterialTheme.typography.bodySmall)
                                Switch(checked = notifyTorrents, onCheckedChange = { chk ->
                                    scope.launch {
                                        val (r, c) = apiService.apiPostJson(activeUrl, "/api/telegram_bot/config", mapOf("notify_completed_torrents" to chk))
                                        onToast(formatApiError(r, c, "Preferencia guardada"))
                                        val (cfg, _) = apiService.apiGetJson(activeUrl, "/api/telegram_bot")
                                        botConfig = cfg
                                    }
                                })
                            }
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                Text("Alertas de cambios en red", style = MaterialTheme.typography.bodySmall)
                                Switch(checked = notifyNetChanges, onCheckedChange = { chk ->
                                    scope.launch {
                                        val (r, c) = apiService.apiPostJson(activeUrl, "/api/telegram_bot/config", mapOf("notify_network_changes" to chk))
                                        onToast(formatApiError(r, c, "Preferencia guardada"))
                                        val (cfg, _) = apiService.apiGetJson(activeUrl, "/api/telegram_bot")
                                        botConfig = cfg
                                    }
                                })
                            }

                            OutlinedTextField(
                                value = botMessage,
                                onValueChange = { botMessage = it },
                                placeholder = { Text(I18nDictionary.t(ctx, "network.telegram_placeholder", "Mensaje o alerta de prueba...")) },
                                singleLine = true,
                                modifier = Modifier.fillMaxWidth()
                            )
                            Button(onClick = {
                                scope.launch {
                                    val msg = botMessage.trim().ifBlank { "Test desde Recursos Android" }
                                    val (r, c) = apiService.apiPostJson(activeUrl, "/api/telegram_bot/send", mapOf("message" to msg))
                                    onToast(formatApiError(r, c, "Mensaje enviado"))
                                    botMessage = ""
                                }
                            }) { Text(I18nDictionary.t(ctx, "network.send", "Enviar mensaje"), fontSize = 11.sp) }

                            HorizontalDivider()
                            Text("Lista blanca (IDs Telegram)", style = MaterialTheme.typography.labelLarge)
                            allowedUsers.forEach { uid ->
                                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                    Text(uid, fontFamily = FontFamily.Monospace)
                                    TextButton(onClick = {
                                        scope.launch {
                                            val uidNum = uid.toLongOrNull() ?: return@launch
                                            val (r, c) = apiService.apiPostJson(activeUrl, "/api/telegram_bot/whitelist/remove", mapOf("user_id" to uidNum))
                                            onToast(formatApiError(r, c, "Usuario quitado"))
                                            val (cfg, _) = apiService.apiGetJson(activeUrl, "/api/telegram_bot")
                                            botConfig = cfg
                                        }
                                    }) { Text("Quitar", color = MaterialTheme.colorScheme.error, fontSize = 11.sp) }
                                }
                            }
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                                OutlinedTextField(value = botNewUserId, onValueChange = { botNewUserId = it }, placeholder = { Text("Chat ID numérico") }, singleLine = true, modifier = Modifier.weight(1f))
                                OutlinedButton(
                                    enabled = botNewUserId.trim().toLongOrNull() != null,
                                    onClick = {
                                        scope.launch {
                                            val newId = botNewUserId.trim().toLongOrNull() ?: return@launch
                                            val (r, c) = apiService.apiPostJson(activeUrl, "/api/telegram_bot/whitelist/add", mapOf("user_id" to newId))
                                            onToast(formatApiError(r, c, "Usuario añadido"))
                                            botNewUserId = ""
                                            val (cfg, _) = apiService.apiGetJson(activeUrl, "/api/telegram_bot")
                                            botConfig = cfg
                                        }
                                    }
                                ) { Text("Añadir", fontSize = 11.sp) }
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
// 5. SISTEMA (ACTUALIZACIONES, CERTIFICADOS, CONSOLA IA, MANUAL, AJUSTES)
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
    @Suppress("UNUSED_PARAMETER") activeThemeId: String = "native",
    @Suppress("UNUSED_PARAMETER") activeInterfaceId: String = "native",
    @Suppress("UNUSED_PARAMETER") themesCatalog: List<RemoteThemeItem> = DEFAULT_ANDROID_THEMES,
    @Suppress("UNUSED_PARAMETER") isDarkTheme: Boolean = false,
    uiThemePref: String = "",
    @Suppress("UNUSED_PARAMETER") onSelectTheme: (String) -> Unit = {},
    @Suppress("UNUSED_PARAMETER") onSelectInterface: (String) -> Unit = {},
    @Suppress("UNUSED_PARAMETER") onSyncThemesOta: () -> Unit = {},
    onThemeChanged: (String) -> Unit,
    onRescanServers: () -> Unit,
    onToast: (String) -> Unit
) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    val activeLocale = remember(ctx) { I18nDictionary.resolveSystemLanguage(ctx) }

    var updatesStatus by remember { mutableStateOf<JSONObject?>(null) }
    var nativeReleases by remember { mutableStateOf<JSONObject?>(null) }
    var devicesList by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var renameId by remember { mutableStateOf<String?>(null) }
    var renameText by remember { mutableStateOf("") }
    var mtlsIssuedDialog by remember { mutableStateOf<JSONObject?>(null) }
    var issuingMtlsId by remember { mutableStateOf<String?>(null) }
    var logsRes by remember { mutableStateOf<JSONObject?>(null) }
    var nativeLogsRes by remember { mutableStateOf<JSONObject?>(null) }
    var nlogPlatform by remember { mutableStateOf("all") }
    var nlogWindow by remember { mutableStateOf("24h") }
    var nlogLevel by remember { mutableStateOf("ALL") }
    var nlogQuery by remember { mutableStateOf("") }
    var uploadingNativeLogs by remember { mutableStateOf(false) }
    var manualSearch by remember { mutableStateOf("") }
    var expandedManualIdx by remember { mutableStateOf<Int?>(0) }
    var confirmReq by remember { mutableStateOf<Triple<String, String, () -> Unit>?>(null) }

    // Estado de credenciales unificadas y bloqueo de edición
    var credsJson by remember { mutableStateOf<JSONObject?>(null) }
    var credsEditLocked by remember { mutableStateOf(false) }
    var credsBusy by remember { mutableStateOf(false) }
    var showUnlockDialog by remember { mutableStateOf(false) }
    var showLockConfirmDialog by remember { mutableStateOf(false) }
    var unlockMasterKey by remember { mutableStateOf("") }
    var aiConsoleBusy by remember { mutableStateOf(false) }
    var aiConsoleError by remember { mutableStateOf<Pair<String, String>?>(null) }
    var cRouterIp by remember { mutableStateOf("") }
    var cRouterPort by remember { mutableStateOf("22") }
    var cRouterUser by remember { mutableStateOf("") }
    var cRouterPass by remember { mutableStateOf("") }
    var cPhMode by remember { mutableStateOf("local_db") }
    var cPhDb by remember { mutableStateOf("/etc/pihole/pihole-FTL.db") }
    var cPhUrl by remember { mutableStateOf("") }
    var cPhPass by remember { mutableStateOf("") }
    var cGeminiKey by remember { mutableStateOf("") }
    var cImmichUrl by remember { mutableStateOf("") }
    var cImmichKey by remember { mutableStateOf("") }
    var cDuckDom by remember { mutableStateOf("") }
    var cDuckTok by remember { mutableStateOf("") }
    var cTgTok by remember { mutableStateOf("") }

    fun applyCredsStatus(res: JSONObject?) {
        if (res == null) return
        credsJson = res
        credsEditLocked = res.optBoolean("edit_locked", false)
        res.optJSONObject("router")?.let { r ->
            cRouterIp = r.optString("router_ip", "")
            cRouterPort = r.optInt("router_port", 22).toString()
            cRouterUser = r.optString("router_user", "")
        }
        res.optJSONObject("pihole")?.let { p ->
            cPhMode = p.optString("mode", "local_db").ifBlank { "local_db" }
            cPhDb = p.optString("db_path", "/etc/pihole/pihole-FTL.db").ifBlank { "/etc/pihole/pihole-FTL.db" }
            cPhUrl = p.optString("url", "")
        }
        res.optJSONObject("services")?.let { s ->
            cImmichUrl = s.optString("immich_url", "")
            cDuckDom = s.optString("duckdns_domain", "")
        }
    }

    suspend fun reloadCredentials() {
        val (d, c) = apiService.apiGetJson(activeUrl, "/api/settings/credentials")
        if (c == 200 && d != null) applyCredsStatus(d)
    }

    suspend fun reloadDevices() {
        val (arr, _) = apiService.apiGetJsonArray(activeUrl, "/api/auth/devices")
        if (arr != null) devicesList = arr.toObjectList()
    }

    suspend fun reloadLogs() {
        val (lg, _) = apiService.apiGetJson(activeUrl, "/api/system/logs?limit=40&refresh=1", timeoutMs = 10000L)
        if (lg != null) logsRes = lg
    }

    suspend fun reloadNativeLogs() {
        if (activeUrl.isBlank()) return
        val qEnc = URLEncoder.encode(nlogQuery.trim(), "UTF-8")
        val path = "/api/native-logs?window=$nlogWindow&platform=$nlogPlatform&level=$nlogLevel&limit=120" +
            if (nlogQuery.isNotBlank()) "&q=$qEnc" else ""
        val (nl, code) = apiService.apiGetJson(activeUrl, path, timeoutMs = 8000L)
        if (code == 200 && nl != null) nativeLogsRes = nl
    }

    val lifecycleOwner = LocalLifecycleOwner.current
    LaunchedEffect(activeUrl, selectedSubTab, nlogPlatform, nlogWindow, nlogLevel, nlogQuery) {
        if (activeUrl.isBlank()) return@LaunchedEffect
        when (selectedSubTab) {
            "updates" -> {
                val (st, _) = apiService.apiGetJson(activeUrl, "/api/version")
                updatesStatus = st
                val (nr, _) = apiService.apiGetJson(activeUrl, "/api/native/github-releases")
                nativeReleases = nr
            }
            "certs" -> reloadDevices()
            "credentials" -> reloadCredentials()
            "console" -> reloadLogs()
            "native-logs" -> {
                if (nlogQuery.isNotBlank()) delay(350L)
                reloadNativeLogs()
                lifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
                    while (true) {
                        delay(4000L)
                        reloadNativeLogs()
                    }
                }
            }
        }
    }

    confirmReq?.let { (title, msg, action) ->
        DestructiveConfirmDialog(title = title, message = msg, confirmLabel = "Confirmar", onConfirm = action) {
            confirmReq = null
        }
    }

    renameId?.let { devId ->
        AlertDialog(
            onDismissRequest = { renameId = null },
            title = { Text("Renombrar dispositivo") },
            text = { OutlinedTextField(value = renameText, onValueChange = { renameText = it }, singleLine = true) },
            confirmButton = {
                Button(onClick = {
                    val nm = renameText.trim()
                    renameId = null
                    if (nm.isNotEmpty()) {
                        scope.launch {
                            val (r, c) = apiService.apiPostJson(activeUrl, "/api/auth/rename-device", mapOf("id" to devId, "alias" to nm))
                            onToast(formatApiError(r, c, "Nombre guardado"))
                            reloadDevices()
                        }
                    }
                }) { Text("Guardar") }
            },
            dismissButton = {
                TextButton(onClick = { renameId = null }) { Text("Cancelar") }
            }
        )
    }

    Column(modifier = Modifier.fillMaxSize()) {
        NativeSubTabRow(
            tabs = listOf(
                "updates" to I18nDictionary.t(ctx, "more.subtabs.updates", "Actualizaciones"),
                "certs" to I18nDictionary.t(ctx, "more.subtabs.devices", "Dispositivos"),
                "credentials" to I18nDictionary.t(ctx, "more.subtabs.credentials", "Credenciales"),
                "console" to I18nDictionary.t(ctx, "more.subtabs.console", "Consola"),
                "native-logs" to I18nDictionary.t(ctx, "more.subtabs.native_logs", "Logs de Apps"),
                "manual" to I18nDictionary.t(ctx, "more.subtabs.manual", "Manual"),
                "prefs" to I18nDictionary.t(ctx, "more.subtabs.settings", "Ajustes")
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
                    val curSrv = serverVersion.ifBlank { updatesStatus?.optString("current_version", rawMetrics?.optJSONObject("version_info")?.optString("version", "") ?: "") ?: "" }
                    val remoteSrv = updatesStatus?.optString("remote_version", "") ?: ""
                    val hasSrvUpdate = updatesStatus?.optBoolean("update_available", false) == true
                    val autoEnabled = updatesStatus?.optBoolean("auto_install_enabled", updatesStatus?.optBoolean("auto_update", false) == true) == true
                    val debVer = resolveDecoupledClientVersion(nativeReleases?.optJSONObject("deb")?.optString("version"), fallback = "—")
                    val apkVer = resolveDecoupledClientVersion(githubAndroidRelease?.latestVersion, nativeReleases?.optJSONObject("apk")?.optString("version"), BuildConfig.VERSION_NAME)

                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Text(I18nDictionary.t(ctx, "more.updates_github", "Actualizaciones del Ecosistema"), style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                            InfoMetricRow("Servidor Recursos", "v$curSrv${if (remoteSrv.isNotBlank()) " (GitHub v$remoteSrv)" else ""}")
                            InfoMetricRow("App Nativa Android (.apk)", "Instalada v${BuildConfig.VERSION_NAME} (Última v$apkVer)")
                            InfoMetricRow("App Nativa Ubuntu (.deb)", "v$debVer")

                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                Text("Auto-actualización del servidor", style = MaterialTheme.typography.bodySmall)
                                Switch(checked = autoEnabled, onCheckedChange = { chk ->
                                    scope.launch {
                                        val (r, c) = apiService.apiPostJson(activeUrl, "/api/system/auto-update", mapOf("enabled" to chk))
                                        onToast(formatApiError(r, c, "Auto-actualización ${if (chk) "activada" else "pausada"}"))
                                        val (st, _) = apiService.apiGetJson(activeUrl, "/api/version")
                                        updatesStatus = st
                                    }
                                })
                            }

                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                OutlinedButton(onClick = {
                                    scope.launch {
                                        val (st, _) = apiService.apiGetJson(activeUrl, "/api/version?refresh=1", timeoutMs = 10000L)
                                        if (st != null) updatesStatus = st
                                        onToast("Comprobación completada")
                                    }
                                }, modifier = Modifier.weight(1f)) { Text(I18nDictionary.t(ctx, "more.check_btn", "Comprobar"), fontSize = 11.sp) }
                                Button(
                                    enabled = hasSrvUpdate,
                                    onClick = {
                                        scope.launch {
                                            val (r, c) = apiService.apiPostJson(activeUrl, "/api/system/update", mapOf("force" to true), timeoutMs = 25000L)
                                            onToast(formatApiError(r, c, "Actualizando servidor..."))
                                        }
                                    },
                                    modifier = Modifier.weight(1f)
                                ) { Text(I18nDictionary.t(ctx, "more.update_now", "Actualizar servidor"), fontSize = 11.sp) }
                            }

                            githubAndroidRelease?.takeIf { it.updateAvailable }?.let { rel ->
                                Button(onClick = { onTriggerApkUpdate(rel) }, modifier = Modifier.fillMaxWidth()) {
                                    Text("Actualizar APK a v${rel.latestVersion}")
                                }
                            }
                            if (apkUpdateProgress != null) {
                                LinearProgressIndicator(progress = { (apkUpdateProgress / 100f).coerceIn(0f, 1f) }, modifier = Modifier.fillMaxWidth())
                            }
                            if (apkUpdateStatus.isNotBlank()) {
                                Text(apkUpdateStatus, style = MaterialTheme.typography.bodySmall)
                            }
                        }
                    }
                }

                "certs" -> {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                        Text(I18nDictionary.t(ctx, "more.devices_title", "Dispositivos Certificados (${devicesList.size})"), style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                        OutlinedButton(onClick = {
                            confirmReq = Triple(
                                "Revocar otros dispositivos",
                                "¿Cerrar y revocar todos los certificados excepto este dispositivo?",
                                {
                                    scope.launch {
                                        val (r, c) = apiService.apiPostJson(activeUrl, "/api/auth/revoke_all_others")
                                        onToast(formatApiError(r, c, "Certificados revocados"))
                                        reloadDevices()
                                    }
                                }
                            )
                        }) { Text("Revocar otros", fontSize = 11.sp) }
                    }

                    if (devicesList.isEmpty()) {
                        Text(I18nDictionary.t(ctx, "more.devices_empty", "Sin dispositivos certificados."), style = MaterialTheme.typography.bodySmall)
                    } else {
                        devicesList.forEach { d ->
                            val id = d.optString("id", "")
                            val nm = d.optString("name", d.optString("os_info", "Dispositivo"))
                            val osInfo = d.optString("os_info", "")
                            val ip = d.optString("local_ip", d.optString("last_external_ip", ""))
                            val isCurr = d.optBoolean("is_current", false)
                            val rootStr = if (d.optBoolean("root_access", false)) "Root (${d.optString("root_method", "su")})" else "Estándar"
                            val prov = d.optJSONObject("provenance")
                            val hwSrc = if (prov?.optString("hardware_source") == "native_os" || d.optBoolean("full_access", false)) "Nativa SO/DMI" else "Estimación navegador"
                            val verLan = d.optBoolean("verified_in_lan", false)
                            val verMaster = d.optBoolean("verified_by_master_key", false)
                            val verStr = when {
                                verLan -> "Verificado LAN"
                                verMaster -> "Clave maestra WAN"
                                else -> "Sin verificar LAN"
                            }
                            val mtlsEnabled = d.optBoolean("mtls_enabled", false)
                            val mtlsTag = if (mtlsEnabled) " · mTLS X.509" else ""
                            ElevatedCard(Modifier.fillMaxWidth()) {
                                Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                        Column(Modifier.weight(1f)) {
                                            Text(if (isCurr) "$nm (Actual)" else nm, fontWeight = FontWeight.Bold)
                                            Text("$osInfo · $ip · ${d.optString("connection_mode", "")} · $verStr · $hwSrc · $rootStr$mtlsTag", fontFamily = FontFamily.Monospace, fontSize = 10.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                        }
                                    }
                                    Row(
                                        modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                                        horizontalArrangement = Arrangement.spacedBy(6.dp)
                                    ) {
                                        FilledTonalButton(
                                            enabled = issuingMtlsId != id && id.isNotBlank(),
                                            onClick = {
                                                scope.launch {
                                                    issuingMtlsId = id
                                                    val (r, c) = apiService.apiPostJson(activeUrl, "/api/auth/mtls/issue", mapOf("id" to id), timeoutMs = 20000L)
                                                    issuingMtlsId = null
                                                    if (c in 200..299 && r != null && r.optBoolean("ok", false)) {
                                                        mtlsIssuedDialog = r
                                                        onToast(I18nDictionary.t(ctx, "devices.mtls_issued_ok", "Certificado .p12 emitido correctamente"))
                                                        reloadDevices()
                                                    } else {
                                                        onToast(formatApiError(r, c, "Error generando certificado .p12"))
                                                    }
                                                }
                                            },
                                            contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp)
                                        ) {
                                            Text(
                                                if (mtlsEnabled) I18nDictionary.t(ctx, "devices.mtls_rotate_btn", "Renovar .p12")
                                                else I18nDictionary.t(ctx, "devices.mtls_issue_btn", "Certificado .p12"),
                                                fontSize = 11.sp
                                            )
                                        }
                                        if (mtlsEnabled && id.isNotBlank()) {
                                            OutlinedButton(
                                                onClick = {
                                                    confirmReq = Triple(
                                                        "Revocar mTLS · $nm",
                                                        I18nDictionary.t(ctx, "devices.mtls_revoke_confirm", "¿Revocar el certificado mTLS (.p12) de este dispositivo?"),
                                                        {
                                                            scope.launch {
                                                                val (r, c) = apiService.apiPostJson(activeUrl, "/api/auth/mtls/revoke", mapOf("id" to id))
                                                                onToast(formatApiError(r, c, I18nDictionary.t(ctx, "devices.mtls_revoked_ok", "Certificado mTLS revocado")))
                                                                reloadDevices()
                                                            }
                                                        }
                                                    )
                                                },
                                                contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp)
                                            ) {
                                                Text(I18nDictionary.t(ctx, "devices.mtls_revoke_btn", "Revocar mTLS"), fontSize = 11.sp)
                                            }
                                        }
                                        TextButton(onClick = { renameId = id; renameText = nm }) { Text("Renombrar", fontSize = 11.sp) }
                                        if (!isCurr && id.isNotBlank()) {
                                            TextButton(onClick = {
                                                confirmReq = Triple("Revocar $nm", "¿Revocar el acceso de este dispositivo?", {
                                                    scope.launch {
                                                        val (r, c) = apiService.apiPostJson(activeUrl, "/api/auth/revoke", mapOf("id" to id))
                                                        onToast(formatApiError(r, c, "Dispositivo revocado"))
                                                        reloadDevices()
                                                    }
                                                })
                                            }) { Text("Revocar", color = MaterialTheme.colorScheme.error, fontSize = 11.sp) }
                                        }
                                    }
                                }
                            }
                        }
                    }

                    mtlsIssuedDialog?.let { m ->
                        val pwd = m.optString("import_password", "")
                        val devName = m.optString("device_name", "Recursos Cockpit")
                        val expAt = m.optString("expires_at", "")
                        val fp = m.optString("fingerprint", "")
                        val b64 = m.optString("p12_base64", "")
                        AlertDialog(
                            onDismissRequest = { mtlsIssuedDialog = null },
                            title = { Text(I18nDictionary.t(ctx, "devices.mtls_modal_title", "Certificado de cliente TLS (.p12)")) },
                            text = {
                                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                    Text(I18nDictionary.t(ctx, "devices.mtls_modal_desc", "Instala este archivo .p12 para iniciar sesión automáticamente sin mostrar la contraseña maestra."), style = MaterialTheme.typography.bodySmall)
                                    Text("${I18nDictionary.t(ctx, "devices.mtls_password_label", "Contraseña")}: $pwd", fontFamily = FontFamily.Monospace, fontWeight = FontWeight.Bold)
                                    if (expAt.isNotBlank()) {
                                        Text("${I18nDictionary.t(ctx, "devices.mtls_expires_label", "Válido hasta")}: $expAt", fontFamily = FontFamily.Monospace, fontSize = 11.sp)
                                    }
                                    if (fp.isNotBlank()) {
                                        Text("SHA-256: ${fp.take(24)}…", fontFamily = FontFamily.Monospace, fontSize = 10.sp)
                                    }
                                    OutlinedButton(onClick = {
                                        val cm = ctx.getSystemService(Context.CLIPBOARD_SERVICE) as? ClipboardManager
                                        cm?.setPrimaryClip(ClipData.newPlainText("mtls_pwd", pwd))
                                        onToast(I18nDictionary.t(ctx, "devices.mtls_copy_pwd", "Contraseña copiada"))
                                    }) {
                                        Text(I18nDictionary.t(ctx, "devices.mtls_copy_pwd", "Copiar contraseña"), fontSize = 12.sp)
                                    }
                                }
                            },
                            confirmButton = {
                                Button(onClick = {
                                    try {
                                        val p12Bytes = Base64.decode(b64, Base64.DEFAULT)
                                        val intent = KeyChain.createInstallIntent()
                                        intent.putExtra(KeyChain.EXTRA_PKCS12, p12Bytes)
                                        intent.putExtra(KeyChain.EXTRA_NAME, "Recursos Cockpit - $devName")
                                        ctx.startActivity(intent)
                                    } catch (e: Exception) {
                                        onToast(e.message ?: "Error lanzando instalador de certificado")
                                    }
                                }) {
                                    Text(I18nDictionary.t(ctx, "devices.mtls_install_android", "Instalar en Android"))
                                }
                            },
                            dismissButton = {
                                TextButton(onClick = { mtlsIssuedDialog = null }) {
                                    Text(I18nDictionary.t(ctx, "common.close", "Cerrar"))
                                }
                            }
                        )
                    }
                }

                "console" -> {
                    val entries = (logsRes?.optJSONArray("logs") ?: logsRes?.optJSONArray("entries")).toObjectList()
                    val failedUnits = logsRes?.optJSONArray("failed_units").toObjectList()
                    val aiHistory = logsRes?.optJSONArray("ai_fault_history").toObjectList()

                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        OutlinedButton(onClick = { scope.launch { reloadLogs() } }, modifier = Modifier.weight(1f)) {
                            Text("Actualizar", fontSize = 11.sp)
                        }
                        OutlinedButton(onClick = {
                            scope.launch {
                                val (r, c) = apiService.apiPostJson(activeUrl, "/api/system/logs/ack")
                                onToast(formatApiError(r, c, "Avisos marcados como leídos"))
                                reloadLogs()
                            }
                        }, modifier = Modifier.weight(1f)) {
                            Text("Marcar leídos", fontSize = 11.sp)
                        }
                        Button(
                            enabled = !aiConsoleBusy,
                            onClick = {
                                scope.launch {
                                    aiConsoleBusy = true
                                    aiConsoleError = null
                                    val faults = failedUnits.take(6).map { u ->
                                        mapOf("unit" to u.optString("unit", "systemd"), "message" to u.optString("description", u.optString("sub", "fault")))
                                    }
                                    val (r, c) = apiService.apiPostJson(activeUrl, "/api/system/logs/ai-simplify", mapOf("faults" to faults, "lang" to activeLocale.ifBlank { "es" }), timeoutMs = 20000L)
                                    aiConsoleBusy = false
                                    val errStr = r?.optString("error", "")?.trim().orEmpty()
                                    if (c != 200 || r == null || errStr.isNotBlank()) {
                                        val msg = errStr.ifBlank { formatApiError(r, c, "Error al ejecutar la simplificación por IA") }
                                        val gq = sanitizeGoogleErrorQuery(
                                            r?.optString("google_query", "")?.takeIf { it.isNotBlank() }
                                                ?: "linux systemd $msg"
                                        )
                                        aiConsoleError = msg to gq
                                        onToast(msg)
                                    } else {
                                        onToast("Análisis IA completado")
                                        reloadLogs()
                                    }
                                }
                            },
                            modifier = Modifier.weight(1f)
                        ) { Text(if (aiConsoleBusy) "..." else "IA Fallos", fontSize = 11.sp) }
                    }

                    aiConsoleError?.let { (errMsg, errQuery) ->
                        ElevatedCard(
                            Modifier.fillMaxWidth(),
                            colors = CardDefaults.elevatedCardColors(containerColor = MaterialTheme.colorScheme.errorContainer)
                        ) {
                            Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                Text(
                                    I18nDictionary.t(ctx, "more.ai_fault_error_title", "Error en la simplificación por IA"),
                                    style = MaterialTheme.typography.titleSmall,
                                    fontWeight = FontWeight.Bold,
                                    color = MaterialTheme.colorScheme.onErrorContainer
                                )
                                Text(errMsg, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onErrorContainer)
                                Text(
                                    "${I18nDictionary.t(ctx, "more.ai_fault_error_query_label", "Consulta sanitizada")}: $errQuery",
                                    fontFamily = FontFamily.Monospace,
                                    fontSize = 10.sp,
                                    color = MaterialTheme.colorScheme.onErrorContainer
                                )
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    Button(onClick = { openGoogleErrorSearch(ctx, errQuery, onToast) }) {
                                        Icon(Icons.Default.Search, contentDescription = null, modifier = Modifier.size(14.dp))
                                        Spacer(Modifier.width(4.dp))
                                        Text(I18nDictionary.t(ctx, "more.ai_fault_error_google_btn", "Buscar error en Google"), fontSize = 11.sp)
                                    }
                                    OutlinedButton(onClick = { aiConsoleError = null }) {
                                        Text(I18nDictionary.t(ctx, "common.close", "Cerrar"), fontSize = 11.sp)
                                    }
                                }
                            }
                        }
                    }

                    if (failedUnits.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Text("Unidades con fallo (${failedUnits.size})", style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.error)
                                failedUnits.take(10).forEach { u ->
                                    InfoMetricRow(u.optString("unit", "unit"), u.optString("sub", u.optString("active", "failed")))
                                }
                            }
                        }
                    }

                    if (aiHistory.isNotEmpty()) {
                        ElevatedCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                Text(I18nDictionary.t(ctx, "more.ai_fault_history_title", "Diagnósticos IA"), style = MaterialTheme.typography.titleSmall)
                                aiHistory.take(6).forEach { it ->
                                    Text("[${it.optString("danger_level", "medium").uppercase()}] ${it.optString("title", it.optString("unit", ""))}", fontWeight = FontWeight.Bold, fontSize = 12.sp)
                                    Text("${it.optString("summary", "")} → ${it.optString("solution", "")}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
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
                        }
                    }

                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                            Text("Registros recientes (${entries.size})", style = MaterialTheme.typography.titleSmall)
                            if (entries.isEmpty()) {
                                Text(I18nDictionary.t(ctx, "more.no_logs_clean", "Sin errores recientes."), style = MaterialTheme.typography.bodySmall)
                            } else {
                                entries.take(35).forEach { e ->
                                    Text(
                                        "${formatShortTs(e.opt("timestamp") ?: e.opt("ts"))} [${e.optString("unit", e.optString("source", "sys"))}] ${e.optString("message", e.optString("msg", ""))}",
                                        fontFamily = FontFamily.Monospace,
                                        fontSize = 10.sp
                                    )
                                }
                            }
                        }
                    }
                }

                "native-logs" -> {
                    val nlEntries = nativeLogsRes?.optJSONArray("entries").toObjectList()
                    val nlCountsPlat = nativeLogsRes?.optJSONObject("counts_by_platform")
                    val nlCountsLvl = nativeLogsRes?.optJSONObject("counts_by_level")
                    val nlDevices = nativeLogsRes?.optJSONArray("devices").toObjectList()
                    val retDays = nativeLogsRes?.optInt("retention_days", 7) ?: 7
                    val totalRet = nativeLogsRes?.optInt("total_retained", 0) ?: 0

                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text(
                                I18nDictionary.t(ctx, "native_logs.title", "Logs de Aplicaciones Nativas"),
                                style = MaterialTheme.typography.titleSmall,
                                fontWeight = FontWeight.Bold
                            )
                            Text(
                                "${I18nDictionary.t(ctx, "native_logs.retention_badge", "Retención {days}d · SQLite", mapOf("days" to retDays))} · " +
                                    "${I18nDictionary.t(ctx, "native_logs.entries_count", "{count} entradas", mapOf("count" to totalRet))} · " +
                                    "${I18nDictionary.t(ctx, "native_logs.devices_count", "{count} dispositivos", mapOf("count" to nlDevices.size))}",
                                fontFamily = FontFamily.Monospace,
                                fontSize = 11.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                            Text(
                                "Ubuntu ${nlCountsPlat?.optInt("ubuntu", 0) ?: 0} · Android ${nlCountsPlat?.optInt("android", 0) ?: 0} · TV ${nlCountsPlat?.optInt("android_tv", 0) ?: 0} · Errors ${nlCountsLvl?.optInt("ERROR", 0) ?: 0}",
                                fontFamily = FontFamily.Monospace,
                                fontSize = 11.sp,
                                color = MaterialTheme.colorScheme.primary
                            )
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                Button(
                                    enabled = !uploadingNativeLogs && activeUrl.isNotBlank(),
                                    onClick = {
                                        scope.launch {
                                            uploadingNativeLogs = true
                                            val (okUp, cnt) = NativeLogUploader.flushNow(ctx, apiService, activeUrl, includeRecent = true)
                                            uploadingNativeLogs = false
                                            onToast(
                                                if (okUp) {
                                                    if (cnt > 0) I18nDictionary.t(ctx, "native_logs.uploaded_ok", "{count} registros subidos al servidor", mapOf("count" to cnt))
                                                    else I18nDictionary.t(ctx, "native_logs.uploaded_empty", "Sin registros nuevos pendientes de subir")
                                                } else I18nDictionary.t(ctx, "native_logs.load_error", "Error subiendo logs")
                                            )
                                            reloadNativeLogs()
                                        }
                                    },
                                    modifier = Modifier.weight(1.3f)
                                ) {
                                    Text(
                                        if (uploadingNativeLogs) I18nDictionary.t(ctx, "native_logs.uploading", "Subiendo...")
                                        else I18nDictionary.t(ctx, "native_logs.upload_now_btn", "Subir logs"),
                                        fontSize = 11.sp
                                    )
                                }
                                OutlinedButton(
                                    onClick = { scope.launch { reloadNativeLogs() } },
                                    modifier = Modifier.weight(0.9f)
                                ) {
                                    Text(I18nDictionary.t(ctx, "console.refresh_btn", "Actualizar"), fontSize = 11.sp)
                                }
                                OutlinedButton(
                                    enabled = totalRet > 0,
                                    onClick = {
                                        confirmReq = Triple(
                                            I18nDictionary.t(ctx, "native_logs.clear_confirm_title", "¿Eliminar los logs de apps nativas?"),
                                            I18nDictionary.t(ctx, "native_logs.clear_confirm_desc", "Se borrarán permanentemente los registros del filtro actual."),
                                            {
                                                scope.launch {
                                                    val qPart = if (nlogPlatform != "all") "?platform=$nlogPlatform" else ""
                                                    val (r, c) = apiService.apiDeleteJson(activeUrl, "/api/native-logs$qPart")
                                                    val delCnt = r?.optInt("deleted", 0) ?: 0
                                                    onToast(
                                                        if (c in 200..299 && r?.optBoolean("ok", true) != false) {
                                                            I18nDictionary.t(ctx, "native_logs.cleared_ok", "{count} registros eliminados", mapOf("count" to delCnt))
                                                        } else {
                                                            formatApiError(r, c, "Error")
                                                        }
                                                    )
                                                    reloadNativeLogs()
                                                }
                                            }
                                        )
                                    },
                                    modifier = Modifier.weight(0.9f)
                                ) {
                                    Text(I18nDictionary.t(ctx, "native_logs.clear_btn", "Limpiar"), color = MaterialTheme.colorScheme.error, fontSize = 11.sp)
                                }
                            }
                        }
                    }

                    Row(
                        modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        listOf(
                            "all" to I18nDictionary.t(ctx, "native_logs.platform_all", "Todas"),
                            "ubuntu" to I18nDictionary.t(ctx, "native_logs.platform_ubuntu", "Ubuntu"),
                            "android" to I18nDictionary.t(ctx, "native_logs.platform_android", "Android"),
                            "android_tv" to I18nDictionary.t(ctx, "native_logs.platform_android_tv", "Android TV")
                        ).forEach { (pid, lbl) ->
                            FilterChip(selected = nlogPlatform == pid, onClick = { nlogPlatform = pid }, label = { Text(lbl, fontSize = 11.sp) })
                        }
                    }

                    Row(
                        modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        listOf("1h", "6h", "24h", "7d").forEach { w ->
                            FilterChip(selected = nlogWindow == w, onClick = { nlogWindow = w }, label = { Text(w, fontSize = 11.sp) })
                        }
                        listOf("ALL", "DEBUG", "INFO", "WARN", "ERROR").forEach { lv ->
                            FilterChip(selected = nlogLevel == lv, onClick = { nlogLevel = lv }, label = { Text(lv, fontSize = 11.sp) })
                        }
                    }

                    OutlinedTextField(
                        value = nlogQuery,
                        onValueChange = { nlogQuery = it },
                        placeholder = { Text(I18nDictionary.t(ctx, "native_logs.search_placeholder", "Filtrar logs de apps...")) },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )

                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            if (nlEntries.isEmpty()) {
                                Text(
                                    I18nDictionary.t(ctx, "native_logs.empty", "Todavía no se han recibido logs de aplicaciones nativas."),
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            } else {
                                nlEntries.takeLast(80).reversed().forEach { e ->
                                    val pTag = when (e.optString("platform", "").lowercase(Locale.ROOT)) {
                                        "android_tv" -> "TV"
                                        "android" -> "AND"
                                        else -> "UBU"
                                    }
                                    val lvlStr = e.optString("level", "INFO")
                                    val devStr = e.optString("device_name", "").ifBlank { e.optString("device_id", "app") }
                                    val verStr = e.optString("app_version", "").let { if (it.isNotBlank()) " v$it" else "" }
                                    Text(
                                        "${e.optString("time_str", "")} [$pTag][$lvlStr] $devStr$verStr [${e.optString("tag", "app")}] ${e.optString("message", "")}",
                                        fontFamily = FontFamily.Monospace,
                                        fontSize = 10.sp,
                                        color = if (lvlStr == "ERROR") MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurface
                                    )
                                }
                            }
                        }
                    }
                }

                "manual" -> {
                    OutlinedTextField(
                        value = manualSearch,
                        onValueChange = { manualSearch = it },
                        placeholder = { Text("Buscar en el manual offline...") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )
                    val dexContractMsg = I18nDictionary.t(
                        ctx,
                        "native_android.dex_locked_notice",
                        "Esperando dispositivo para conectarse en su versión nativa"
                    )
                    val chapters = listOf(
                        "1. Arquitectura 100% Nativa" to "Construida con Jetpack Compose y Material You sin WebView. Gráficas dual-axis, procesos apilados 24h y mapa GeoIP se dibujan nativamente en Canvas GPU.",
                        "2. Seguridad Zero-Trust y LAN/WAN" to "Detección automática en red local + dominio WAN, cifrado en Android KeyStore y certificación por contraseña maestra.",
                        "3. Monitorización de Hardware" to "CPU con sensores térmicos clicables, RAM/ZRAM, GPU multigráfica y almacenamiento con deduplicación por pool e historial individual en SQLite.",
                        "4. Red, Speedtest, GeoIP y Fail2ban" to "Test WAN y Red Local directa, análisis GeoIP con IA, bloqueos Fail2ban con selector de jail, DuckDNS, Pi-hole, WoL/Apagado y SSH Router.",
                        "5. Programas, Multimedia y Telegram" to "Control confirmado de Docker y Systemd, catálogo Emby, descargas Torrent y administración completa del Bot de Telegram.",
                        "6. Android TV y Control D-Pad" to "Raíl lateral automático en pantallas grandes y TV, anillos de enfoque D-Pad, botón Atrás inteligente y navegación en mapa por cruceta.",
                        "7. Modo DeX / Proyección USB" to dexContractMsg
                    ).filter { (t, b) ->
                        val qm = manualSearch.trim().lowercase()
                        qm.isEmpty() || t.lowercase().contains(qm) || b.lowercase().contains(qm)
                    }
                    chapters.forEachIndexed { idx, (title, body) ->
                        val open = expandedManualIdx == idx
                        ElevatedCard(onClick = { expandedManualIdx = if (open) null else idx }, modifier = Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp)) {
                                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                    Text(title, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f))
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

                "credentials" -> {
                    if (showUnlockDialog) {
                        AlertDialog(
                            onDismissRequest = { showUnlockDialog = false },
                            title = { Text(I18nDictionary.t(ctx, "creds.unlock_modal_title", "Desbloquear edición")) },
                            text = {
                                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                    Text(I18nDictionary.t(ctx, "creds.unlock_modal_desc", "Introduce la contraseña maestra."), style = MaterialTheme.typography.bodySmall)
                                    OutlinedTextField(
                                        value = unlockMasterKey,
                                        onValueChange = { unlockMasterKey = it },
                                        label = { Text(I18nDictionary.t(ctx, "creds.unlock_master_key_label", "Contraseña maestra")) },
                                        singleLine = true,
                                        visualTransformation = PasswordVisualTransformation(),
                                        modifier = Modifier.fillMaxWidth()
                                    )
                                }
                            },
                            confirmButton = {
                                Button(onClick = {
                                    val mk = unlockMasterKey
                                    scope.launch {
                                        credsBusy = true
                                        val (r, c) = apiService.apiPostJson(activeUrl, "/api/settings/credentials/lock", mapOf("action" to "unlock", "master_key" to mk))
                                        credsBusy = false
                                        if (c == 200 && r != null) {
                                            applyCredsStatus(r)
                                            unlockMasterKey = ""
                                            showUnlockDialog = false
                                            onToast(I18nDictionary.t(ctx, "creds.unlocked_toast", "Edición desbloqueada"))
                                        } else {
                                            onToast(formatApiError(r, c, "Contraseña maestra incorrecta"))
                                        }
                                    }
                                }) { Text(I18nDictionary.t(ctx, "creds.unlock_confirm_btn", "Desbloquear")) }
                            },
                            dismissButton = {
                                TextButton(onClick = { showUnlockDialog = false }) { Text(I18nDictionary.t(ctx, "common.cancel", "Cancelar")) }
                            }
                        )
                    }

                    if (showLockConfirmDialog) {
                        AlertDialog(
                            onDismissRequest = { showLockConfirmDialog = false },
                            title = { Text(I18nDictionary.t(ctx, "creds.lock_confirm_title", "Confirmar bloqueo de edición")) },
                            text = {
                                Text(
                                    I18nDictionary.t(ctx, "creds.lock_confirm_desc", "Al bloquear la edición, las credenciales y endpoints quedarán protegidos contra cambios accidentales hasta volver a desbloquear con la contraseña maestra."),
                                    style = MaterialTheme.typography.bodySmall
                                )
                            },
                            confirmButton = {
                                Button(
                                    enabled = !credsBusy,
                                    onClick = {
                                        scope.launch {
                                            credsBusy = true
                                            val (r, c) = apiService.apiPostJson(activeUrl, "/api/settings/credentials/lock", mapOf("action" to "lock"))
                                            credsBusy = false
                                            showLockConfirmDialog = false
                                            if (c == 200 && r != null) applyCredsStatus(r)
                                            onToast(formatApiError(r, c, I18nDictionary.t(ctx, "creds.locked_toast", "Edición bloqueada")))
                                        }
                                    }
                                ) { Text(I18nDictionary.t(ctx, "creds.lock_confirm_btn", "Confirmar bloqueo")) }
                            },
                            dismissButton = {
                                TextButton(onClick = { showLockConfirmDialog = false }) {
                                    Text(I18nDictionary.t(ctx, "common.cancel", "Cancelar"))
                                }
                            }
                        )
                    }

                    // Bloqueo de edición
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                Text(
                                    I18nDictionary.t(ctx, "creds.title", "Credenciales del sistema"),
                                    style = MaterialTheme.typography.titleMedium,
                                    fontWeight = FontWeight.Bold
                                )
                                Icon(if (credsEditLocked) Icons.Default.Lock else Icons.Default.LockOpen, contentDescription = null)
                            }
                            Text(
                                if (credsEditLocked) I18nDictionary.t(ctx, "creds.lock_banner_locked_title", "Edición bloqueada")
                                else I18nDictionary.t(ctx, "creds.lock_banner_unlocked_title", "Edición desbloqueada"),
                                style = MaterialTheme.typography.bodySmall,
                                color = if (credsEditLocked) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.primary
                            )
                            Text(
                                I18nDictionary.t(ctx, "creds.sources_exclusive_notice", "Datos centralizados exclusivamente en Router Asus y Pi-hole"),
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                if (credsEditLocked) {
                                    Button(enabled = !credsBusy, onClick = { unlockMasterKey = ""; showUnlockDialog = true }) {
                                        Text(I18nDictionary.t(ctx, "creds.btn_unlock", "Desbloquear edición"), fontSize = 11.sp)
                                    }
                                } else {
                                    OutlinedButton(enabled = !credsBusy, onClick = { showLockConfirmDialog = true }) {
                                        Text(I18nDictionary.t(ctx, "creds.btn_lock", "Bloquear edición"), fontSize = 11.sp)
                                    }
                                }
                                OutlinedButton(onClick = { scope.launch { reloadCredentials() } }) {
                                    Text(I18nDictionary.t(ctx, "network.refresh", "Actualizar"), fontSize = 11.sp)
                                }
                            }
                        }
                    }

                    // Router Asus SSH
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            val rOnline = credsJson?.optJSONObject("router")?.optBoolean("online", false) == true
                            Text("${I18nDictionary.t(ctx, "creds.section_router_title", "Router Asus (SSH)")} · ${if (rOnline) "OK" else "Off"}", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                            OutlinedTextField(value = cRouterIp, onValueChange = { cRouterIp = it }, enabled = !credsEditLocked, label = { Text(I18nDictionary.t(ctx, "creds.router_ip", "IP LAN del router")) }, singleLine = true, modifier = Modifier.fillMaxWidth())
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                OutlinedTextField(value = cRouterPort, onValueChange = { cRouterPort = it }, enabled = !credsEditLocked, label = { Text(I18nDictionary.t(ctx, "creds.router_port", "Puerto")) }, singleLine = true, modifier = Modifier.weight(1f))
                                OutlinedTextField(value = cRouterUser, onValueChange = { cRouterUser = it }, enabled = !credsEditLocked, label = { Text(I18nDictionary.t(ctx, "creds.router_user", "Usuario")) }, singleLine = true, modifier = Modifier.weight(1.5f))
                            }
                            OutlinedTextField(value = cRouterPass, onValueChange = { cRouterPass = it }, enabled = !credsEditLocked, label = { Text(I18nDictionary.t(ctx, "creds.router_pass", "Contraseña SSH")) }, singleLine = true, visualTransformation = PasswordVisualTransformation(), modifier = Modifier.fillMaxWidth())
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                OutlinedButton(enabled = !credsBusy, onClick = {
                                    scope.launch {
                                        credsBusy = true
                                        val payload = mapOf("action" to "test_router", "router" to mapOf("router_ip" to cRouterIp.trim(), "router_port" to (cRouterPort.toIntOrNull() ?: 22), "router_user" to cRouterUser.trim(), "router_pass" to cRouterPass))
                                        val (r, c) = apiService.apiPostJson(activeUrl, "/api/settings/credentials", payload, timeoutMs = 15000L)
                                        credsBusy = false
                                        onToast(formatApiError(r, c, "SSH OK"))
                                    }
                                }, modifier = Modifier.weight(1f)) { Text(I18nDictionary.t(ctx, "creds.btn_test", "Probar"), fontSize = 11.sp) }
                                Button(enabled = !credsEditLocked && !credsBusy, onClick = {
                                    scope.launch {
                                        credsBusy = true
                                        val payload = mapOf("action" to "save", "router" to mapOf("router_ip" to cRouterIp.trim(), "router_port" to (cRouterPort.toIntOrNull() ?: 22), "router_user" to cRouterUser.trim(), "router_pass" to cRouterPass))
                                        val (r, c) = apiService.apiPostJson(activeUrl, "/api/settings/credentials", payload)
                                        credsBusy = false
                                        if (c == 200 && r != null) { applyCredsStatus(r); cRouterPass = "" }
                                        onToast(formatApiError(r, c, I18nDictionary.t(ctx, "creds.saved_toast", "Guardado")))
                                    }
                                }, modifier = Modifier.weight(1f)) { Text(I18nDictionary.t(ctx, "creds.btn_save", "Guardar"), fontSize = 11.sp) }
                            }
                        }
                    }

                    // Pi-hole
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            val pOnline = credsJson?.optJSONObject("pihole")?.optBoolean("online", false) == true
                            Text("${I18nDictionary.t(ctx, "creds.section_pihole_title", "Pi-hole")} · ${if (pOnline) "OK" else "Off"}", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                listOf("local_db" to "SQLite", "remote_api" to "API v6", "hybrid" to "Híbrido").forEach { (mId, lbl) ->
                                    FilterChip(selected = cPhMode == mId, enabled = !credsEditLocked, onClick = { cPhMode = mId }, label = { Text(lbl, fontSize = 11.sp) })
                                }
                            }
                            OutlinedTextField(value = cPhDb, onValueChange = { cPhDb = it }, enabled = !credsEditLocked, label = { Text(I18nDictionary.t(ctx, "creds.pihole_db_path", "Ruta pihole-FTL.db")) }, singleLine = true, modifier = Modifier.fillMaxWidth())
                            OutlinedTextField(value = cPhUrl, onValueChange = { cPhUrl = it }, enabled = !credsEditLocked, label = { Text(I18nDictionary.t(ctx, "creds.pihole_url", "URL Pi-hole")) }, singleLine = true, modifier = Modifier.fillMaxWidth())
                            OutlinedTextField(value = cPhPass, onValueChange = { cPhPass = it }, enabled = !credsEditLocked, label = { Text(I18nDictionary.t(ctx, "creds.pihole_password", "Contraseña API")) }, singleLine = true, visualTransformation = PasswordVisualTransformation(), modifier = Modifier.fillMaxWidth())
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                OutlinedButton(enabled = !credsBusy, onClick = {
                                    scope.launch {
                                        credsBusy = true
                                        val payload = mapOf("action" to "test_pihole", "pihole" to mapOf("mode" to cPhMode, "db_path" to cPhDb.trim(), "url" to cPhUrl.trim(), "password" to cPhPass))
                                        val (r, c) = apiService.apiPostJson(activeUrl, "/api/settings/credentials", payload, timeoutMs = 12000L)
                                        credsBusy = false
                                        onToast(formatApiError(r, c, "Pi-hole OK"))
                                    }
                                }, modifier = Modifier.weight(1f)) { Text(I18nDictionary.t(ctx, "creds.btn_test", "Probar"), fontSize = 11.sp) }
                                Button(enabled = !credsEditLocked && !credsBusy, onClick = {
                                    scope.launch {
                                        credsBusy = true
                                        val payload = mapOf("action" to "save", "pihole" to mapOf("mode" to cPhMode, "db_path" to cPhDb.trim(), "url" to cPhUrl.trim(), "password" to cPhPass))
                                        val (r, c) = apiService.apiPostJson(activeUrl, "/api/settings/credentials", payload)
                                        credsBusy = false
                                        if (c == 200 && r != null) { applyCredsStatus(r); cPhPass = "" }
                                        onToast(formatApiError(r, c, I18nDictionary.t(ctx, "creds.saved_toast", "Guardado")))
                                    }
                                }, modifier = Modifier.weight(1f)) { Text(I18nDictionary.t(ctx, "creds.btn_save", "Guardar"), fontSize = 11.sp) }
                            }
                        }
                    }

                    // Servicios e IA
                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text(I18nDictionary.t(ctx, "creds.section_services_title", "Servicios e IA"), style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                            OutlinedTextField(value = cGeminiKey, onValueChange = { cGeminiKey = it }, enabled = !credsEditLocked, label = { Text(I18nDictionary.t(ctx, "creds.gemini_api_key", "Gemini API Key")) }, singleLine = true, visualTransformation = PasswordVisualTransformation(), modifier = Modifier.fillMaxWidth())
                            OutlinedTextField(value = cImmichUrl, onValueChange = { cImmichUrl = it }, enabled = !credsEditLocked, label = { Text(I18nDictionary.t(ctx, "creds.immich_url", "URL Immich")) }, singleLine = true, modifier = Modifier.fillMaxWidth())
                            OutlinedTextField(value = cImmichKey, onValueChange = { cImmichKey = it }, enabled = !credsEditLocked, label = { Text(I18nDictionary.t(ctx, "creds.immich_api_key", "Immich API Key")) }, singleLine = true, visualTransformation = PasswordVisualTransformation(), modifier = Modifier.fillMaxWidth())
                            OutlinedTextField(value = cDuckDom, onValueChange = { cDuckDom = it }, enabled = !credsEditLocked, label = { Text(I18nDictionary.t(ctx, "creds.duckdns_domain", "Dominio DuckDNS")) }, singleLine = true, modifier = Modifier.fillMaxWidth())
                            OutlinedTextField(value = cDuckTok, onValueChange = { cDuckTok = it }, enabled = !credsEditLocked, label = { Text(I18nDictionary.t(ctx, "creds.duckdns_token", "Token DuckDNS")) }, singleLine = true, visualTransformation = PasswordVisualTransformation(), modifier = Modifier.fillMaxWidth())
                            OutlinedTextField(value = cTgTok, onValueChange = { cTgTok = it }, enabled = !credsEditLocked, label = { Text(I18nDictionary.t(ctx, "creds.telegram_bot_token", "Token Telegram")) }, singleLine = true, visualTransformation = PasswordVisualTransformation(), modifier = Modifier.fillMaxWidth())
                            Button(enabled = !credsEditLocked && !credsBusy, onClick = {
                                scope.launch {
                                    credsBusy = true
                                    val payload = mapOf(
                                        "action" to "save",
                                        "services" to mapOf(
                                            "gemini_api_key" to cGeminiKey.trim(),
                                            "immich_url" to cImmichUrl.trim(),
                                            "immich_api_key" to cImmichKey.trim(),
                                            "duckdns_domain" to cDuckDom.trim(),
                                            "duckdns_token" to cDuckTok.trim(),
                                            "telegram_bot_token" to cTgTok.trim()
                                        )
                                    )
                                    val (r, c) = apiService.apiPostJson(activeUrl, "/api/settings/credentials", payload)
                                    credsBusy = false
                                    if (c == 200 && r != null) {
                                        applyCredsStatus(r)
                                        cGeminiKey = ""; cImmichKey = ""; cDuckTok = ""; cTgTok = ""
                                    }
                                    onToast(formatApiError(r, c, I18nDictionary.t(ctx, "creds.saved_toast", "Guardado")))
                                }
                            }, modifier = Modifier.fillMaxWidth()) { Text(I18nDictionary.t(ctx, "creds.btn_save", "Guardar")) }
                        }
                    }
                }

                "prefs" -> {
                    val designLang = remember(ctx) { com.cminewar.recursoscockpit.theme.DesignSystemDetector.detect(ctx) }
                    val isDex = remember(ctx) { com.cminewar.recursoscockpit.theme.DesignSystemDetector.isSamsungDex(ctx) }
                    val curPref = uiThemePref.ifBlank { securePreferences.uiTheme }.ifBlank { "system" }

                    ElevatedCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                            Text(
                                I18nDictionary.t(ctx, "more.themes.color_mode", "Apariencia"),
                                style = MaterialTheme.typography.titleMedium,
                                fontWeight = FontWeight.Bold
                            )
                            Text(
                                "${designLang.displayName}${if (isDex) " · Samsung DeX" else ""} · Idioma automático del sistema",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                listOf(
                                    "system" to I18nDictionary.t(ctx, "themes.mode_system", "Sistema"),
                                    "light" to I18nDictionary.t(ctx, "more.theme_light", "Claro"),
                                    "dark" to I18nDictionary.t(ctx, "more.theme_dark", "Oscuro")
                                ).forEach { (id, lbl) ->
                                    FilterChip(
                                        selected = curPref == id,
                                        onClick = { onThemeChanged(id) },
                                        label = { Text(lbl) }
                                    )
                                }
                            }

                            HorizontalDivider()

                            Text(
                                "${I18nDictionary.t(ctx, "more.subtabs.dex", "Modo DeX / Pantalla USB")}: ${I18nDictionary.t(ctx, "native_android.dex_locked_notice", "Esperando dispositivo para conectarse en su versión nativa")}",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )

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
