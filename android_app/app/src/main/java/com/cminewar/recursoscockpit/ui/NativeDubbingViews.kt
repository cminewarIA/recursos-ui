package com.cminewar.recursoscockpit.ui

import android.content.Intent
import android.graphics.Matrix
import android.graphics.SurfaceTexture
import android.media.MediaPlayer
import android.net.Uri
import android.view.Surface
import android.view.TextureView
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.OpenInNew
import androidx.compose.material.icons.automirrored.filled.VolumeOff
import androidx.compose.material.icons.automirrored.filled.VolumeUp
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.core.content.FileProvider
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.repeatOnLifecycle
import com.cminewar.recursoscockpit.data.ApiService
import com.cminewar.recursoscockpit.i18n.I18nDictionary
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import org.json.JSONObject
import java.io.File
import java.util.Locale

private data class DubbingSegmentDraft(
    val uid: Int,
    val startText: String,
    val endText: String,
    val textOrig: String,
    val textEs: String
)

private fun fmtDubDuration(secRaw: Double?): String {
    val sec = secRaw ?: 0.0
    if (!sec.isFinite() || sec <= 0.0) return "—"
    val total = sec.toLong()
    val d = total / 86400L
    val h = (total % 86400L) / 3600L
    val m = (total % 3600L) / 60L
    val s = total % 60L
    return when {
        d > 0L -> "${d}d ${h}h"
        h > 0L -> "${h}h ${m}m ${s}s"
        m > 0L -> "${m}m ${s}s"
        else -> "${s}s"
    }
}

private fun fmtDubMemMb(mbRaw: Double?): String {
    val mb = mbRaw ?: 0.0
    if (!mb.isFinite() || mb <= 0.0) return "0 MB"
    return if (mb >= 1024.0) String.format(Locale.ROOT, "%.1f GB", mb / 1024.0)
    else "${kotlin.math.round(mb).toInt()} MB"
}

@Composable
private fun dubProgressColor(pct: Double): Color {
    return when {
        pct >= 90.0 -> MaterialTheme.colorScheme.error
        pct >= 70.0 -> MaterialTheme.colorScheme.tertiary
        else -> MaterialTheme.colorScheme.primary
    }
}

@Composable
internal fun NativeDubbingSection(
    apiService: ApiService,
    activeUrl: String,
    summaryFallback: JSONObject?,
    isDark: Boolean,
    onToast: (String) -> Unit
) {
    val ctx = LocalContext.current
    val lifecycleOwner = LocalLifecycleOwner.current
    val scope = rememberCoroutineScope()

    var statusFilter by remember { mutableStateOf("DUBBED") }
    var searchQuery by remember { mutableStateOf("") }
    var debouncedSearch by remember { mutableStateOf("") }
    var statusPayload by remember(activeUrl) { mutableStateOf<JSONObject?>(null) }
    var loadingStatus by remember(activeUrl) { mutableStateOf(false) }
    var busyAction by remember { mutableStateOf(false) }
    var confirmStopOpen by remember { mutableStateOf(false) }
    var showTechnical by remember { mutableStateOf(false) }
    var prevBatchRunning by remember { mutableStateOf(false) }
    var activeModalVideo by remember { mutableStateOf<JSONObject?>(null) }

    LaunchedEffect(searchQuery) {
        delay(350L)
        debouncedSearch = searchQuery.trim()
    }

    suspend fun reloadStatus(silent: Boolean = false) {
        if (activeUrl.isBlank()) return
        if (!silent) loadingStatus = true
        val qs = buildString {
            append("/api/dubbing/status?status=").append(Uri.encode(statusFilter))
            append("&q=").append(Uri.encode(debouncedSearch))
            append("&limit=80&offset=0")
        }
        val (res, code) = apiService.apiGetJson(activeUrl, qs, timeoutMs = 12_000L)
        if (code == 200 && res != null && res.optBoolean("ok", false)) {
            statusPayload = res
        }
        if (!silent) loadingStatus = false
    }

    LaunchedEffect(activeUrl, statusFilter, debouncedSearch) {
        reloadStatus(silent = false)
    }

    val summary = statusPayload?.optJSONObject("summary") ?: summaryFallback
    val installed = summary?.optBoolean("installed", false) == true
    val svcActive = summary?.optBoolean("service_active", false) == true
    val batchNow = summary?.optBoolean("batch_running", false) == true
    val batchMode = summary?.optString("batch_mode", "") ?: ""
    val ollamaOnline = summary?.optBoolean("ollama_online", false) == true
    val spObj = summary?.optJSONObject("scan_progress")
    val ruObj = summary?.optJSONObject("resource_usage")

    LaunchedEffect(prevBatchRunning, batchNow) {
        if (prevBatchRunning && !batchNow) {
            reloadStatus(silent = true)
        }
        prevBatchRunning = batchNow
    }

    LaunchedEffect(activeUrl, installed, svcActive, batchNow) {
        if (!installed || (!svcActive && !batchNow) || activeUrl.isBlank()) return@LaunchedEffect
        lifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
            while (true) {
                delay(5000L)
                reloadStatus(silent = true)
            }
        }
    }

    suspend fun runDubAction(payload: Map<String, Any?>): Boolean {
        if (activeUrl.isBlank()) return false
        busyAction = true
        return try {
            val (r, code) = apiService.apiPostJson(activeUrl, "/api/dubbing/action", payload, timeoutMs = 30_000L)
            onToast(
                formatApiError(
                    r,
                    code,
                    r?.optString("message")?.ifBlank { null }
                        ?: I18nDictionary.t(ctx, "apps.videoface.action_ok", "Acción completada")
                )
            )
            if (code in 200..299) {
                reloadStatus(silent = true)
                true
            } else {
                false
            }
        } finally {
            busyAction = false
        }
    }

    val videosList = remember(statusPayload) {
        val arr = statusPayload?.optJSONArray("videos")
        buildList {
            if (arr != null) {
                for (i in 0 until arr.length()) {
                    arr.optJSONObject(i)?.let { add(it) }
                }
            }
        }
    }
    val logsList = remember(statusPayload) {
        val arr = statusPayload?.optJSONArray("logs")
        buildList {
            if (arr != null) {
                for (i in 0 until arr.length()) {
                    val s = arr.optString(i, "")
                    if (s.isNotBlank()) add(s)
                }
            }
        }
    }
    val eventsList = remember(statusPayload) {
        val arr = statusPayload?.optJSONArray("events")
        buildList {
            if (arr != null) {
                for (i in 0 until arr.length()) {
                    arr.optJSONObject(i)?.let { add(it) }
                }
            }
        }
    }

    if (confirmStopOpen) {
        AlertDialog(
            onDismissRequest = { confirmStopOpen = false },
            title = { Text(I18nDictionary.t(ctx, "apps.dubbing.btn_stop", "Detener doblaje")) },
            text = { Text(I18nDictionary.t(ctx, "apps.dubbing.subtitle", "Traducción automática de audio en vídeos a español con subtítulos y clonación de voz")) },
            confirmButton = {
                Button(
                    onClick = {
                        confirmStopOpen = false
                        scope.launch { runDubAction(mapOf("action" to "stop")) }
                    },
                    colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.error)
                ) {
                    Text(I18nDictionary.t(ctx, "apps.dubbing.btn_stop", "Detener doblaje"))
                }
            },
            dismissButton = {
                TextButton(onClick = { confirmStopOpen = false }) {
                    Text(I18nDictionary.t(ctx, "common.cancel", "Cancelar"))
                }
            }
        )
    }

    activeModalVideo?.let { modalVid ->
        VideoDubbingEditorDialog(
            apiService = apiService,
            activeUrl = activeUrl,
            videoItem = modalVid,
            isDark = isDark,
            onDismiss = { activeModalVideo = null },
            onUpdated = {
                scope.launch { reloadStatus(silent = true) }
            },
            onToast = onToast
        )
    }

    ElevatedCard(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column(Modifier.weight(1f)) {
                    Text(
                        I18nDictionary.t(ctx, "apps.dubbing.title", "Doblaje IA de Vídeos (ImmichDubbing)"),
                        style = MaterialTheme.typography.titleSmall,
                        fontWeight = FontWeight.Bold
                    )
                    val whisperModel = summary?.optString("whisper_model", "base") ?: "base"
                    val ollamaModel = summary?.optString("ollama_model", "qwen2.5:3b") ?: "qwen2.5:3b"
                    Text(
                        "Whisper ($whisperModel) + $ollamaModel + XTTS-v2",
                        fontSize = 11.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
                IconButton(
                    enabled = !loadingStatus,
                    onClick = { scope.launch { reloadStatus(silent = false) } }
                ) {
                    Icon(Icons.Filled.Refresh, contentDescription = I18nDictionary.t(ctx, "apps.dubbing.btn_refresh", "Actualizar"))
                }
            }

            if (summary != null && !installed) {
                Text(
                    I18nDictionary.t(ctx, "apps.dubbing.not_installed", "ImmichDubbing no está instalado en este servidor"),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.error
                )
            } else {
                // Badges de estado servicio + Ollama
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .horizontalScroll(rememberScrollState()),
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    val stateTxt = when {
                        batchNow && batchMode == "redub" -> I18nDictionary.t(ctx, "apps.dubbing.status_redubbing", "Re-doblando IA…")
                        batchNow -> I18nDictionary.t(ctx, "apps.dubbing.status_batch", "Doblado por lote")
                        svcActive -> I18nDictionary.t(ctx, "apps.dubbing.status_active", "Activo")
                        else -> I18nDictionary.t(ctx, "apps.dubbing.status_inactive", "Detenido")
                    }
                    AssistChip(
                        onClick = {},
                        label = { Text(stateTxt, fontSize = 11.sp) },
                        leadingIcon = {
                            Icon(
                                if (svcActive || batchNow) Icons.Filled.RecordVoiceOver else Icons.Filled.PauseCircle,
                                contentDescription = null,
                                modifier = Modifier.size(16.dp)
                            )
                        }
                    )
                    AssistChip(
                        onClick = {
                            if (!ollamaOnline && !busyAction) {
                                scope.launch { runDubAction(mapOf("action" to "start_ollama")) }
                            }
                        },
                        label = {
                            Text(
                                if (ollamaOnline) I18nDictionary.t(ctx, "apps.dubbing.ollama_online", "Ollama conectado")
                                else I18nDictionary.t(ctx, "apps.dubbing.ollama_offline", "Ollama detenido"),
                                fontSize = 11.sp
                            )
                        }
                    )
                }

                // Controles principales
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .horizontalScroll(rememberScrollState()),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    if (svcActive) {
                        Button(
                            enabled = !busyAction,
                            onClick = { confirmStopOpen = true },
                            colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.error)
                        ) {
                            Icon(Icons.Filled.Stop, contentDescription = null, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(4.dp))
                            Text(I18nDictionary.t(ctx, "apps.dubbing.btn_stop", "Detener doblaje"), fontSize = 12.sp)
                        }
                    } else {
                        Button(
                            enabled = !busyAction,
                            onClick = { scope.launch { runDubAction(mapOf("action" to "start")) } }
                        ) {
                            Icon(Icons.Filled.PlayArrow, contentDescription = null, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(4.dp))
                            Text(I18nDictionary.t(ctx, "apps.dubbing.btn_start", "Iniciar doblaje"), fontSize = 12.sp)
                        }
                    }
                    OutlinedButton(
                        enabled = !busyAction,
                        onClick = { scope.launch { runDubAction(mapOf("action" to "restart")) } }
                    ) {
                        Text(I18nDictionary.t(ctx, "apps.dubbing.btn_restart", "Reiniciar"), fontSize = 12.sp)
                    }
                    FilledTonalButton(
                        enabled = !busyAction && !batchNow,
                        onClick = { scope.launch { runDubAction(mapOf("action" to "process_batch", "limit" to 5)) } }
                    ) {
                        Text(I18nDictionary.t(ctx, "apps.dubbing.btn_batch", "Doblar lote (5)"), fontSize = 12.sp)
                    }
                    OutlinedButton(
                        enabled = !busyAction,
                        onClick = { scope.launch { runDubAction(mapOf("action" to "scan_library")) } }
                    ) {
                        Text(I18nDictionary.t(ctx, "apps.dubbing.btn_scan", "Buscar vídeos nuevos"), fontSize = 12.sp)
                    }
                    if (!ollamaOnline) {
                        OutlinedButton(
                            enabled = !busyAction,
                            onClick = { scope.launch { runDubAction(mapOf("action" to "start_ollama")) } }
                        ) {
                            Text(I18nDictionary.t(ctx, "apps.dubbing.btn_start_ollama", "Iniciar Ollama"), fontSize = 12.sp)
                        }
                    }
                }

                // Tarjeta de progreso + KPIs + cgroup v2
                Surface(
                    shape = RoundedCornerShape(10.dp),
                    color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.45f),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Column(Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        val pct = (spObj?.optDouble("progress_pct", 0.0) ?: 0.0).coerceIn(0.0, 100.0)
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                            Text(
                                I18nDictionary.t(ctx, "apps.dubbing.progress_title", "Progreso del doblaje"),
                                fontWeight = FontWeight.SemiBold,
                                fontSize = 12.sp
                            )
                            Text(
                                String.format(Locale.ROOT, "%.1f%%", pct),
                                fontFamily = FontFamily.Monospace,
                                fontWeight = FontWeight.Bold,
                                fontSize = 12.sp
                            )
                        }
                        LinearProgressIndicator(
                            progress = { (pct / 100.0).toFloat() },
                            modifier = Modifier
                                .fillMaxWidth()
                                .height(6.dp)
                                .clip(RoundedCornerShape(3.dp))
                        )
                        val curFile = spObj?.optString("current_filename", "") ?: ""
                        if (curFile.isNotBlank()) {
                            Text(
                                I18nDictionary.t(
                                    ctx,
                                    "apps.dubbing.current_file",
                                    "Procesando: {name}",
                                    mapOf("name" to curFile)
                                ),
                                fontFamily = FontFamily.Monospace,
                                fontSize = 11.sp,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis,
                                color = MaterialTheme.colorScheme.primary
                            )
                        }
                        val dubbedN = summary?.optInt("dubbed_videos", 0) ?: 0
                        val pendingN = summary?.optInt("pending_videos", 0) ?: 0
                        val skippedN = summary?.optInt("skipped_videos", 0) ?: 0
                        val errorN = summary?.optInt("error_videos", 0) ?: 0
                        val elapsedVal = spObj?.optDouble("elapsed_sec", 0.0) ?: 0.0
                        val etaVal = if (spObj != null && spObj.has("eta_sec") && !spObj.isNull("eta_sec")) spObj.optDouble("eta_sec", 0.0) else null
                        val vph = if (spObj != null && spObj.has("videos_per_hour") && !spObj.isNull("videos_per_hour")) spObj.optDouble("videos_per_hour", 0.0) else null
                        val spv = if (spObj != null && spObj.has("sec_per_video") && !spObj.isNull("sec_per_video")) spObj.optDouble("sec_per_video", 0.0) else null

                        Text(
                            "${I18nDictionary.t(ctx, "apps.dubbing.kpi_dubbed", "Doblados")}: $dubbedN · " +
                                "${I18nDictionary.t(ctx, "apps.dubbing.kpi_pending", "Pendientes")}: $pendingN · " +
                                "${I18nDictionary.t(ctx, "apps.dubbing.kpi_skipped", "Omitidos")}: $skippedN · " +
                                "${I18nDictionary.t(ctx, "apps.dubbing.kpi_errors", "Errores")}: $errorN",
                            fontSize = 11.sp,
                            fontFamily = FontFamily.Monospace
                        )
                        val spdStr = when {
                            vph != null && vph > 0.0 -> "${String.format(Locale.ROOT, "%.1f", vph)} víd/h"
                            spv != null && spv > 0.0 -> "${String.format(Locale.ROOT, "%.0f", spv)} s/víd"
                            else -> "—"
                        }
                        val etaStr = when {
                            pendingN == 0 -> I18nDictionary.t(ctx, "apps.videoface.progress_eta_done", "Completado")
                            etaVal != null && etaVal > 0.0 -> fmtDubDuration(etaVal)
                            else -> "—"
                        }
                        Text(
                            "${I18nDictionary.t(ctx, "apps.videoface.progress_elapsed", "Transcurrido")}: ${if (elapsedVal > 0.0) fmtDubDuration(elapsedVal) else "—"} · " +
                                "${I18nDictionary.t(ctx, "apps.videoface.progress_eta", "Estimado restante")}: $etaStr · " +
                                "${I18nDictionary.t(ctx, "apps.videoface.progress_speed", "Velocidad")}: $spdStr",
                            fontSize = 11.sp,
                            fontFamily = FontFamily.Monospace,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )

                        if (ruObj != null) {
                            HorizontalDivider(Modifier.padding(vertical = 2.dp))
                            val cpuNorm = ruObj.optDouble("cpu_norm_pct", 0.0).coerceIn(0.0, 100.0)
                            val ramMb = ruObj.optDouble("ram_mb", 0.0)
                            val ramPct = ruObj.optDouble("ram_pct", 0.0).coerceIn(0.0, 100.0)
                            val gpuAvail = ruObj.optBoolean("gpu_available", false)
                            val gpuUtil = ruObj.optDouble("gpu_util_pct", 0.0).coerceIn(0.0, 100.0)
                            val vramMb = ruObj.optDouble("vram_mb", 0.0)
                            val vramPct = ruObj.optDouble("vram_pct", 0.0).coerceIn(0.0, 100.0)
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                Column(Modifier.weight(1f)) {
                                    Text("CPU ${String.format(Locale.ROOT, "%.1f%%", cpuNorm)}", fontSize = 10.sp, fontFamily = FontFamily.Monospace)
                                    LinearProgressIndicator(
                                        progress = { (cpuNorm / 100.0).toFloat() },
                                        color = dubProgressColor(cpuNorm),
                                        modifier = Modifier.fillMaxWidth().height(4.dp)
                                    )
                                }
                                Column(Modifier.weight(1f)) {
                                    Text("RAM ${fmtDubMemMb(ramMb)}", fontSize = 10.sp, fontFamily = FontFamily.Monospace)
                                    LinearProgressIndicator(
                                        progress = { (ramPct / 100.0).toFloat() },
                                        color = dubProgressColor(ramPct),
                                        modifier = Modifier.fillMaxWidth().height(4.dp)
                                    )
                                }
                                if (gpuAvail) {
                                    Column(Modifier.weight(1f)) {
                                        Text("GPU ${String.format(Locale.ROOT, "%.0f%%", gpuUtil)} · ${fmtDubMemMb(vramMb)}", fontSize = 10.sp, fontFamily = FontFamily.Monospace, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                        LinearProgressIndicator(
                                            progress = { (maxOf(gpuUtil, vramPct) / 100.0).toFloat() },
                                            color = dubProgressColor(maxOf(gpuUtil, vramPct)),
                                            modifier = Modifier.fillMaxWidth().height(4.dp)
                                        )
                                    }
                                }
                            }
                        }
                    }
                }

                // Filtros + buscador biblioteca
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .horizontalScroll(rememberScrollState()),
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    listOf(
                        Triple("DUBBED", "apps.dubbing.filter_dubbed", "Doblados"),
                        Triple("PENDING", "apps.dubbing.filter_pending", "Pendientes"),
                        Triple("ERROR", "apps.dubbing.filter_error", "Errores"),
                        Triple("SKIPPED", "apps.dubbing.filter_skipped", "Omitidos"),
                        Triple("ALL", "apps.dubbing.filter_all", "Todos")
                    ).forEach { (id, key, def) ->
                        FilterChip(
                            selected = statusFilter == id,
                            onClick = { statusFilter = id },
                            label = { Text(I18nDictionary.t(ctx, key, def), fontSize = 11.sp) }
                        )
                    }
                }

                OutlinedTextField(
                    value = searchQuery,
                    onValueChange = { searchQuery = it },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true,
                    leadingIcon = { Icon(Icons.Filled.Search, contentDescription = null, modifier = Modifier.size(18.dp)) },
                    placeholder = { Text(I18nDictionary.t(ctx, "apps.dubbing.search_placeholder", "Buscar por nombre, carpeta o idioma..."), fontSize = 12.sp) }
                )

                Text(
                    "${I18nDictionary.t(ctx, "apps.dubbing.videos_title", "Biblioteca de vídeos traducidos y cola")} (${statusPayload?.optInt("total_filtered", videosList.size) ?: videosList.size})",
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold
                )

                if (videosList.isEmpty()) {
                    Text(
                        I18nDictionary.t(ctx, "apps.dubbing.videos_empty", "No hay vídeos que coincidan con el filtro."),
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                } else {
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        videosList.take(40).forEach { v ->
                            val vid = v.optInt("video_id", 0)
                            val fname = v.optString("filename", "video.mp4")
                            val st = v.optString("status", "")
                            val lang = v.optString("detected_lang", "").uppercase(Locale.ROOT)
                            val dlgCnt = v.optInt("dialogue_count", 0)
                            val folder = v.optString("folder", "")
                            Surface(
                                shape = RoundedCornerShape(10.dp),
                                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Row(
                                    modifier = Modifier.padding(10.dp),
                                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    VideoFaceAuthImage(
                                        apiService = apiService,
                                        activeUrl = activeUrl,
                                        path = "/api/dubbing/thumb?video_id=$vid",
                                        enabled = vid > 0,
                                        contentDescription = fname,
                                        modifier = Modifier
                                            .size(84.dp, 54.dp)
                                            .clip(RoundedCornerShape(8.dp))
                                            .background(Color.Black.copy(alpha = 0.25f))
                                    )
                                    Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                                        Text(
                                            fname,
                                            fontWeight = FontWeight.SemiBold,
                                            fontSize = 13.sp,
                                            maxLines = 1,
                                            overflow = TextOverflow.Ellipsis
                                        )
                                        val meta = buildList {
                                            if (st.isNotBlank()) add(st)
                                            if (lang.isNotBlank()) add("$lang → ES")
                                            if (dlgCnt > 0) {
                                                add(
                                                    I18nDictionary.t(
                                                        ctx,
                                                        "apps.dubbing.dialogues_badge",
                                                        "{count} frases",
                                                        mapOf("count" to dlgCnt)
                                                    )
                                                )
                                            }
                                            if (folder.isNotBlank() && folder != ".") add(folder)
                                        }.joinToString(" · ")
                                        Text(
                                            meta,
                                            fontSize = 11.sp,
                                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                                            maxLines = 2,
                                            overflow = TextOverflow.Ellipsis
                                        )
                                    }
                                    Column(
                                        horizontalAlignment = Alignment.End,
                                        verticalArrangement = Arrangement.spacedBy(4.dp)
                                    ) {
                                        FilledTonalButton(
                                            onClick = { activeModalVideo = v },
                                            contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp)
                                        ) {
                                            Text(I18nDictionary.t(ctx, "apps.dubbing.btn_watch_edit", "Ver y editar"), fontSize = 11.sp)
                                        }
                                        if (st != "PENDING") {
                                            TextButton(
                                                enabled = !busyAction,
                                                onClick = { scope.launch { runDubAction(mapOf("action" to "requeue_video", "video_id" to vid)) } },
                                                contentPadding = PaddingValues(horizontal = 8.dp, vertical = 2.dp)
                                            ) {
                                                Text(I18nDictionary.t(ctx, "apps.dubbing.btn_requeue", "Re-encolar"), fontSize = 11.sp)
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                // Desglose técnico colapsable (logs + eventos)
                TextButton(onClick = { showTechnical = !showTechnical }) {
                    Icon(
                        if (showTechnical) Icons.Filled.ExpandLess else Icons.Filled.ExpandMore,
                        contentDescription = null,
                        modifier = Modifier.size(18.dp)
                    )
                    Spacer(Modifier.width(4.dp))
                    Text(I18nDictionary.t(ctx, "apps.dubbing.technical_toggle", "Registro en vivo y actividad de doblaje"), fontSize = 12.sp)
                }

                if (showTechnical) {
                    Surface(
                        shape = RoundedCornerShape(8.dp),
                        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.35f),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Column(Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            if (eventsList.isNotEmpty()) {
                                Text(I18nDictionary.t(ctx, "apps.dubbing.events_title", "Historial de actividad"), fontWeight = FontWeight.SemiBold, fontSize = 12.sp)
                                eventsList.take(8).forEach { ev ->
                                    Text(
                                        "• [${ev.optString("action", "")}] ${ev.optString("details", "")}",
                                        fontSize = 11.sp,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                }
                            }
                            Text(I18nDictionary.t(ctx, "apps.dubbing.logs_title", "Registro del motor de doblaje"), fontWeight = FontWeight.SemiBold, fontSize = 12.sp)
                            if (logsList.isEmpty()) {
                                Text(I18nDictionary.t(ctx, "apps.dubbing.logs_empty", "Sin líneas registradas todavía."), fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            } else {
                                Text(
                                    logsList.takeLast(20).joinToString("\n"),
                                    fontFamily = FontFamily.Monospace,
                                    fontSize = 10.sp,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun VideoDubbingEditorDialog(
    apiService: ApiService,
    activeUrl: String,
    videoItem: JSONObject,
    isDark: Boolean,
    onDismiss: () -> Unit,
    onUpdated: () -> Unit,
    onToast: (String) -> Unit
) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    val videoId = videoItem.optInt("video_id", 0)
    val initialName = videoItem.optString("filename", "video.mp4")

    var detailPayload by remember(videoId) { mutableStateOf<JSONObject?>(null) }
    var loadingDetail by remember(videoId) { mutableStateOf(true) }
    var segments by remember(videoId) { mutableStateOf<List<DubbingSegmentDraft>>(emptyList()) }
    var nextUid by remember(videoId) { mutableStateOf(1) }

    var activeTrack by remember(videoId) { mutableStateOf("dubbed") }
    var refreshNonce by remember(videoId) { mutableStateOf(0) }
    var localFile by remember(videoId) { mutableStateOf<File?>(null) }
    var loadingVideo by remember(videoId) { mutableStateOf(false) }
    var videoError by remember(videoId) { mutableStateOf<String?>(null) }

    val mediaPlayerRef = remember { arrayOfNulls<MediaPlayer>(1) }
    val surfaceRef = remember { arrayOfNulls<Surface>(1) }
    var isPrepared by remember { mutableStateOf(false) }
    var isPlaying by remember { mutableStateOf(false) }
    var isMuted by remember { mutableStateOf(false) }
    var isSeeking by remember { mutableStateOf(false) }
    var positionMs by remember { mutableStateOf(0) }
    var durationMs by remember { mutableStateOf(0) }
    var videoWidth by remember { mutableStateOf(0) }
    var videoHeight by remember { mutableStateOf(0) }
    var pendingSeekMs by remember { mutableStateOf(0) }

    var savingBusy by remember { mutableStateOf(false) }
    var confirmRestoreOpen by remember { mutableStateOf(false) }

    fun releasePlayer() {
        try {
            mediaPlayerRef[0]?.let { mp ->
                try {
                    if (mp.isPlaying) mp.stop()
                } catch (_: Exception) {}
                mp.release()
            }
        } catch (_: Exception) {}
        mediaPlayerRef[0] = null
        try {
            surfaceRef[0]?.release()
        } catch (_: Exception) {}
        surfaceRef[0] = null
        isPrepared = false
        isPlaying = false
    }

    fun applyContainTransform(tv: TextureView, vw: Int, vh: Int) {
        if (vw <= 0 || vh <= 0) return
        val tw = tv.width.toFloat()
        val th = tv.height.toFloat()
        if (tw <= 0f || th <= 0f) return
        val viewRatio = tw / th
        val videoRatio = vw.toFloat() / vh.toFloat()
        val scaleX: Float
        val scaleY: Float
        if (videoRatio > viewRatio) {
            scaleX = 1f
            scaleY = viewRatio / videoRatio
        } else {
            scaleX = videoRatio / viewRatio
            scaleY = 1f
        }
        val m = Matrix()
        m.setScale(scaleX, scaleY, tw / 2f, th / 2f)
        tv.setTransform(m)
    }

    fun fmtMs(ms: Int): String {
        val sec = (ms / 1000).coerceAtLeast(0)
        return String.format(Locale.ROOT, "%d:%02d", sec / 60, sec % 60)
    }

    DisposableEffect(videoId) {
        onDispose { releasePlayer() }
    }

    // Carga detalle + segmentos editables
    LaunchedEffect(activeUrl, videoId) {
        loadingDetail = true
        val (d, code) = apiService.apiGetJson(activeUrl, "/api/dubbing/detail?video_id=$videoId", timeoutMs = 15_000L)
        if (code == 200 && d != null && d.optBoolean("ok", false)) {
            detailPayload = d
            val arr = d.optJSONArray("segments")
            var uidSeq = 1
            val parsed = buildList {
                if (arr != null) {
                    for (i in 0 until arr.length()) {
                        val o = arr.optJSONObject(i) ?: continue
                        add(
                            DubbingSegmentDraft(
                                uid = uidSeq++,
                                startText = String.format(Locale.ROOT, "%.2f", o.optDouble("start_sec", 0.0)),
                                endText = String.format(Locale.ROOT, "%.2f", o.optDouble("end_sec", 0.0)),
                                textOrig = o.optString("text_orig", ""),
                                textEs = o.optString("text_es", "")
                            )
                        )
                    }
                }
            }
            nextUid = uidSeq
            segments = parsed
        }
        loadingDetail = false
    }

    // Descarga pista doblada u original en caché local
    LaunchedEffect(activeUrl, videoId, activeTrack, refreshNonce) {
        if (activeUrl.isBlank() || videoId <= 0) return@LaunchedEffect
        val curPos = mediaPlayerRef[0]?.let { mp ->
            try {
                if (isPrepared) mp.currentPosition else 0
            } catch (_: Exception) {
                0
            }
        } ?: 0
        if (curPos > 200) pendingSeekMs = curPos
        releasePlayer()
        loadingVideo = true
        videoError = null
        localFile = null
        val (file, code) = apiService.downloadDubbingVideoToCache(
            baseUrl = activeUrl,
            videoId = videoId,
            track = activeTrack,
            forceRefresh = refreshNonce > 0,
            timeoutMs = 60_000L
        )
        loadingVideo = false
        if (file != null) {
            localFile = file
        } else {
            videoError = if (code > 0) {
                I18nDictionary.t(ctx, "apps.videoface.video_err_http", "Error cargando vídeo (HTTP {code})", mapOf("code" to code))
            } else {
                I18nDictionary.t(ctx, "apps.dubbing.modal_error", "No se pudo cargar el vídeo.")
            }
        }
    }

    // Actualiza posición cada 250 ms solo mientras está reproduciendo
    LaunchedEffect(isPrepared, isPlaying) {
        if (!isPrepared || !isPlaying) return@LaunchedEffect
        while (isPlaying) {
            val mp = mediaPlayerRef[0]
            if (mp != null) {
                try {
                    if (!isSeeking) positionMs = mp.currentPosition.coerceAtLeast(0)
                    isPlaying = mp.isPlaying
                } catch (_: Exception) {}
            }
            delay(250L)
        }
    }

    val vidMeta = detailPayload?.optJSONObject("video") ?: videoItem
    val hasOriginalAudio = vidMeta.optBoolean("has_original_audio", false)
    val hasBackup = vidMeta.optBoolean("has_backup", false)

    val activeSubText = remember(positionMs, segments) {
        val curSec = positionMs / 1000.0
        segments.firstOrNull { seg ->
            val st = seg.startText.replace(',', '.').toDoubleOrNull() ?: 0.0
            val en = seg.endText.replace(',', '.').toDoubleOrNull() ?: 0.0
            curSec in st..en
        }?.textEs?.ifBlank { null } ?: "—"
    }

    suspend fun saveTranslation(redubAudio: Boolean) {
        val cleanPayload = segments.mapIndexedNotNull { idx, seg ->
            val txt = seg.textEs.trim()
            if (txt.isEmpty()) return@mapIndexedNotNull null
            val st = (seg.startText.replace(',', '.').toDoubleOrNull() ?: 0.0).coerceAtLeast(0.0)
            val en = (seg.endText.replace(',', '.').toDoubleOrNull() ?: (st + 1.0)).coerceAtLeast(st + 0.1)
            mapOf(
                "seq" to (idx + 1),
                "start_sec" to Math.round(st * 100.0) / 100.0,
                "end_sec" to Math.round(en * 100.0) / 100.0,
                "text_orig" to seg.textOrig.trim(),
                "text_es" to txt
            )
        }
        if (redubAudio && cleanPayload.isEmpty()) {
            onToast(I18nDictionary.t(ctx, "apps.dubbing.segments_empty", "Añade al menos una frase."))
            return
        }
        savingBusy = true
        try {
            val (r, code) = apiService.apiPostJson(
                activeUrl,
                "/api/dubbing/action",
                mapOf(
                    "action" to "save_translation",
                    "video_id" to videoId,
                    "segments" to cleanPayload,
                    "redub_audio" to redubAudio
                ),
                timeoutMs = 180_000L
            )
            onToast(
                formatApiError(
                    r,
                    code,
                    r?.optString("message")?.ifBlank { null }
                        ?: I18nDictionary.t(
                            ctx,
                            if (redubAudio) "apps.dubbing.redub_started" else "apps.dubbing.save_subs_ok",
                            "Cambios guardados"
                        )
                )
            )
            if (code in 200..299) {
                onUpdated()
                if (!redubAudio) refreshNonce += 1
            }
        } finally {
            savingBusy = false
        }
    }

    if (confirmRestoreOpen) {
        AlertDialog(
            onDismissRequest = { confirmRestoreOpen = false },
            title = { Text(I18nDictionary.t(ctx, "apps.dubbing.restore_confirm_title", "¿Restaurar el vídeo original sin doblar?")) },
            text = { Text(I18nDictionary.t(ctx, "apps.dubbing.restore_confirm_body", "Se restaurará la copia original del NAS.")) },
            confirmButton = {
                Button(
                    onClick = {
                        confirmRestoreOpen = false
                        scope.launch {
                            savingBusy = true
                            try {
                                val (r, code) = apiService.apiPostJson(
                                    activeUrl,
                                    "/api/dubbing/action",
                                    mapOf("action" to "restore_original", "video_id" to videoId),
                                    timeoutMs = 60_000L
                                )
                                onToast(formatApiError(r, code, "Original restaurado"))
                                if (code in 200..299) {
                                    onUpdated()
                                    onDismiss()
                                }
                            } finally {
                                savingBusy = false
                            }
                        }
                    },
                    colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.error)
                ) {
                    Text(I18nDictionary.t(ctx, "apps.dubbing.btn_restore_orig", "Restaurar original"))
                }
            },
            dismissButton = {
                TextButton(onClick = { confirmRestoreOpen = false }) {
                    Text(I18nDictionary.t(ctx, "common.cancel", "Cancelar"))
                }
            }
        )
    }

    Dialog(
        onDismissRequest = onDismiss,
        properties = DialogProperties(usePlatformDefaultWidth = false)
    ) {
        Surface(
            shape = RoundedCornerShape(16.dp),
            color = MaterialTheme.colorScheme.surface,
            tonalElevation = 6.dp,
            modifier = Modifier
                .fillMaxWidth(0.95f)
                .widthIn(max = 980.dp)
                .fillMaxHeight(0.92f)
        ) {
            Column(Modifier.fillMaxSize()) {
                // Cabecera modal
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 14.dp, vertical = 10.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Column(Modifier.weight(1f)) {
                        Text(
                            I18nDictionary.t(ctx, "apps.dubbing.modal_title", "Reproductor y Editor de Traducción"),
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.Bold
                        )
                        Text(
                            vidMeta.optString("filename", initialName),
                            fontSize = 11.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                    IconButton(onClick = onDismiss) {
                        Icon(Icons.Filled.Close, contentDescription = null)
                    }
                }
                HorizontalDivider()

                Column(
                    modifier = Modifier
                        .weight(1f)
                        .verticalScroll(rememberScrollState())
                        .padding(14.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    // Selector de pista + abrir externo
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        FilterChip(
                            selected = activeTrack == "dubbed",
                            onClick = { activeTrack = "dubbed" },
                            label = { Text(I18nDictionary.t(ctx, "apps.dubbing.track_dubbed", "Audio doblado (ES)"), fontSize = 12.sp) }
                        )
                        if (hasOriginalAudio) {
                            FilterChip(
                                selected = activeTrack == "original",
                                onClick = { activeTrack = "original" },
                                label = { Text(I18nDictionary.t(ctx, "apps.dubbing.track_original", "Audio original"), fontSize = 12.sp) }
                            )
                        }
                        val f = localFile
                        if (f != null && f.isFile) {
                            OutlinedButton(
                                onClick = {
                                    try {
                                        val uri = FileProvider.getUriForFile(ctx, "${ctx.packageName}.fileprovider", f)
                                        val intent = Intent(Intent.ACTION_VIEW).apply {
                                            setDataAndType(uri, "video/mp4")
                                            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                                        }
                                        ctx.startActivity(intent)
                                    } catch (e: Exception) {
                                        onToast(e.message ?: "Error")
                                    }
                                },
                                contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp)
                            ) {
                                Icon(Icons.AutoMirrored.Filled.OpenInNew, contentDescription = null, modifier = Modifier.size(14.dp))
                                Spacer(Modifier.width(4.dp))
                                Text(I18nDictionary.t(ctx, "apps.videoface.video_open_external", "Abrir externo"), fontSize = 11.sp)
                            }
                        }
                    }

                    // Reproductor nativo TextureView + MediaPlayer
                    Box(
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(220.dp)
                            .clip(RoundedCornerShape(10.dp))
                            .background(Color.Black),
                        contentAlignment = Alignment.Center
                    ) {
                        val file = localFile
                        if (loadingVideo) {
                            CircularProgressIndicator(color = Color.White, modifier = Modifier.size(30.dp))
                        } else if (videoError != null) {
                            Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                Text(videoError ?: "", color = Color(0xFFFCA5A5), fontSize = 12.sp)
                                OutlinedButton(onClick = { refreshNonce += 1 }) {
                                    Text(I18nDictionary.t(ctx, "common.retry", "Reintentar"), fontSize = 12.sp)
                                }
                            }
                        } else if (file != null) {
                            key(file.absolutePath, refreshNonce) {
                                AndroidView(
                                    factory = { vCtx ->
                                        TextureView(vCtx).apply {
                                            isOpaque = false
                                            surfaceTextureListener = object : TextureView.SurfaceTextureListener {
                                                override fun onSurfaceTextureAvailable(st: SurfaceTexture, w: Int, h: Int) {
                                                    releasePlayer()
                                                    val surface = Surface(st)
                                                    surfaceRef[0] = surface
                                                    val mp = MediaPlayer()
                                                    mediaPlayerRef[0] = mp
                                                    try {
                                                        mp.setDataSource(file.absolutePath)
                                                        mp.setSurface(surface)
                                                        mp.isLooping = true
                                                        mp.setOnVideoSizeChangedListener { _, vw, vh ->
                                                            videoWidth = vw
                                                            videoHeight = vh
                                                            applyContainTransform(this@apply, vw, vh)
                                                        }
                                                        mp.setOnPreparedListener { readyMp ->
                                                            isPrepared = true
                                                            durationMs = readyMp.duration.coerceAtLeast(0)
                                                            val vol = if (isMuted) 0f else 1f
                                                            readyMp.setVolume(vol, vol)
                                                            if (pendingSeekMs > 200) {
                                                                try {
                                                                    readyMp.seekTo(pendingSeekMs)
                                                                } catch (_: Exception) {}
                                                                pendingSeekMs = 0
                                                            }
                                                            readyMp.start()
                                                            isPlaying = true
                                                        }
                                                        mp.setOnErrorListener { _, what, extra ->
                                                            videoError = "MediaPlayer $what/$extra"
                                                            releasePlayer()
                                                            true
                                                        }
                                                        mp.prepareAsync()
                                                    } catch (e: Exception) {
                                                        videoError = e.message ?: "Error"
                                                        releasePlayer()
                                                    }
                                                }

                                                override fun onSurfaceTextureSizeChanged(st: SurfaceTexture, w: Int, h: Int) {
                                                    if (videoWidth > 0 && videoHeight > 0) {
                                                        applyContainTransform(this@apply, videoWidth, videoHeight)
                                                    }
                                                }

                                                override fun onSurfaceTextureDestroyed(st: SurfaceTexture): Boolean {
                                                    releasePlayer()
                                                    return true
                                                }

                                                override fun onSurfaceTextureUpdated(st: SurfaceTexture) {}
                                            }
                                        }
                                    },
                                    modifier = Modifier.fillMaxSize()
                                )
                            }
                        }
                    }

                    // Controles del reproductor
                    if (localFile != null && videoError == null) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(6.dp)
                        ) {
                            IconButton(
                                enabled = isPrepared,
                                onClick = {
                                    val mp = mediaPlayerRef[0] ?: return@IconButton
                                    try {
                                        if (mp.isPlaying) {
                                            mp.pause()
                                            isPlaying = false
                                        } else {
                                            mp.start()
                                            isPlaying = true
                                        }
                                    } catch (_: Exception) {}
                                }
                            ) {
                                Icon(if (isPlaying) Icons.Filled.Pause else Icons.Filled.PlayArrow, contentDescription = null)
                            }
                            if (durationMs > 0) {
                                Slider(
                                    value = positionMs.coerceIn(0, durationMs).toFloat(),
                                    onValueChange = { target ->
                                        isSeeking = true
                                        positionMs = target.toInt().coerceIn(0, durationMs)
                                    },
                                    onValueChangeFinished = {
                                        isSeeking = false
                                        val mp = mediaPlayerRef[0]
                                        if (mp != null && isPrepared) {
                                            try {
                                                mp.seekTo(positionMs)
                                            } catch (_: Exception) {}
                                        }
                                    },
                                    valueRange = 0f..durationMs.toFloat(),
                                    modifier = Modifier.weight(1f)
                                )
                                Text(
                                    "${fmtMs(positionMs)} / ${fmtMs(durationMs)}",
                                    fontSize = 11.sp,
                                    fontFamily = FontFamily.Monospace
                                )
                            } else {
                                Spacer(Modifier.weight(1f))
                            }
                            IconButton(
                                onClick = {
                                    val nextM = !isMuted
                                    isMuted = nextM
                                    val vol = if (nextM) 0f else 1f
                                    if (isPrepared) {
                                        try {
                                            mediaPlayerRef[0]?.setVolume(vol, vol)
                                        } catch (_: Exception) {}
                                    }
                                }
                            ) {
                                Icon(if (isMuted) Icons.AutoMirrored.Filled.VolumeOff else Icons.AutoMirrored.Filled.VolumeUp, contentDescription = null)
                            }
                        }
                    }

                    // Subtítulo activo sincronizado en vivo
                    Surface(
                        shape = RoundedCornerShape(8.dp),
                        color = if (isDark) Color(0xFF18291A) else Color(0xFFEEEDE9),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text(
                            text = activeSubText,
                            fontWeight = FontWeight.Medium,
                            fontSize = 13.sp,
                            modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp)
                        )
                    }

                    // Cabecera del editor + añadir frase
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            I18nDictionary.t(
                                ctx,
                                "apps.dubbing.segments_title",
                                "Líneas de traducción ({count})",
                                mapOf("count" to segments.size)
                            ),
                            style = MaterialTheme.typography.titleSmall,
                            fontWeight = FontWeight.Bold
                        )
                        FilledTonalButton(
                            onClick = {
                                val curSec = (positionMs / 1000.0).coerceAtLeast(0.0)
                                val id = nextUid
                                nextUid += 1
                                segments = segments + DubbingSegmentDraft(
                                    uid = id,
                                    startText = String.format(Locale.ROOT, "%.2f", curSec),
                                    endText = String.format(Locale.ROOT, "%.2f", curSec + 2.5),
                                    textOrig = "",
                                    textEs = ""
                                )
                            },
                            contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp)
                        ) {
                            Icon(Icons.Filled.Add, contentDescription = null, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(4.dp))
                            Text(I18nDictionary.t(ctx, "apps.dubbing.seg_add", "Añadir frase"), fontSize = 12.sp)
                        }
                    }

                    if (loadingDetail) {
                        CircularProgressIndicator(modifier = Modifier.align(Alignment.CenterHorizontally))
                    } else if (segments.isEmpty()) {
                        Text(
                            I18nDictionary.t(ctx, "apps.dubbing.segments_empty", "Sin líneas de subtítulos guardadas. Puedes añadir una manualmente."),
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    } else {
                        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            segments.forEachIndexed { idx, seg ->
                                key(seg.uid) {
                                    Surface(
                                        shape = RoundedCornerShape(10.dp),
                                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                                        modifier = Modifier.fillMaxWidth()
                                    ) {
                                        Column(Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                            Row(
                                                modifier = Modifier.fillMaxWidth(),
                                                horizontalArrangement = Arrangement.spacedBy(6.dp),
                                                verticalAlignment = Alignment.CenterVertically
                                            ) {
                                                Text("#${idx + 1}", fontFamily = FontFamily.Monospace, fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                                OutlinedTextField(
                                                    value = seg.startText,
                                                    onValueChange = { v ->
                                                        segments = segments.toMutableList().also { it[idx] = seg.copy(startText = v) }
                                                    },
                                                    label = { Text(I18nDictionary.t(ctx, "apps.dubbing.seg_start", "Inicio (s)"), fontSize = 10.sp) },
                                                    singleLine = true,
                                                    modifier = Modifier.weight(1f)
                                                )
                                                OutlinedTextField(
                                                    value = seg.endText,
                                                    onValueChange = { v ->
                                                        segments = segments.toMutableList().also { it[idx] = seg.copy(endText = v) }
                                                    },
                                                    label = { Text(I18nDictionary.t(ctx, "apps.dubbing.seg_end", "Fin (s)"), fontSize = 10.sp) },
                                                    singleLine = true,
                                                    modifier = Modifier.weight(1f)
                                                )
                                                IconButton(
                                                    onClick = {
                                                        val jumpMs = ((seg.startText.replace(',', '.').toDoubleOrNull() ?: 0.0) * 1000.0).toInt().coerceAtLeast(0)
                                                        val mp = mediaPlayerRef[0]
                                                        if (mp != null && isPrepared) {
                                                            try {
                                                                mp.seekTo(jumpMs)
                                                                mp.start()
                                                                positionMs = jumpMs
                                                                isPlaying = true
                                                            } catch (_: Exception) {}
                                                        }
                                                    }
                                                ) {
                                                    Icon(Icons.Filled.PlayArrow, contentDescription = I18nDictionary.t(ctx, "apps.dubbing.seg_jump", "Ir a este segundo"))
                                                }
                                                IconButton(
                                                    onClick = {
                                                        segments = segments.filterIndexed { j, _ -> j != idx }
                                                    }
                                                ) {
                                                    Icon(Icons.Filled.Delete, contentDescription = I18nDictionary.t(ctx, "apps.dubbing.seg_delete", "Eliminar línea"), tint = MaterialTheme.colorScheme.error)
                                                }
                                            }
                                            if (seg.textOrig.isNotBlank()) {
                                                Text(
                                                    "${I18nDictionary.t(ctx, "apps.dubbing.seg_orig", "Original")}: ${seg.textOrig}",
                                                    fontSize = 11.sp,
                                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                                )
                                            }
                                            OutlinedTextField(
                                                value = seg.textEs,
                                                onValueChange = { v ->
                                                    segments = segments.toMutableList().also { it[idx] = seg.copy(textEs = v) }
                                                },
                                                label = { Text(I18nDictionary.t(ctx, "apps.dubbing.seg_es", "Traducción / voz en español"), fontSize = 11.sp) },
                                                modifier = Modifier.fillMaxWidth()
                                            )
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                HorizontalDivider()
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(12.dp)
                        .horizontalScroll(rememberScrollState()),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    if (hasBackup) {
                        OutlinedButton(
                            enabled = !savingBusy,
                            onClick = { confirmRestoreOpen = true },
                            colors = ButtonDefaults.outlinedButtonColors(contentColor = MaterialTheme.colorScheme.error)
                        ) {
                            Text(I18nDictionary.t(ctx, "apps.dubbing.btn_restore_orig", "Restaurar original"), fontSize = 12.sp)
                        }
                    }
                    OutlinedButton(
                        enabled = !savingBusy,
                        onClick = { scope.launch { saveTranslation(redubAudio = false) } }
                    ) {
                        Text(I18nDictionary.t(ctx, "apps.dubbing.btn_save_subs", "Guardar subtítulos"), fontSize = 12.sp)
                    }
                    Button(
                        enabled = !savingBusy,
                        onClick = { scope.launch { saveTranslation(redubAudio = true) } }
                    ) {
                        Text(I18nDictionary.t(ctx, "apps.dubbing.btn_save_redub", "Guardar y re-doblar audio IA"), fontSize = 12.sp)
                    }
                }
            }
        }
    }
}
