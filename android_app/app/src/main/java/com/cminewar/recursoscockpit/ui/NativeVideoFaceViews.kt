package com.cminewar.recursoscockpit.ui

import android.content.Intent
import android.graphics.BitmapFactory
import android.graphics.Matrix
import android.graphics.SurfaceTexture
import android.media.MediaPlayer
import android.net.Uri
import android.util.LruCache
import android.view.Surface
import android.view.TextureView
import androidx.core.content.FileProvider
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.OpenInNew
import androidx.compose.material.icons.automirrored.filled.Undo
import androidx.compose.material.icons.automirrored.filled.VolumeOff
import androidx.compose.material.icons.automirrored.filled.VolumeUp
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.input.key.Key
import androidx.compose.ui.input.key.KeyEventType
import androidx.compose.ui.input.key.key
import androidx.compose.ui.input.key.onPreviewKeyEvent
import androidx.compose.ui.input.key.type
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.repeatOnLifecycle
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.OffsetMapping
import androidx.compose.ui.text.input.TransformedText
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.cminewar.recursoscockpit.data.ApiService
import com.cminewar.recursoscockpit.i18n.I18nDictionary
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.io.File
import java.text.Normalizer
import java.util.Locale

private fun formatVfDurationSec(secRaw: Double?): String {
    val sec = secRaw ?: 0.0
    if (!sec.isFinite() || sec <= 0.0) return "0s"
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

private fun formatVfMemMb(mbRaw: Double?): String {
    val mb = mbRaw ?: 0.0
    if (!mb.isFinite() || mb <= 0.0) return "0 MB"
    return if (mb >= 1024.0) String.format(Locale.ROOT, "%.1f GB", mb / 1024.0)
    else "${kotlin.math.round(mb).toInt()} MB"
}

@Composable
private fun vfResProgressColor(pct: Double): Color {
    return when {
        pct >= 90.0 -> MaterialTheme.colorScheme.error
        pct >= 70.0 -> MaterialTheme.colorScheme.tertiary
        else -> MaterialTheme.colorScheme.primary
    }
}

internal object VideoFaceBitmapCache {
    private val cache = object : LruCache<String, ImageBitmap>(24 * 1024) {
        override fun sizeOf(key: String, value: ImageBitmap): Int {
            val bytes = value.width.toLong() * value.height.toLong() * 4L
            return (bytes / 1024L).toInt().coerceAtLeast(1)
        }
    }

    fun get(key: String): ImageBitmap? = cache.get(key)

    fun put(key: String, bmp: ImageBitmap) {
        cache.put(key, bmp)
    }
}

private fun vfNormalizeSearch(s: String): String {
    val nfd = Normalizer.normalize(s, Normalizer.Form.NFD)
    return nfd.replace(Regex("\\p{InCombiningDiacriticalMarks}+"), "").lowercase().trim()
}

private fun vfResolveImmichName(raw: String, people: List<JSONObject>): String {
    val clean = raw.trim()
    val q = vfNormalizeSearch(clean)
    if (q.isEmpty() || people.isEmpty()) return clean
    val match = people.firstOrNull { vfNormalizeSearch(it.optString("name", "")) == q }
    val matchedName = match?.optString("name", "")?.trim().orEmpty()
    return matchedName.ifEmpty { clean }
}

private fun vfFormatDuration(durationMs: Long): String {
    if (durationMs <= 0L) return ""
    val totalSec = kotlin.math.max(1L, kotlin.math.round(durationMs / 1000.0).toLong())
    val hrs = totalSec / 3600L
    val mins = (totalSec % 3600L) / 60L
    val secs = totalSec % 60L
    return if (hrs > 0L) String.format("%d:%02d:%02d", hrs, mins, secs)
    else String.format("%d:%02d", mins, secs)
}

@Composable
internal fun VideoFaceAuthImage(
    apiService: ApiService,
    activeUrl: String,
    path: String,
    enabled: Boolean,
    contentDescription: String,
    modifier: Modifier = Modifier,
    fallback: @Composable () -> Unit = {
        Box(
            modifier = Modifier
                .fillMaxSize()
                .background(MaterialTheme.colorScheme.surfaceVariant),
            contentAlignment = Alignment.Center
        ) {
            Icon(
                imageVector = Icons.Filled.Face,
                contentDescription = contentDescription,
                tint = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
) {
    val cacheKey = "$activeUrl|$path"
    var bmp by remember(cacheKey, enabled) {
        mutableStateOf(if (enabled && path.isNotBlank()) VideoFaceBitmapCache.get(cacheKey) else null)
    }

    LaunchedEffect(cacheKey, enabled) {
        if (!enabled || path.isBlank() || bmp != null) return@LaunchedEffect
        val raw = apiService.apiGetBytes(activeUrl, path, timeoutMs = 10000L)
        if (raw != null && raw.isNotEmpty()) {
            val decoded = withContext(Dispatchers.Default) {
                try {
                    val boundsOpts = BitmapFactory.Options().apply { inJustDecodeBounds = true }
                    BitmapFactory.decodeByteArray(raw, 0, raw.size, boundsOpts)
                    var sampleSize = 1
                    val maxDim = 512
                    while (boundsOpts.outWidth / sampleSize > maxDim * 2 || boundsOpts.outHeight / sampleSize > maxDim * 2) {
                        sampleSize *= 2
                    }
                    val decodeOpts = BitmapFactory.Options().apply { inSampleSize = sampleSize }
                    BitmapFactory.decodeByteArray(raw, 0, raw.size, decodeOpts)?.asImageBitmap()
                } catch (_: Exception) {
                    null
                }
            }
            if (decoded != null) {
                VideoFaceBitmapCache.put(cacheKey, decoded)
                bmp = decoded
            }
        }
    }

    Box(modifier = modifier, contentAlignment = Alignment.Center) {
        val ready = bmp
        if (ready != null) {
            Image(
                bitmap = ready,
                contentDescription = contentDescription,
                contentScale = ContentScale.Crop,
                modifier = Modifier.fillMaxSize()
            )
        } else {
            fallback()
        }
    }
}

@Composable
internal fun ImmichPersonAutocompleteField(
    value: String,
    people: List<JSONObject>,
    apiService: ApiService,
    activeUrl: String,
    placeholder: String,
    onValueChange: (String) -> Unit,
    onSubmit: ((String) -> Unit)? = null
) {
    val ctx = LocalContext.current
    var hasFocus by remember { mutableStateOf(false) }
    var expanded by remember { mutableStateOf(false) }

    val normQ = remember(value) { vfNormalizeSearch(value) }
    val suggestions = remember(normQ, people) {
        if (normQ.isBlank()) {
            people.take(6)
        } else {
            val pref = mutableListOf<JSONObject>()
            val cont = mutableListOf<JSONObject>()
            for (p in people) {
                val nm = p.optString("name", "")
                val nn = vfNormalizeSearch(nm)
                if (nn.startsWith(normQ)) pref.add(p)
                else if (nn.contains(normQ)) cont.add(p)
            }
            (pref + cont).take(8)
        }
    }
    val exactMatch = remember(normQ, people) {
        if (normQ.isBlank()) null
        else people.firstOrNull { vfNormalizeSearch(it.optString("name", "")) == normQ }
    }
    val topSuggestion = suggestions.firstOrNull()
    val topPrefixName = remember(value, normQ, topSuggestion) {
        val raw = value
        if (raw.isBlank() || topSuggestion == null) {
            ""
        } else {
            val sugName = topSuggestion.optString("name", "")
            if (vfNormalizeSearch(sugName).startsWith(normQ) && sugName.length > raw.length) sugName else ""
        }
    }

    val ghostTransformation = remember(topPrefixName) {
        if (topPrefixName.isEmpty()) {
            VisualTransformation.None
        } else {
            VisualTransformation { original ->
                val origStr = original.text
                if (origStr.isEmpty() || topPrefixName.length <= origStr.length) {
                    TransformedText(original, OffsetMapping.Identity)
                } else {
                    val typedStyled = topPrefixName.substring(0, origStr.length)
                    val ghostPart = topPrefixName.substring(origStr.length)
                    val builder = AnnotatedString.Builder()
                    builder.append(typedStyled)
                    builder.pushStyle(SpanStyle(color = Color(0xFF94A3B8)))
                    builder.append(ghostPart)
                    builder.pop()
                    val offsetMap = object : OffsetMapping {
                        override fun originalToTransformed(offset: Int): Int =
                            offset.coerceIn(0, origStr.length)

                        override fun transformedToOriginal(offset: Int): Int =
                            offset.coerceIn(0, origStr.length)
                    }
                    TransformedText(builder.toAnnotatedString(), offsetMap)
                }
            }
        }
    }

    fun acceptSuggestion(person: JSONObject) {
        val fullName = person.optString("name", "").trim()
        if (fullName.isNotEmpty()) {
            onValueChange(fullName)
            expanded = false
        }
    }

    fun handleCompleteOrSubmit() {
        val top = topSuggestion
        if (top != null && normQ.isNotEmpty() && vfNormalizeSearch(top.optString("name", "")) != normQ) {
            acceptSuggestion(top)
        } else {
            val resolved = vfResolveImmichName(value, people)
            if (resolved.isNotEmpty() && resolved != value) {
                onValueChange(resolved)
            }
            expanded = false
            if (resolved.isNotEmpty()) {
                onSubmit?.invoke(resolved)
            }
        }
    }

    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        OutlinedTextField(
            value = value,
            onValueChange = { next ->
                val resolved = if (next.isNotBlank()) vfResolveImmichName(next, people) else next
                val finalNext = if (vfNormalizeSearch(next) == vfNormalizeSearch(resolved) && resolved.isNotEmpty() && next.trim().length == next.length) {
                    resolved
                } else {
                    next
                }
                onValueChange(finalNext)
                expanded = true
            },
            singleLine = true,
            visualTransformation = ghostTransformation,
            label = { Text(placeholder, maxLines = 1, overflow = TextOverflow.Ellipsis) },
            trailingIcon = {
                val sugName = topSuggestion?.optString("name", "").orEmpty()
                if (value.isNotBlank() && topSuggestion != null && vfNormalizeSearch(sugName) != normQ) {
                    IconButton(onClick = { acceptSuggestion(topSuggestion) }) {
                        Icon(
                            imageVector = Icons.Filled.Check,
                            contentDescription = sugName,
                            tint = MaterialTheme.colorScheme.primary
                        )
                    }
                }
            },
            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
            keyboardActions = KeyboardActions(onDone = { handleCompleteOrSubmit() }),
            modifier = Modifier
                .fillMaxWidth()
                .onFocusChanged { fs ->
                    hasFocus = fs.isFocused
                    expanded = fs.isFocused
                }
                .onPreviewKeyEvent { ev ->
                    if (ev.type == KeyEventType.KeyDown) {
                        when (ev.key) {
                            Key.Tab -> {
                                val top = topSuggestion
                                if (top != null && value.isNotBlank() && vfNormalizeSearch(top.optString("name", "")) != normQ) {
                                    acceptSuggestion(top)
                                    true
                                } else false
                            }
                            Key.Escape -> {
                                expanded = false
                                true
                            }
                            else -> false
                        }
                    } else false
                }
        )

        if (value.isNotBlank()) {
            val hintText = if (exactMatch != null) {
                "✓ ${I18nDictionary.t(ctx, "apps.videoface.autocomplete_match", "Immich: {name}").replace("{name}", exactMatch.optString("name", ""))}"
            } else if (topSuggestion != null) {
                "${topSuggestion.optString("name", "")} · ${I18nDictionary.t(ctx, "apps.videoface.autocomplete_hint", "Tab o Enter para completar")}"
            } else {
                I18nDictionary.t(ctx, "apps.videoface.autocomplete_no_match", "Sin coincidencia exacta en Immich")
            }
            Text(
                text = hintText,
                fontSize = 11.sp,
                color = if (exactMatch != null) Color(0xFF1E6B38) else MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                modifier = if (exactMatch == null && topSuggestion != null) {
                    Modifier.clickable { acceptSuggestion(topSuggestion) }
                } else Modifier
            )
        }

        if ((expanded || hasFocus) && suggestions.isNotEmpty()) {
            Surface(
                shape = RoundedCornerShape(12.dp),
                tonalElevation = 4.dp,
                shadowElevation = 3.dp,
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                modifier = Modifier.fillMaxWidth()
            ) {
                Column(modifier = Modifier.padding(vertical = 4.dp)) {
                    suggestions.forEach { p ->
                        val pid = p.optString("id", "")
                        val pname = p.optString("name", "")
                        val hasThumb = p.optBoolean("has_thumb", false)
                        if (pname.isNotBlank()) {
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clickable { acceptSuggestion(p) }
                                    .padding(horizontal = 10.dp, vertical = 6.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(8.dp)
                            ) {
                                VideoFaceAuthImage(
                                    apiService = apiService,
                                    activeUrl = activeUrl,
                                    path = "/api/videoface/person-thumb?person_id=${Uri.encode(pid)}",
                                    enabled = hasThumb && pid.isNotBlank(),
                                    contentDescription = pname,
                                    modifier = Modifier
                                        .size(28.dp)
                                        .clip(CircleShape),
                                    fallback = {
                                        Box(
                                            modifier = Modifier
                                                .fillMaxSize()
                                                .background(MaterialTheme.colorScheme.surfaceVariant),
                                            contentAlignment = Alignment.Center
                                        ) {
                                            Icon(
                                                imageVector = Icons.Filled.Person,
                                                contentDescription = pname,
                                                modifier = Modifier.size(16.dp),
                                                tint = MaterialTheme.colorScheme.onSurfaceVariant
                                            )
                                        }
                                    }
                                )
                                Text(
                                    text = pname,
                                    fontSize = 12.sp,
                                    fontWeight = FontWeight.Medium,
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis,
                                    modifier = Modifier.weight(1f)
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
internal fun VideoFaceGroupInspectorDialog(
    groupNo: Int,
    initialGroup: JSONObject?,
    apiService: ApiService,
    activeUrl: String,
    people: List<JSONObject>,
    assignValue: String,
    createNew: Boolean,
    busy: Boolean,
    onAssignValueChange: (String) -> Unit,
    onCreateNewChange: (Boolean) -> Unit,
    onAssign: suspend (String?) -> Boolean,
    onClustersDeleted: suspend () -> Unit = {},
    onToast: (String) -> Unit = {},
    onDismiss: () -> Unit
) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    var loading by remember(groupNo) { mutableStateOf(true) }
    var errorMsg by remember(groupNo) { mutableStateOf("") }
    var detailObj by remember(groupNo) { mutableStateOf<JSONObject?>(null) }
    var highlightedAid by remember(groupNo) { mutableStateOf<String?>(null) }
    var playingVideos by remember(groupNo) { mutableStateOf<Map<String, Boolean>>(emptyMap()) }
    var selectionMode by remember(groupNo) { mutableStateOf(false) }
    var selectedCids by remember(groupNo) { mutableStateOf<Set<Int>>(emptySet()) }
    var showDeleteConfirm by remember(groupNo) { mutableStateOf(false) }
    var deleting by remember(groupNo) { mutableStateOf(false) }
    val scrollState = rememberScrollState()

    suspend fun reloadGroupDetail() {
        loading = true
        errorMsg = ""
        val (res, code) = apiService.apiGetJson(activeUrl, "/api/videoface/group-detail?group_no=$groupNo", timeoutMs = 12000L)
        if (code == 200 && res != null && res.optBoolean("ok", false)) {
            detailObj = res
        } else {
            errorMsg = res?.optString("error")?.ifBlank { null }
                ?: I18nDictionary.t(ctx, "apps.videoface.modal_error", "No se pudo cargar el detalle del grupo.")
        }
        loading = false
    }

    LaunchedEffect(groupNo, activeUrl) {
        reloadGroupDetail()
    }

    val gMeta = detailObj?.optJSONObject("group") ?: initialGroup
    val clustersArr = detailObj?.optJSONArray("clusters")
    val videosArr = detailObj?.optJSONArray("videos")
    val clustersList = remember(detailObj) {
        buildList {
            if (clustersArr != null) {
                for (i in 0 until clustersArr.length()) {
                    clustersArr.optJSONObject(i)?.let { add(it) }
                }
            }
        }
    }
    val videosList = remember(detailObj) {
        buildList {
            if (videosArr != null) {
                for (i in 0 until videosArr.length()) {
                    videosArr.optJSONObject(i)?.let { add(it) }
                }
            }
        }
    }
    val repClusterId = gMeta?.optInt("rep_cluster_id", initialGroup?.optInt("cluster_id", 0) ?: 0) ?: 0
    val hasRepCrop = gMeta?.optBoolean("has_crop", initialGroup?.optBoolean("has_crop", false) == true) == true
    val videosCnt = gMeta?.optInt("videos_count", videosList.size) ?: videosList.size
    val clustersCnt = gMeta?.optInt("clusters_count", clustersList.size) ?: clustersList.size
    val obsCnt = gMeta?.optInt("observations", 0) ?: 0

    fun toggleCid(cid: Int) {
        if (cid <= 0) return
        selectedCids = if (cid in selectedCids) {
            selectedCids - cid
        } else {
            selectionMode = true
            selectedCids + cid
        }
    }

    if (showDeleteConfirm && selectedCids.isNotEmpty()) {
        val cnt = selectedCids.size
        val baseBody = I18nDictionary.t(
            ctx,
            "apps.videoface.delete_confirm_body",
            "Se eliminarán {count} cara(s) del grupo #{group}. No se asignarán al promocionar este grupo.",
            mapOf("count" to cnt, "group" to groupNo)
        )
        val fullBody = if (clustersList.isNotEmpty() && cnt >= clustersList.size) {
            baseBody + "\n\n" + I18nDictionary.t(
                ctx,
                "apps.videoface.delete_confirm_all_warn",
                "Has seleccionado todas las caras del grupo #{group}; el grupo completo se eliminará.",
                mapOf("group" to groupNo)
            )
        } else {
            baseBody
        }
        DestructiveConfirmDialog(
            title = I18nDictionary.t(ctx, "apps.videoface.delete_confirm_title", "¿Borrar caras erróneas?"),
            message = fullBody,
            confirmLabel = I18nDictionary.t(ctx, "apps.videoface.delete_selected_btn", "Borrar ({count})", mapOf("count" to cnt)),
            onConfirm = {
                val targetIds = selectedCids.toList().sorted()
                scope.launch {
                    deleting = true
                    val (r, code) = apiService.apiPostJson(
                        activeUrl,
                        "/api/videoface/action",
                        mapOf("action" to "delete_clusters", "group_no" to groupNo, "cluster_ids" to targetIds),
                        timeoutMs = 20000L
                    )
                    deleting = false
                    onToast(formatApiError(r, code, r?.optString("message")?.ifBlank { null } ?: I18nDictionary.t(ctx, "apps.videoface.action_ok", "Acción completada")))
                    if (code in 200..299 && r?.optBoolean("ok", false) == true) {
                        selectedCids = emptySet()
                        onClustersDeleted()
                        if (r.optBoolean("group_empty", false)) {
                            onDismiss()
                        } else {
                            reloadGroupDetail()
                        }
                    }
                }
            },
            onDismiss = { showDeleteConfirm = false }
        )
    }

    Dialog(
        onDismissRequest = onDismiss,
        properties = DialogProperties(usePlatformDefaultWidth = false)
    ) {
        Surface(
            shape = RoundedCornerShape(20.dp),
            tonalElevation = 6.dp,
            modifier = Modifier
                .fillMaxWidth(0.95f)
                .widthIn(max = 980.dp)
                .fillMaxHeight(0.92f)
        ) {
            Column(modifier = Modifier.fillMaxSize()) {
                // Cabecera
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 16.dp, vertical = 12.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    VideoFaceAuthImage(
                        apiService = apiService,
                        activeUrl = activeUrl,
                        path = "/api/videoface/crop?cluster_id=$repClusterId",
                        enabled = hasRepCrop && repClusterId > 0,
                        contentDescription = "Grupo #$groupNo",
                        modifier = Modifier
                            .size(48.dp)
                            .clip(RoundedCornerShape(10.dp))
                    )
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = I18nDictionary.t(ctx, "apps.videoface.group_label", "Grupo #{n}").replace("{n}", "$groupNo"),
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.Bold
                        )
                        Text(
                            text = I18nDictionary.t(
                                ctx,
                                "apps.videoface.modal_subtitle",
                                "{videos} vídeos · {clusters} caras agrupadas · {obs} apariciones"
                            )
                                .replace("{videos}", "$videosCnt")
                                .replace("{clusters}", "$clustersCnt")
                                .replace("{obs}", "$obsCnt"),
                            fontSize = 11.sp,
                            fontFamily = FontFamily.Monospace,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                    IconButton(onClick = onDismiss) {
                        Icon(Icons.Filled.Close, contentDescription = I18nDictionary.t(ctx, "apps.videoface.modal_close", "Cerrar"))
                    }
                }
                HorizontalDivider()

                // Contenido desplazable
                Column(
                    modifier = Modifier
                        .weight(1f)
                        .verticalScroll(scrollState)
                        .padding(14.dp),
                    verticalArrangement = Arrangement.spacedBy(14.dp)
                ) {
                    if (loading) {
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(vertical = 32.dp),
                            horizontalArrangement = Arrangement.Center,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            CircularProgressIndicator(modifier = Modifier.size(22.dp), strokeWidth = 2.dp)
                            Spacer(Modifier.width(10.dp))
                            Text(
                                text = I18nDictionary.t(ctx, "apps.videoface.modal_loading", "Cargando vídeos y caras agrupadas..."),
                                style = MaterialTheme.typography.bodySmall
                            )
                        }
                    } else if (errorMsg.isNotBlank()) {
                        Text(text = errorMsg, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
                    } else {
                        // Bloque 1: Todas las caras agrupadas + barra de selección múltiple para borrar erróneas
                        Text(
                            text = I18nDictionary.t(ctx, "apps.videoface.modal_faces_title", "Todas las caras agrupadas ({count})").replace("{count}", "${clustersList.size}"),
                            style = MaterialTheme.typography.labelLarge,
                            fontWeight = FontWeight.Bold
                        )
                        Text(
                            text = if (selectionMode) {
                                I18nDictionary.t(ctx, "apps.videoface.modal_faces_select_hint", "Marca una o varias caras erróneas para borrarlas juntas.")
                            } else {
                                I18nDictionary.t(ctx, "apps.videoface.modal_faces_hint", "Haz clic en una cara para resaltar su vídeo.")
                            },
                            fontSize = 11.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        if (clustersList.isNotEmpty()) {
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .horizontalScroll(rememberScrollState()),
                                horizontalArrangement = Arrangement.spacedBy(6.dp),
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                FilterChip(
                                    selected = selectionMode,
                                    onClick = {
                                        if (selectionMode) selectedCids = emptySet()
                                        selectionMode = !selectionMode
                                    },
                                    label = {
                                        Text(
                                            if (selectionMode) I18nDictionary.t(ctx, "apps.videoface.select_mode_done", "Cancelar selección")
                                            else I18nDictionary.t(ctx, "apps.videoface.select_mode_btn", "Seleccionar erróneas"),
                                            fontSize = 11.sp
                                        )
                                    }
                                )
                                if (selectionMode || selectedCids.isNotEmpty()) {
                                    TextButton(onClick = {
                                        selectionMode = true
                                        selectedCids = clustersList.mapNotNull { it.optInt("cluster_id", 0).takeIf { c -> c > 0 } }.toSet()
                                    }) {
                                        Text(I18nDictionary.t(ctx, "apps.videoface.select_all", "Todas"), fontSize = 11.sp)
                                    }
                                    TextButton(
                                        enabled = selectedCids.isNotEmpty(),
                                        onClick = { selectedCids = emptySet() }
                                    ) {
                                        Text(I18nDictionary.t(ctx, "apps.videoface.clear_selection", "Ninguna"), fontSize = 11.sp)
                                    }
                                    Button(
                                        enabled = selectedCids.isNotEmpty() && !deleting && !busy,
                                        colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.error),
                                        onClick = { showDeleteConfirm = true },
                                        contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp)
                                    ) {
                                        Icon(Icons.Filled.Delete, contentDescription = null, modifier = Modifier.size(14.dp))
                                        Spacer(Modifier.width(4.dp))
                                        Text(
                                            I18nDictionary.t(ctx, "apps.videoface.delete_selected_btn", "Borrar ({count})", mapOf("count" to selectedCids.size)),
                                            fontSize = 11.sp
                                        )
                                    }
                                }
                            }
                        }
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .horizontalScroll(rememberScrollState()),
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            clustersList.forEach { cl ->
                                val cid = cl.optInt("cluster_id", 0)
                                val aid = cl.optString("asset_id", "")
                                val clObs = cl.optInt("observations", 0)
                                val hasC = cl.optBoolean("has_crop", false)
                                val distTxt = if (!cl.isNull("best_distance")) String.format(" %.2f", cl.optDouble("best_distance")) else ""
                                val selected = highlightedAid == aid
                                val isChecked = cid in selectedCids
                                Surface(
                                    shape = RoundedCornerShape(10.dp),
                                    border = BorderStroke(
                                        width = if (isChecked || selected) 2.dp else 1.dp,
                                        color = when {
                                            isChecked -> MaterialTheme.colorScheme.error
                                            selected -> Color(0xFF1E6B38)
                                            else -> MaterialTheme.colorScheme.outlineVariant
                                        }
                                    ),
                                    modifier = Modifier
                                        .width(74.dp)
                                        .clickable {
                                            if (selectionMode) toggleCid(cid) else highlightedAid = aid
                                        }
                                ) {
                                    Box(modifier = Modifier.fillMaxWidth()) {
                                        Column(
                                            horizontalAlignment = Alignment.CenterHorizontally,
                                            modifier = Modifier.padding(4.dp)
                                        ) {
                                            VideoFaceAuthImage(
                                                apiService = apiService,
                                                activeUrl = activeUrl,
                                                path = "/api/videoface/crop?cluster_id=$cid",
                                                enabled = hasC && cid > 0,
                                                contentDescription = "#$cid",
                                                modifier = Modifier
                                                    .size(62.dp)
                                                    .clip(RoundedCornerShape(8.dp))
                                            )
                                            Text(
                                                text = "${clObs}×$distTxt",
                                                fontSize = 10.sp,
                                                fontFamily = FontFamily.Monospace,
                                                maxLines = 1
                                            )
                                        }
                                        IconButton(
                                            onClick = { toggleCid(cid) },
                                            modifier = Modifier
                                                .align(Alignment.TopEnd)
                                                .size(22.dp)
                                        ) {
                                            Icon(
                                                imageVector = if (isChecked) Icons.Filled.CheckCircle else Icons.Filled.RadioButtonUnchecked,
                                                contentDescription = I18nDictionary.t(ctx, "apps.videoface.select_mode_btn", "Seleccionar"),
                                                tint = if (isChecked) MaterialTheme.colorScheme.error else Color.White.copy(alpha = 0.85f),
                                                modifier = Modifier.size(16.dp)
                                            )
                                        }
                                    }
                                }
                            }
                        }

                        // Bloque 2: Vídeos donde se detectó
                        Text(
                            text = I18nDictionary.t(ctx, "apps.videoface.modal_videos_title", "Vídeos donde se detectó ({count})").replace("{count}", "${videosList.size}"),
                            style = MaterialTheme.typography.labelLarge,
                            fontWeight = FontWeight.Bold
                        )
                        videosList.forEach { v ->
                            val aid = v.optString("asset_id", "")
                            val fname = v.optString("filename", "").ifBlank {
                                I18nDictionary.t(ctx, "apps.videoface.video_unknown_name", "Vídeo sin nombre")
                            }
                            val durStr = vfFormatDuration(v.optLong("duration_ms", 0L))
                            val takenStr = v.optString("taken_at", "").take(16).replace("T", " ")
                            val locStr = v.optString("location", "")
                            val vObs = v.optInt("total_observations", 0)
                            val vClustersCount = v.optInt("clusters_count", 0)
                            val minDistStr = if (!v.isNull("min_distance")) " · dist ${String.format("%.3f", v.optDouble("min_distance"))}" else ""
                            val vClusters = v.optJSONArray("clusters")
                            val isHighlighted = highlightedAid == aid
                            val isPlaying = playingVideos[aid] == true

                            ElevatedCard(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .then(
                                        if (isHighlighted) Modifier.border(2.dp, Color(0xFF1E6B38), RoundedCornerShape(12.dp))
                                        else Modifier
                                    )
                            ) {
                                Column(Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                    if (isPlaying && aid.isNotBlank()) {
                                        NativeVideoFacePlayer(
                                            apiService = apiService,
                                            activeUrl = activeUrl,
                                            assetId = aid,
                                            onToast = onToast,
                                            onHide = { playingVideos = playingVideos + (aid to false) }
                                        )
                                    } else {
                                        Box(
                                            modifier = Modifier
                                                .fillMaxWidth()
                                                .height(160.dp)
                                                .clip(RoundedCornerShape(10.dp))
                                        ) {
                                            VideoFaceAuthImage(
                                                apiService = apiService,
                                                activeUrl = activeUrl,
                                                path = "/api/videoface/asset-thumb?asset_id=${Uri.encode(aid)}&size=thumbnail",
                                                enabled = aid.isNotBlank(),
                                                contentDescription = fname,
                                                modifier = Modifier.fillMaxSize()
                                            )
                                            if (durStr.isNotBlank()) {
                                                Surface(
                                                    color = Color.Black.copy(alpha = 0.72f),
                                                    shape = RoundedCornerShape(6.dp),
                                                    modifier = Modifier
                                                        .align(Alignment.BottomStart)
                                                        .padding(8.dp)
                                                ) {
                                                    Text(
                                                        text = durStr,
                                                        color = Color.White,
                                                        fontSize = 11.sp,
                                                        fontFamily = FontFamily.Monospace,
                                                        modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp)
                                                    )
                                                }
                                            }
                                            Button(
                                                onClick = { playingVideos = playingVideos + (aid to true) },
                                                modifier = Modifier
                                                    .align(Alignment.BottomEnd)
                                                    .padding(8.dp),
                                                contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp)
                                            ) {
                                                Icon(Icons.Filled.PlayArrow, contentDescription = null, modifier = Modifier.size(16.dp))
                                                Spacer(Modifier.width(4.dp))
                                                Text(I18nDictionary.t(ctx, "apps.videoface.video_play", "Reproducir vídeo"), fontSize = 12.sp)
                                            }
                                        }
                                    }

                                    Text(text = fname, fontWeight = FontWeight.SemiBold, fontSize = 13.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                    val metaLine = listOfNotNull(
                                        takenStr.ifBlank { null },
                                        locStr.ifBlank { null }
                                    ).joinToString(" · ")
                                    if (metaLine.isNotBlank()) {
                                        Text(text = metaLine, fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                    }
                                    Text(
                                        text = "${I18nDictionary.t(ctx, "apps.videoface.video_obs", "{obs} apariciones").replace("{obs}", "$vObs")} · ${I18nDictionary.t(ctx, "apps.videoface.video_faces_badge", "{count} caras").replace("{count}", "$vClustersCount")}$minDistStr",
                                        fontSize = 11.sp,
                                        fontFamily = FontFamily.Monospace,
                                        color = Color(0xFF1E6B38)
                                    )
                                    if (vClusters != null && vClusters.length() > 0) {
                                        val vidCids = buildList {
                                            for (ci in 0 until vClusters.length()) {
                                                val c = vClusters.optJSONObject(ci)?.optInt("cluster_id", 0) ?: 0
                                                if (c > 0) add(c)
                                            }
                                        }
                                        val allVidChecked = vidCids.isNotEmpty() && vidCids.all { it in selectedCids }
                                        Row(
                                            modifier = Modifier
                                                .fillMaxWidth()
                                                .horizontalScroll(rememberScrollState()),
                                            horizontalArrangement = Arrangement.spacedBy(6.dp)
                                        ) {
                                            for (ci in 0 until vClusters.length()) {
                                                val vc = vClusters.optJSONObject(ci) ?: continue
                                                val vcid = vc.optInt("cluster_id", 0)
                                                val vcObs = vc.optInt("observations", 0)
                                                val vcChecked = vcid in selectedCids
                                                Column(
                                                    horizontalAlignment = Alignment.CenterHorizontally,
                                                    modifier = Modifier
                                                        .clip(RoundedCornerShape(8.dp))
                                                        .border(
                                                            width = if (vcChecked) 2.dp else 0.dp,
                                                            color = if (vcChecked) MaterialTheme.colorScheme.error else Color.Transparent,
                                                            shape = RoundedCornerShape(8.dp)
                                                        )
                                                        .clickable { toggleCid(vcid) }
                                                        .padding(2.dp)
                                                ) {
                                                    VideoFaceAuthImage(
                                                        apiService = apiService,
                                                        activeUrl = activeUrl,
                                                        path = "/api/videoface/crop?cluster_id=$vcid",
                                                        enabled = vc.optBoolean("has_crop", false) && vcid > 0,
                                                        contentDescription = "#$vcid",
                                                        modifier = Modifier
                                                            .size(44.dp)
                                                            .clip(RoundedCornerShape(6.dp))
                                                    )
                                                    Text("${vcObs}×", fontSize = 9.sp, fontFamily = FontFamily.Monospace)
                                                }
                                            }
                                        }
                                        if (vidCids.isNotEmpty()) {
                                            OutlinedButton(
                                                onClick = {
                                                    selectedCids = if (allVidChecked) {
                                                        selectedCids - vidCids.toSet()
                                                    } else {
                                                        selectionMode = true
                                                        selectedCids + vidCids
                                                    }
                                                },
                                                contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp)
                                            ) {
                                                Icon(Icons.Filled.CheckCircle, contentDescription = null, modifier = Modifier.size(14.dp))
                                                Spacer(Modifier.width(4.dp))
                                                Text(
                                                    if (allVidChecked) I18nDictionary.t(ctx, "apps.videoface.unselect_video_faces", "Desmarcar vídeo")
                                                    else I18nDictionary.t(ctx, "apps.videoface.select_video_faces", "Marcar caras del vídeo"),
                                                    fontSize = 11.sp
                                                )
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                // Pie fijo con autocompletado y botón Asignar
                HorizontalDivider()
                val modalSuggestedArr = gMeta?.optJSONArray("suggested_candidates")
                    ?: initialGroup?.optJSONArray("suggested_candidates")
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 14.dp, vertical = 10.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    if (modalSuggestedArr != null && modalSuggestedArr.length() > 0) {
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .horizontalScroll(rememberScrollState()),
                            horizontalArrangement = Arrangement.spacedBy(6.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Icon(
                                Icons.Filled.AutoAwesome,
                                contentDescription = null,
                                modifier = Modifier.size(14.dp),
                                tint = MaterialTheme.colorScheme.primary
                            )
                            for (si in 0 until modalSuggestedArr.length()) {
                                val sc = modalSuggestedArr.optJSONObject(si) ?: continue
                                val cName = sc.optString("person_name").trim()
                                val cPct = sc.optInt("similarity_pct", 0)
                                val cConf = sc.optString("confidence", "low")
                                if (cName.isEmpty()) continue
                                val chipColor = when (cConf) {
                                    "high" -> com.cminewar.recursoscockpit.theme.LocalCockpitPalette.current.ok
                                    "medium" -> com.cminewar.recursoscockpit.theme.LocalCockpitPalette.current.warn
                                    else -> MaterialTheme.colorScheme.onSurfaceVariant
                                }
                                AssistChip(
                                    onClick = {
                                        onAssignValueChange(cName)
                                        onCreateNewChange(false)
                                    },
                                    label = {
                                        Text("$cName · $cPct%", fontSize = 11.sp, color = chipColor)
                                    }
                                )
                            }
                        }
                    }
                    Text(
                        text = I18nDictionary.t(ctx, "apps.videoface.modal_assign_title", "Confirmar y asignar este grupo"),
                        fontSize = 11.sp,
                        fontWeight = FontWeight.SemiBold
                    )
                    ImmichPersonAutocompleteField(
                        value = assignValue,
                        people = people,
                        apiService = apiService,
                        activeUrl = activeUrl,
                        placeholder = I18nDictionary.t(ctx, "apps.videoface.person_placeholder", "Nombre de persona en Immich..."),
                        onValueChange = onAssignValueChange,
                        onSubmit = { resolvedName ->
                            scope.launch {
                                if (onAssign(resolvedName)) onDismiss()
                            }
                        }
                    )
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.SpaceBetween
                    ) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Checkbox(checked = createNew, onCheckedChange = onCreateNewChange)
                            Text(
                                text = I18nDictionary.t(ctx, "apps.videoface.create_new_person", "Crear nueva si no existe"),
                                fontSize = 12.sp
                            )
                        }
                        Button(
                            enabled = !busy && (assignValue.isNotBlank() || createNew),
                            onClick = {
                                scope.launch {
                                    val resolved = vfResolveImmichName(assignValue, people)
                                    if (onAssign(resolved.ifBlank { null })) onDismiss()
                                }
                            }
                        ) {
                            Icon(Icons.Filled.PersonAdd, contentDescription = null, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(6.dp))
                            Text(I18nDictionary.t(ctx, "apps.videoface.btn_assign", "Asignar"))
                        }
                    }
                }
            }
        }
    }
}

@Composable
internal fun NativeVideoFaceSection(
    apiService: ApiService,
    activeUrl: String,
    summaryFallback: JSONObject?,
    isDark: Boolean,
    onToast: (String) -> Unit
) {
    val ctx = LocalContext.current
    val lifecycleOwner = LocalLifecycleOwner.current
    val scope = rememberCoroutineScope()

    var statusPayload by remember(activeUrl) { mutableStateOf<JSONObject?>(null) }
    var loadingStatus by remember(activeUrl) { mutableStateOf(false) }
    var busyAction by remember { mutableStateOf(false) }
    var assignInputs by remember { mutableStateOf<Map<Int, String>>(emptyMap()) }
    var createNewFlags by remember { mutableStateOf<Map<Int, Boolean>>(emptyMap()) }
    var bulkMode by remember { mutableStateOf(false) }
    var bulkSelected by remember { mutableStateOf<Set<Int>>(emptySet()) }
    var bulkFillName by remember { mutableStateOf("") }
    var bulkFillCreateNew by remember { mutableStateOf(false) }
    var inspectGroupNo by remember { mutableStateOf<Int?>(null) }
    var showTechnical by remember { mutableStateOf(false) }
    var elapsedDriftSec by remember { mutableStateOf(0) }
    var prevBatchRunning by remember { mutableStateOf(false) }

    suspend fun reloadStatus(silent: Boolean = false) {
        if (activeUrl.isBlank()) return
        if (!silent) loadingStatus = true
        val (res, code) = apiService.apiGetJson(activeUrl, "/api/videoface/status", timeoutMs = 12000L)
        if (code == 200 && res != null && res.optBoolean("ok", false)) {
            statusPayload = res
        }
        if (!silent) loadingStatus = false
    }

    LaunchedEffect(activeUrl) {
        reloadStatus(silent = false)
    }

    val summary = summaryFallback ?: statusPayload?.optJSONObject("summary")
    val vfInstalled = summary?.optBoolean("installed", false) == true
    val spObj = summary?.optJSONObject("scan_progress") ?: statusPayload?.optJSONObject("summary")?.optJSONObject("scan_progress")
    val ruObj = summary?.optJSONObject("resource_usage") ?: statusPayload?.optJSONObject("summary")?.optJSONObject("resource_usage")
    val vfBatchNow = summary?.optBoolean("batch_running", false) == true
    val vfSvcNow = summary?.optBoolean("service_active", false) == true
    val scanActiveNow = (spObj?.optBoolean("active", false) == true) || vfBatchNow || vfSvcNow

    LaunchedEffect(prevBatchRunning, vfBatchNow) {
        if (prevBatchRunning && !vfBatchNow) {
            reloadStatus(silent = true)
        }
        prevBatchRunning = vfBatchNow
    }

    LaunchedEffect(scanActiveNow, spObj?.optDouble("updated_at", 0.0)) {
        elapsedDriftSec = 0
        if (!scanActiveNow) return@LaunchedEffect
        lifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
            while (true) {
                delay(1000L)
                elapsedDriftSec += 1
            }
        }
    }

    LaunchedEffect(activeUrl, vfInstalled, scanActiveNow) {
        if (!vfInstalled || !scanActiveNow || activeUrl.isBlank()) return@LaunchedEffect
        lifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
            while (true) {
                delay(3000L)
                reloadStatus(silent = true)
            }
        }
    }

    suspend fun runVfAction(payload: Map<String, Any?>): Boolean {
        if (activeUrl.isBlank()) return false
        busyAction = true
        val reqTimeout = if (payload["action"] == "promote_batch") 300_000L else 20_000L
        return try {
            val (r, code) = apiService.apiPostJson(activeUrl, "/api/videoface/action", payload, timeoutMs = reqTimeout)
            onToast(formatApiError(r, code, r?.optString("message")?.ifBlank { null } ?: I18nDictionary.t(ctx, "apps.videoface.action_ok", "Acción completada")))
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

    suspend fun runVfBatchPromote(assignments: List<Map<String, Any?>>) {
        if (activeUrl.isBlank() || assignments.isEmpty()) return
        busyAction = true
        try {
            val payload = mapOf("action" to "promote_batch", "assignments" to assignments)
            val (r, code) = apiService.apiPostJson(activeUrl, "/api/videoface/action", payload, timeoutMs = 300_000L)
            val appliedArr = r?.optJSONArray("applied_groups")
            val appliedSet = buildSet {
                if (appliedArr != null) {
                    for (i in 0 until appliedArr.length()) {
                        val g = appliedArr.optInt(i, 0)
                        if (g > 0) add(g)
                    }
                } else if (code in 200..299) {
                    assignments.forEach { (it["group_no"] as? Number)?.toInt()?.let { g -> add(g) } }
                }
            }
            if (appliedSet.isNotEmpty()) {
                assignInputs = assignInputs - appliedSet
                createNewFlags = createNewFlags - appliedSet
                bulkSelected = bulkSelected - appliedSet
            }
            val appliedCnt = r?.optInt("applied_count", appliedSet.size) ?: appliedSet.size
            val failedCnt = r?.optInt("failed_count", 0) ?: 0
            if (appliedCnt > 0 && failedCnt > 0) {
                onToast(
                    I18nDictionary.t(
                        ctx,
                        "apps.videoface.bulk_partial_warn",
                        "Se aplicaron {applied} grupo(s) y fallaron {failed}.",
                        mapOf("applied" to appliedCnt, "failed" to failedCnt)
                    )
                )
            } else {
                onToast(
                    formatApiError(
                        r,
                        code,
                        r?.optString("message")?.ifBlank { null }
                            ?: I18nDictionary.t(ctx, "apps.videoface.action_ok", "Acción completada")
                    )
                )
            }
            reloadStatus(silent = true)
        } finally {
            busyAction = false
        }
    }

    val peopleList = remember(statusPayload) {
        val arr = statusPayload?.optJSONArray("people")
        buildList {
            if (arr != null) {
                for (i in 0 until arr.length()) {
                    arr.optJSONObject(i)?.let { add(it) }
                }
            }
        }
    }
    val groupsList = remember(statusPayload) {
        val arr = statusPayload?.optJSONArray("groups")
        buildList {
            if (arr != null) {
                for (i in 0 until arr.length()) {
                    arr.optJSONObject(i)?.let { add(it) }
                }
            }
        }
    }
    val runsList = remember(statusPayload) {
        val arr = statusPayload?.optJSONArray("runs")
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
                    val line = arr.optString(i, "")
                    if (line.isNotBlank()) add(line)
                }
            }
        }
    }
    val snapshotsCount = statusPayload?.optJSONArray("history_snapshots")?.length() ?: 0

    inspectGroupNo?.let { gno ->
        VideoFaceGroupInspectorDialog(
            groupNo = gno,
            initialGroup = groupsList.firstOrNull { it.optInt("group_no", 0) == gno },
            apiService = apiService,
            activeUrl = activeUrl,
            people = peopleList,
            assignValue = assignInputs[gno] ?: "",
            createNew = createNewFlags[gno] == true,
            busy = busyAction,
            onAssignValueChange = { next -> assignInputs = assignInputs + (gno to next) },
            onCreateNewChange = { chk -> createNewFlags = createNewFlags + (gno to chk) },
            onAssign = { forced ->
                val targetName = (forced ?: assignInputs[gno] ?: "").trim()
                val cNew = createNewFlags[gno] == true
                if (targetName.isEmpty() && !cNew) false
                else runVfAction(mapOf("action" to "promote", "group_no" to gno, "person_name" to targetName, "create_new" to cNew))
            },
            onClustersDeleted = { reloadStatus() },
            onToast = onToast,
            onDismiss = { inspectGroupNo = null }
        )
    }

    ElevatedCard(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    I18nDictionary.t(ctx, "apps.videoface.title", "Reconocimiento Facial en Vídeos (ImmichVideoFace)"),
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.Bold,
                    modifier = Modifier.weight(1f)
                )
                IconButton(enabled = !loadingStatus, onClick = { scope.launch { reloadStatus() } }) {
                    Icon(Icons.Filled.Refresh, contentDescription = I18nDictionary.t(ctx, "apps.videoface.btn_refresh", "Actualizar"))
                }
            }

            if (!vfInstalled) {
                Text(
                    I18nDictionary.t(ctx, "apps.videoface.not_installed", "ImmichVideoFace no está instalado en este servidor."),
                    style = MaterialTheme.typography.bodySmall
                )
            } else {
                val vfActive = summary?.optBoolean("service_active", false) == true
                val vfBatch = summary?.optBoolean("batch_running", false) == true
                val vfImmich = summary?.optBoolean("immich_online", false) == true
                val vfModel = summary?.optString("model", "")?.trim() ?: ""
                val vfRecalc = summary?.optInt("immich_face_jobs_pending", 0) ?: 0
                val pendingWrites = summary?.optInt("pending_writes", 0) ?: 0
                val vfStateLabel = when {
                    vfBatch -> I18nDictionary.t(ctx, "apps.videoface.status_scanning", "Escaneando lote")
                    vfActive -> I18nDictionary.t(ctx, "apps.videoface.status_active", "Activo")
                    else -> I18nDictionary.t(ctx, "apps.videoface.status_inactive", "Detenido")
                }

                InfoMetricRow(
                    vfStateLabel,
                    if (vfImmich) I18nDictionary.t(ctx, "apps.videoface.immich_online", "Immich conectado")
                    else I18nDictionary.t(ctx, "apps.videoface.immich_offline", "Immich desconectado")
                )
                if (vfModel.isNotEmpty()) {
                    InfoMetricRow(
                        "IA",
                        "$vfModel · ${summary?.optInt("max_long_edge", 1920) ?: 1920}px · ${summary?.optDouble("min_fps", 15.0) ?: 15.0} fps · det ${summary?.optInt("det_size", 1280) ?: 1280}"
                    )
                }
                if (vfRecalc > 0) {
                    Text(
                        text = I18nDictionary.t(ctx, "apps.videoface.immich_recalculating", "Recalculando fotos ($vfRecalc)").replace("{count}", "$vfRecalc"),
                        fontSize = 11.sp,
                        color = if (isDark) Color(0xFFFBBF24) else Color(0xFFB45309)
                    )
                }

                InfoMetricRow(I18nDictionary.t(ctx, "apps.videoface.kpi_scanned", "Vídeos escaneados"), "${summary?.optInt("scanned_videos", 0) ?: 0}")
                InfoMetricRow(I18nDictionary.t(ctx, "apps.videoface.kpi_faces", "Caras confirmadas"), "${summary?.optInt("written_faces", 0) ?: 0}")
                InfoMetricRow(I18nDictionary.t(ctx, "apps.videoface.kpi_groups", "Grupos pendientes"), "${summary?.optInt("unmatched_groups", 0) ?: 0}")
                InfoMetricRow(I18nDictionary.t(ctx, "apps.videoface.kpi_runs", "Ejecuciones"), "${summary?.optInt("total_runs", 0) ?: 0}")

                // Progreso en vivo del escaneo + Consumo de recursos (Material 3 / TV focusable)
                if (spObj != null || ruObj != null) {
                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        color = MaterialTheme.colorScheme.surfaceContainerLow
                    ) {
                        Column(
                            modifier = Modifier.padding(12.dp),
                            verticalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            if (spObj != null) {
                                val spActive = spObj.optBoolean("active", false)
                                val totalV = if (!spObj.isNull("total_videos")) spObj.optInt("total_videos", 0) else null
                                val procV = spObj.optInt("processed_videos", summary?.optInt("scanned_videos", 0) ?: 0)
                                val remV = if (!spObj.isNull("remaining_videos")) spObj.optInt("remaining_videos", 0) else null
                                val pctV = if (!spObj.isNull("progress_pct")) spObj.optDouble("progress_pct", 0.0).coerceIn(0.0, 100.0) else null
                                val failV = spObj.optInt("failed_videos", 0)
                                val elapSec = spObj.optDouble("elapsed_sec", 0.0).let { base -> if (spActive) base + elapsedDriftSec else base }
                                val etaSec = if (!spObj.isNull("eta_sec")) spObj.optDouble("eta_sec", 0.0) else null
                                val vpm = if (!spObj.isNull("videos_per_min")) spObj.optDouble("videos_per_min", 0.0) else null
                                val spv = if (!spObj.isNull("sec_per_video")) spObj.optDouble("sec_per_video", 0.0) else null
                                val fps = if (!spObj.isNull("frames_per_sec")) spObj.optDouble("frames_per_sec", 0.0) else null
                                val curFile = spObj.optString("current_filename", "").trim()
                                val modeRaw = spObj.optString("mode", "")

                                val stateTxt = when {
                                    remV == 0 && totalV != null -> I18nDictionary.t(ctx, "apps.videoface.progress_state_done", "Biblioteca al día")
                                    spActive -> I18nDictionary.t(ctx, "apps.videoface.progress_state_scanning", "Escaneando vídeos")
                                    else -> I18nDictionary.t(ctx, "apps.videoface.progress_state_paused", "Pendiente de escanear")
                                }
                                val modeTxt = when (modeRaw) {
                                    "batch" -> I18nDictionary.t(ctx, "apps.videoface.progress_mode_batch", "Lote manual")
                                    "daemon" -> I18nDictionary.t(ctx, "apps.videoface.progress_mode_daemon", "Servicio automático")
                                    else -> ""
                                }

                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.SpaceBetween,
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    Text(
                                        text = I18nDictionary.t(ctx, "apps.videoface.progress_title", "Progreso del escaneo"),
                                        style = MaterialTheme.typography.labelLarge,
                                        fontWeight = FontWeight.Bold,
                                        modifier = Modifier.weight(1f)
                                    )
                                    Text(
                                        text = if (modeTxt.isNotEmpty()) "$stateTxt · $modeTxt" else stateTxt,
                                        style = MaterialTheme.typography.labelSmall,
                                        color = if (spActive) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                }

                                if (curFile.isNotEmpty()) {
                                    Text(
                                        text = I18nDictionary.t(ctx, "apps.videoface.progress_current_file", "Analizando: {name}", mapOf("name" to curFile)),
                                        fontSize = 11.sp,
                                        fontFamily = FontFamily.Monospace,
                                        maxLines = 1,
                                        overflow = TextOverflow.Ellipsis,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                }

                                if (pctV != null) {
                                    Row(
                                        modifier = Modifier.fillMaxWidth(),
                                        verticalAlignment = Alignment.CenterVertically,
                                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                                    ) {
                                        LinearProgressIndicator(
                                            progress = { (pctV / 100.0).toFloat() },
                                            modifier = Modifier.weight(1f).height(7.dp).clip(RoundedCornerShape(4.dp)),
                                            color = MaterialTheme.colorScheme.primary
                                        )
                                        Text(
                                            text = String.format(Locale.ROOT, "%.1f%%", pctV),
                                            fontSize = 11.sp,
                                            fontFamily = FontFamily.Monospace,
                                            fontWeight = FontWeight.Bold,
                                            color = MaterialTheme.colorScheme.primary
                                        )
                                    }
                                }

                                val doneTxt = if (totalV != null) "$procV / $totalV" else "$procV"
                                val etaTxt = when {
                                    remV == 0 && totalV != null -> I18nDictionary.t(ctx, "apps.videoface.progress_eta_done", "Completado")
                                    etaSec != null && etaSec > 0.0 -> formatVfDurationSec(etaSec)
                                    else -> I18nDictionary.t(ctx, "apps.videoface.progress_eta_calculating", "Calculando…")
                                }
                                val spdTxt = when {
                                    vpm != null && vpm >= 1.0 -> I18nDictionary.t(ctx, "apps.videoface.progress_speed_vpm", "{val} víd/min", mapOf("val" to String.format(Locale.ROOT, "%.1f", vpm)))
                                    spv != null && spv > 0.0 -> I18nDictionary.t(ctx, "apps.videoface.progress_speed_spv", "{val} s/vídeo", mapOf("val" to String.format(Locale.ROOT, "%.1f", spv)))
                                    vpm != null && vpm > 0.0 -> I18nDictionary.t(ctx, "apps.videoface.progress_speed_vpm", "{val} víd/min", mapOf("val" to String.format(Locale.ROOT, "%.2f", vpm)))
                                    else -> "—"
                                }
                                val spdFull = if (fps != null && fps > 0.0) "$spdTxt · ${String.format(Locale.ROOT, "%.1f", fps)} fps" else spdTxt

                                InfoMetricRow(
                                    I18nDictionary.t(ctx, "apps.videoface.progress_done", "Vídeos hechos"),
                                    if (failV > 0) "$doneTxt (${I18nDictionary.t(ctx, "apps.videoface.progress_failed_sub", "{count} con error", mapOf("count" to failV))})" else doneTxt
                                )
                                InfoMetricRow(I18nDictionary.t(ctx, "apps.videoface.progress_remaining", "Faltantes"), remV?.toString() ?: "—")
                                InfoMetricRow(I18nDictionary.t(ctx, "apps.videoface.progress_elapsed", "Transcurrido"), if (spActive || elapSec > 0.0) formatVfDurationSec(elapSec) else "—")
                                InfoMetricRow(I18nDictionary.t(ctx, "apps.videoface.progress_eta", "Estimado restante"), etaTxt)
                                InfoMetricRow(I18nDictionary.t(ctx, "apps.videoface.progress_speed", "Velocidad"), spdFull)
                            }

                            if (ruObj != null) {
                                if (spObj != null) HorizontalDivider(modifier = Modifier.padding(vertical = 2.dp))
                                val resActive = ruObj.optBoolean("active", false)
                                val pidsCnt = ruObj.optInt("pids_count", 0)
                                val tasksCnt = ruObj.optInt("tasks_count", 0)
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.SpaceBetween,
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    Text(
                                        text = I18nDictionary.t(ctx, "apps.videoface.res_title", "Consumo de recursos"),
                                        style = MaterialTheme.typography.labelMedium,
                                        fontWeight = FontWeight.Bold
                                    )
                                    Text(
                                        text = if (resActive) {
                                            I18nDictionary.t(ctx, "apps.videoface.res_tasks", "{procs} proc · {tasks} hilos", mapOf("procs" to pidsCnt, "tasks" to tasksCnt))
                                        } else {
                                            I18nDictionary.t(ctx, "apps.videoface.res_idle", "Sin consumo activo")
                                        },
                                        fontSize = 10.sp,
                                        fontFamily = FontFamily.Monospace,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                }

                                val cpuNorm = ruObj.optDouble("cpu_norm_pct", 0.0).coerceIn(0.0, 100.0)
                                val cpuRaw = ruObj.optDouble("cpu_pct", 0.0).coerceAtLeast(0.0)
                                val ramMb = ruObj.optDouble("ram_mb", 0.0).coerceAtLeast(0.0)
                                val ramLim = if (!ruObj.isNull("ram_limit_mb")) ruObj.optDouble("ram_limit_mb", 0.0)
                                    else if (!ruObj.isNull("ram_total_mb")) ruObj.optDouble("ram_total_mb", 0.0) else null
                                val ramPct = ruObj.optDouble("ram_pct", 0.0).coerceIn(0.0, 100.0)
                                val gpuAvail = ruObj.optBoolean("gpu_available", false) || !ruObj.isNull("gpu_util_pct")
                                val gpuPct = ruObj.optDouble("gpu_util_pct", 0.0).coerceIn(0.0, 100.0)
                                val vramMb = ruObj.optDouble("vram_mb", 0.0).coerceAtLeast(0.0)
                                val vramTot = if (!ruObj.isNull("vram_total_mb")) ruObj.optDouble("vram_total_mb", 0.0) else null
                                val vramPct = ruObj.optDouble("vram_pct", 0.0).coerceIn(0.0, 100.0)

                                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                                Text(I18nDictionary.t(ctx, "apps.videoface.res_cpu", "CPU"), fontSize = 10.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                                Text(
                                                    "${String.format(Locale.ROOT, "%.1f", cpuNorm)}% (${String.format(Locale.ROOT, "%.0f", cpuRaw)}%)",
                                                    fontSize = 10.sp,
                                                    fontFamily = FontFamily.Monospace,
                                                    fontWeight = FontWeight.SemiBold
                                                )
                                            }
                                            LinearProgressIndicator(
                                                progress = { (cpuNorm / 100.0).toFloat() },
                                                modifier = Modifier.fillMaxWidth().height(5.dp).clip(RoundedCornerShape(3.dp)),
                                                color = vfResProgressColor(cpuNorm)
                                            )
                                        }
                                        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                                Text(I18nDictionary.t(ctx, "apps.videoface.res_ram", "RAM"), fontSize = 10.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                                Text(
                                                    if (ramLim != null && ramLim > 0.0) "${formatVfMemMb(ramMb)} / ${formatVfMemMb(ramLim)}" else formatVfMemMb(ramMb),
                                                    fontSize = 10.sp,
                                                    fontFamily = FontFamily.Monospace,
                                                    fontWeight = FontWeight.SemiBold
                                                )
                                            }
                                            LinearProgressIndicator(
                                                progress = { (ramPct / 100.0).toFloat() },
                                                modifier = Modifier.fillMaxWidth().height(5.dp).clip(RoundedCornerShape(3.dp)),
                                                color = vfResProgressColor(ramPct)
                                            )
                                        }
                                    }
                                    if (gpuAvail) {
                                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                                                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                                    Text(I18nDictionary.t(ctx, "apps.videoface.res_gpu", "GPU"), fontSize = 10.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                                    Text(
                                                        "${String.format(Locale.ROOT, "%.0f", gpuPct)}%",
                                                        fontSize = 10.sp,
                                                        fontFamily = FontFamily.Monospace,
                                                        fontWeight = FontWeight.SemiBold
                                                    )
                                                }
                                                LinearProgressIndicator(
                                                    progress = { (gpuPct / 100.0).toFloat() },
                                                    modifier = Modifier.fillMaxWidth().height(5.dp).clip(RoundedCornerShape(3.dp)),
                                                    color = vfResProgressColor(gpuPct)
                                                )
                                            }
                                            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                                                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                                    Text(I18nDictionary.t(ctx, "apps.videoface.res_vram", "VRAM"), fontSize = 10.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                                    Text(
                                                        if (vramTot != null && vramTot > 0.0) "${formatVfMemMb(vramMb)} / ${formatVfMemMb(vramTot)}" else formatVfMemMb(vramMb),
                                                        fontSize = 10.sp,
                                                        fontFamily = FontFamily.Monospace,
                                                        fontWeight = FontWeight.SemiBold
                                                    )
                                                }
                                                LinearProgressIndicator(
                                                    progress = { (vramPct / 100.0).toFloat() },
                                                    modifier = Modifier.fillMaxWidth().height(5.dp).clip(RoundedCornerShape(3.dp)),
                                                    color = vfResProgressColor(vramPct)
                                                )
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                // Botonera de control
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .horizontalScroll(rememberScrollState()),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Button(
                        enabled = !busyAction,
                        onClick = { scope.launch { runVfAction(mapOf("action" to if (vfActive) "stop" else "start")) } }
                    ) {
                        Text(
                            if (vfActive) I18nDictionary.t(ctx, "apps.videoface.btn_stop", "Detener servicio")
                            else I18nDictionary.t(ctx, "apps.videoface.btn_start", "Iniciar servicio")
                        )
                    }
                    OutlinedButton(
                        enabled = !busyAction,
                        onClick = { scope.launch { runVfAction(mapOf("action" to "restart")) } }
                    ) {
                        Text(I18nDictionary.t(ctx, "apps.videoface.btn_restart", "Reiniciar"))
                    }
                    OutlinedButton(
                        enabled = !busyAction && !vfBatch,
                        onClick = { scope.launch { runVfAction(mapOf("action" to "scan_batch", "limit" to 10)) } }
                    ) {
                        Text(I18nDictionary.t(ctx, "apps.videoface.btn_scan_batch", "Escanear lote"))
                    }
                    if (pendingWrites > 0) {
                        Button(
                            enabled = !busyAction,
                            onClick = { scope.launch { runVfAction(mapOf("action" to "commit")) } }
                        ) {
                            Text(I18nDictionary.t(ctx, "apps.videoface.btn_commit", "Aplicar pendientes"))
                        }
                    }
                    OutlinedButton(
                        enabled = !busyAction,
                        onClick = { scope.launch { runVfAction(mapOf("action" to "check")) } }
                    ) {
                        Text(I18nDictionary.t(ctx, "apps.videoface.btn_check", "Comprobar"))
                    }
                }

                // Grupos faciales pendientes de asignar (lista completa + nombrado masivo por lote)
                val pendingAssignments = remember(groupsList, assignInputs, createNewFlags) {
                    buildList {
                        for (grp in groupsList) {
                            val gno = grp.optInt("group_no", 0)
                            if (gno <= 0) continue
                            val pname = (assignInputs[gno] ?: "").trim()
                            val cNew = createNewFlags[gno] == true
                            if (pname.isNotEmpty() || cNew) {
                                add(
                                    mapOf<String, Any?>(
                                        "group_no" to gno,
                                        "person_name" to pname,
                                        "create_new" to cNew
                                    )
                                )
                            }
                        }
                    }
                }

                HorizontalDivider()
                val fillableSuggested = remember(groupsList, assignInputs, createNewFlags) {
                    buildList {
                        groupsList.forEach { grp ->
                            val gno = grp.optInt("group_no", 0)
                            if (gno <= 0) return@forEach
                            val cur = (assignInputs[gno] ?: "").trim()
                            if (cur.isNotEmpty() || createNewFlags[gno] == true) return@forEach
                            val arr = grp.optJSONArray("suggested_candidates")
                            val top = if (arr != null && arr.length() > 0) arr.optJSONObject(0) else grp.optJSONObject("suggested_person")
                            if (top != null) {
                                val conf = top.optString("confidence", "")
                                val cname = top.optString("person_name", "").trim()
                                if ((conf == "high" || conf == "medium") && cname.isNotEmpty()) {
                                    add(gno to cname)
                                }
                            }
                        }
                    }
                }
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = "${I18nDictionary.t(ctx, "apps.videoface.groups_title", "Grupos faciales pendientes de asignar")} (${groupsList.size})",
                        style = MaterialTheme.typography.labelLarge,
                        fontWeight = FontWeight.Bold,
                        modifier = Modifier.weight(1f)
                    )
                    if (groupsList.isNotEmpty()) {
                        FilterChip(
                            selected = bulkMode,
                            enabled = !busyAction,
                            onClick = { bulkMode = !bulkMode },
                            label = {
                                Text(
                                    if (bulkMode) I18nDictionary.t(ctx, "apps.videoface.bulk_mode_exit", "Salir de lote")
                                    else I18nDictionary.t(ctx, "apps.videoface.bulk_mode_btn", "Nombrar varias"),
                                    fontSize = 12.sp
                                )
                            },
                            leadingIcon = {
                                Icon(
                                    imageVector = if (bulkMode) Icons.Filled.CheckCircle else Icons.Filled.Groups,
                                    contentDescription = null,
                                    modifier = Modifier.size(16.dp)
                                )
                            }
                        )
                    }
                }

                if (fillableSuggested.isNotEmpty()) {
                    OutlinedButton(
                        enabled = !busyAction,
                        onClick = {
                            val nextInputs = assignInputs.toMutableMap()
                            val nextFlags = createNewFlags.toMutableMap()
                            fillableSuggested.forEach { (gno, cname) ->
                                if (nextInputs[gno].isNullOrBlank()) nextInputs[gno] = cname
                                nextFlags[gno] = false
                            }
                            assignInputs = nextInputs
                            createNewFlags = nextFlags
                            bulkMode = true
                        },
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Icon(Icons.Filled.AutoAwesome, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(6.dp))
                        Text(
                            I18nDictionary.t(
                                ctx,
                                "apps.videoface.bulk_fill_suggested",
                                "Rellenar sugeridos ({count})",
                                mapOf("count" to fillableSuggested.size)
                            ),
                            fontSize = 12.sp
                        )
                    }
                }

                if (pendingAssignments.isNotEmpty()) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Button(
                            enabled = !busyAction,
                            modifier = Modifier.weight(1f),
                            onClick = { scope.launch { runVfBatchPromote(pendingAssignments) } }
                        ) {
                            Icon(Icons.Filled.CheckCircle, contentDescription = null, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(6.dp))
                            Text(
                                if (busyAction) {
                                    I18nDictionary.t(
                                        ctx,
                                        "apps.videoface.bulk_applying",
                                        "Aplicando {count} caras…",
                                        mapOf("count" to pendingAssignments.size)
                                    )
                                } else {
                                    I18nDictionary.t(
                                        ctx,
                                        "apps.videoface.bulk_apply_btn",
                                        "Aplicar nombres ({count})",
                                        mapOf("count" to pendingAssignments.size)
                                    )
                                }
                            )
                        }
                        OutlinedButton(
                            enabled = !busyAction,
                            onClick = {
                                assignInputs = emptyMap()
                                createNewFlags = emptyMap()
                                bulkSelected = emptySet()
                            }
                        ) {
                            Icon(Icons.Filled.Clear, contentDescription = null, modifier = Modifier.size(15.dp))
                            Spacer(Modifier.width(4.dp))
                            Text(I18nDictionary.t(ctx, "apps.videoface.bulk_clear_btn", "Limpiar"))
                        }
                    }
                }

                if (bulkMode && groupsList.isNotEmpty()) {
                    Surface(
                        shape = RoundedCornerShape(12.dp),
                        tonalElevation = 4.dp,
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.primary.copy(alpha = 0.35f)),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Column(Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text(
                                text = I18nDictionary.t(
                                    ctx,
                                    "apps.videoface.bulk_hint",
                                    "Escribe nombres en varias caras o marca varias iguales para rellenarlas juntas y aplícalas de una vez."
                                ),
                                fontSize = 11.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween
                            ) {
                                Text(
                                    text = I18nDictionary.t(
                                        ctx,
                                        "apps.videoface.bulk_selected_count",
                                        "{count} seleccionadas",
                                        mapOf("count" to bulkSelected.size)
                                    ),
                                    fontSize = 11.sp,
                                    fontFamily = FontFamily.Monospace
                                )
                                Text(
                                    text = I18nDictionary.t(
                                        ctx,
                                        "apps.videoface.bulk_ready_count",
                                        "{count} listas para aplicar",
                                        mapOf("count" to pendingAssignments.size)
                                    ),
                                    fontSize = 11.sp,
                                    fontFamily = FontFamily.Monospace,
                                    color = MaterialTheme.colorScheme.primary,
                                    fontWeight = FontWeight.SemiBold
                                )
                            }
                            ImmichPersonAutocompleteField(
                                value = bulkFillName,
                                people = peopleList,
                                apiService = apiService,
                                activeUrl = activeUrl,
                                placeholder = I18nDictionary.t(
                                    ctx,
                                    "apps.videoface.bulk_fill_placeholder",
                                    "Nombre para las caras seleccionadas..."
                                ),
                                onValueChange = { bulkFillName = it },
                                onSubmit = { resolved ->
                                    val clean = resolved.trim()
                                    if (bulkSelected.isNotEmpty() && (clean.isNotEmpty() || bulkFillCreateNew)) {
                                        if (clean.isNotEmpty()) {
                                            assignInputs = assignInputs + bulkSelected.associateWith { clean }
                                        }
                                        if (bulkFillCreateNew) {
                                            createNewFlags = createNewFlags + bulkSelected.associateWith { true }
                                        }
                                        bulkSelected = emptySet()
                                        bulkFillName = ""
                                        bulkFillCreateNew = false
                                    }
                                }
                            )
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.SpaceBetween
                            ) {
                                Row(verticalAlignment = Alignment.CenterVertically) {
                                    Checkbox(
                                        checked = bulkFillCreateNew,
                                        onCheckedChange = { bulkFillCreateNew = it }
                                    )
                                    Text(
                                        text = I18nDictionary.t(ctx, "apps.videoface.create_new_person", "Crear nueva si no existe"),
                                        fontSize = 12.sp
                                    )
                                }
                                FilledTonalButton(
                                    enabled = !busyAction && bulkSelected.isNotEmpty() && (bulkFillName.isNotBlank() || bulkFillCreateNew),
                                    onClick = {
                                        val clean = vfResolveImmichName(bulkFillName, peopleList).trim()
                                        if (clean.isNotEmpty()) {
                                            assignInputs = assignInputs + bulkSelected.associateWith { clean }
                                        }
                                        if (bulkFillCreateNew) {
                                            createNewFlags = createNewFlags + bulkSelected.associateWith { true }
                                        }
                                        bulkSelected = emptySet()
                                        bulkFillName = ""
                                        bulkFillCreateNew = false
                                    }
                                ) {
                                    Icon(Icons.Filled.AutoAwesome, contentDescription = null, modifier = Modifier.size(16.dp))
                                    Spacer(Modifier.width(5.dp))
                                    Text(
                                        I18nDictionary.t(
                                            ctx,
                                            "apps.videoface.bulk_fill_btn",
                                            "Rellenar ({count})",
                                            mapOf("count" to bulkSelected.size)
                                        )
                                    )
                                }
                            }
                        }
                    }
                }

                if (groupsList.isEmpty()) {
                    Text(
                        I18nDictionary.t(ctx, "apps.videoface.groups_empty", "No hay grupos desconocidos pendientes de revisión."),
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                } else {
                    groupsList.forEach { grp ->
                        val gno = grp.optInt("group_no", 0)
                        val cid = grp.optInt("cluster_id", 0)
                        val vcnt = grp.optInt("videos_count", 0)
                        val obs = grp.optInt("observations", 0)
                        val hasCrop = grp.optBoolean("has_crop", false)
                        val assignVal = assignInputs[gno] ?: ""
                        val cNew = createNewFlags[gno] == true
                        val isReady = assignVal.isNotBlank() || cNew
                        val isSelected = gno in bulkSelected

                        Surface(
                            shape = RoundedCornerShape(12.dp),
                            tonalElevation = if (isSelected || isReady) 4.dp else 2.dp,
                            border = if (isSelected || isReady) BorderStroke(1.5.dp, MaterialTheme.colorScheme.primary) else null,
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Column(Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(10.dp)
                                ) {
                                    VideoFaceAuthImage(
                                        apiService = apiService,
                                        activeUrl = activeUrl,
                                        path = "/api/videoface/crop?cluster_id=$cid",
                                        enabled = hasCrop && cid > 0,
                                        contentDescription = "Grupo #$gno",
                                        modifier = Modifier
                                            .size(64.dp)
                                            .clip(RoundedCornerShape(10.dp))
                                            .clickable { inspectGroupNo = gno }
                                    )
                                    Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                                        Row(
                                            modifier = Modifier.fillMaxWidth(),
                                            verticalAlignment = Alignment.CenterVertically,
                                            horizontalArrangement = Arrangement.SpaceBetween
                                        ) {
                                            Text(
                                                text = I18nDictionary.t(ctx, "apps.videoface.group_label", "Grupo #{n}").replace("{n}", "$gno"),
                                                fontWeight = FontWeight.SemiBold,
                                                fontSize = 14.sp
                                            )
                                            Row(
                                                verticalAlignment = Alignment.CenterVertically,
                                                horizontalArrangement = Arrangement.spacedBy(4.dp)
                                            ) {
                                                if (isReady) {
                                                    Surface(
                                                        shape = RoundedCornerShape(999.dp),
                                                        color = MaterialTheme.colorScheme.primaryContainer
                                                    ) {
                                                        Text(
                                                            text = I18nDictionary.t(ctx, "apps.videoface.bulk_ready_badge", "Lista"),
                                                            fontSize = 10.sp,
                                                            fontWeight = FontWeight.SemiBold,
                                                            color = MaterialTheme.colorScheme.onPrimaryContainer,
                                                            modifier = Modifier.padding(horizontal = 7.dp, vertical = 2.dp)
                                                        )
                                                    }
                                                }
                                                if (bulkMode) {
                                                    Checkbox(
                                                        checked = isSelected,
                                                        onCheckedChange = { chk ->
                                                            bulkSelected = if (chk) bulkSelected + gno else bulkSelected - gno
                                                        }
                                                    )
                                                }
                                            }
                                        }
                                        TextButton(
                                            onClick = { inspectGroupNo = gno },
                                            contentPadding = PaddingValues(horizontal = 6.dp, vertical = 2.dp),
                                            modifier = Modifier.defaultMinSize(minHeight = 28.dp)
                                        ) {
                                            Icon(Icons.Filled.Movie, contentDescription = null, modifier = Modifier.size(15.dp))
                                            Spacer(Modifier.width(5.dp))
                                            Text(
                                                text = I18nDictionary.t(ctx, "apps.videoface.group_stats", "{videos} vídeos · {obs} apariciones")
                                                    .replace("{videos}", "$vcnt")
                                                    .replace("{obs}", "$obs"),
                                                fontSize = 12.sp,
                                                fontFamily = FontFamily.Monospace
                                            )
                                        }
                                        if (!grp.isNull("best_distance")) {
                                            Text(
                                                text = "dist ${String.format("%.3f", grp.optDouble("best_distance"))}",
                                                fontSize = 11.sp,
                                                fontFamily = FontFamily.Monospace,
                                                color = MaterialTheme.colorScheme.onSurfaceVariant
                                            )
                                        }
                                    }
                                }

                                val grpSuggArr = grp.optJSONArray("suggested_candidates")
                                if (grpSuggArr != null && grpSuggArr.length() > 0) {
                                    Row(
                                        modifier = Modifier
                                            .fillMaxWidth()
                                            .horizontalScroll(rememberScrollState()),
                                        horizontalArrangement = Arrangement.spacedBy(6.dp),
                                        verticalAlignment = Alignment.CenterVertically
                                    ) {
                                        for (si in 0 until grpSuggArr.length()) {
                                            val sc = grpSuggArr.optJSONObject(si) ?: continue
                                            val cName = sc.optString("person_name").trim()
                                            val cPct = sc.optInt("similarity_pct", 0)
                                            val cConf = sc.optString("confidence", "low")
                                            if (cName.isEmpty()) continue
                                            val chipText = if (si == 0) {
                                                I18nDictionary.t(ctx, "apps.videoface.suggested_label", "Sugerido: {name} ({pct}%)")
                                                    .replace("{name}", cName)
                                                    .replace("{pct}", "$cPct")
                                            } else {
                                                "$cName · $cPct%"
                                            }
                                            val chipTint = when (cConf) {
                                                "high" -> com.cminewar.recursoscockpit.theme.LocalCockpitPalette.current.ok
                                                "medium" -> com.cminewar.recursoscockpit.theme.LocalCockpitPalette.current.warn
                                                else -> MaterialTheme.colorScheme.onSurfaceVariant
                                            }
                                            AssistChip(
                                                onClick = {
                                                    assignInputs = assignInputs + (gno to cName)
                                                    createNewFlags = createNewFlags + (gno to false)
                                                },
                                                leadingIcon = if (si == 0) {
                                                    {
                                                        Icon(
                                                            Icons.Filled.AutoAwesome,
                                                            contentDescription = null,
                                                            modifier = Modifier.size(14.dp),
                                                            tint = chipTint
                                                        )
                                                    }
                                                } else null,
                                                label = {
                                                    Text(chipText, fontSize = 11.sp, color = chipTint, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                                }
                                            )
                                        }
                                    }
                                }

                                ImmichPersonAutocompleteField(
                                    value = assignVal,
                                    people = peopleList,
                                    apiService = apiService,
                                    activeUrl = activeUrl,
                                    placeholder = I18nDictionary.t(ctx, "apps.videoface.person_placeholder", "Nombre de persona en Immich..."),
                                    onValueChange = { next -> assignInputs = assignInputs + (gno to next) },
                                    onSubmit = { resolvedName ->
                                        if (bulkMode) {
                                            if (resolvedName.isNotBlank()) {
                                                assignInputs = assignInputs + (gno to resolvedName)
                                            }
                                        } else {
                                            scope.launch {
                                                runVfAction(
                                                    mapOf(
                                                        "action" to "promote",
                                                        "group_no" to gno,
                                                        "person_name" to resolvedName,
                                                        "create_new" to cNew
                                                    )
                                                )
                                            }
                                        }
                                    }
                                )

                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.SpaceBetween
                                ) {
                                    Row(verticalAlignment = Alignment.CenterVertically) {
                                        Checkbox(
                                            checked = cNew,
                                            onCheckedChange = { chk -> createNewFlags = createNewFlags + (gno to chk) }
                                        )
                                        Text(
                                            text = I18nDictionary.t(ctx, "apps.videoface.create_new_person", "Crear nueva si no existe"),
                                            fontSize = 12.sp
                                        )
                                    }
                                    if (!bulkMode) {
                                        Button(
                                            enabled = !busyAction && (assignVal.isNotBlank() || cNew),
                                            onClick = {
                                                scope.launch {
                                                    val resolved = vfResolveImmichName(assignVal, peopleList)
                                                    runVfAction(
                                                        mapOf(
                                                            "action" to "promote",
                                                            "group_no" to gno,
                                                            "person_name" to resolved,
                                                            "create_new" to cNew
                                                        )
                                                    )
                                                }
                                            }
                                        ) {
                                            Icon(Icons.Filled.PersonAdd, contentDescription = null, modifier = Modifier.size(16.dp))
                                            Spacer(Modifier.width(5.dp))
                                            Text(I18nDictionary.t(ctx, "apps.videoface.btn_assign", "Asignar"))
                                        }
                                    }
                                }
                            }
                        }
                    }

                    if (groupsList.size > 6 && pendingAssignments.isNotEmpty()) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            OutlinedButton(
                                enabled = !busyAction,
                                onClick = {
                                    assignInputs = emptyMap()
                                    createNewFlags = emptyMap()
                                    bulkSelected = emptySet()
                                }
                            ) {
                                Text(I18nDictionary.t(ctx, "apps.videoface.bulk_clear_btn", "Limpiar"))
                            }
                            Button(
                                enabled = !busyAction,
                                modifier = Modifier.weight(1f),
                                onClick = { scope.launch { runVfBatchPromote(pendingAssignments) } }
                            ) {
                                Icon(Icons.Filled.CheckCircle, contentDescription = null, modifier = Modifier.size(16.dp))
                                Spacer(Modifier.width(6.dp))
                                Text(
                                    if (busyAction) {
                                        I18nDictionary.t(
                                            ctx,
                                            "apps.videoface.bulk_applying",
                                            "Aplicando {count} caras…",
                                            mapOf("count" to pendingAssignments.size)
                                        )
                                    } else {
                                        I18nDictionary.t(
                                            ctx,
                                            "apps.videoface.bulk_apply_btn",
                                            "Aplicar nombres ({count})",
                                            mapOf("count" to pendingAssignments.size)
                                        )
                                    }
                                )
                            }
                        }
                    }
                }

                // Desglose técnico: ejecuciones con Deshacer + logs en vivo
                HorizontalDivider()
                TextButton(
                    onClick = { showTechnical = !showTechnical },
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(
                        text = "${I18nDictionary.t(ctx, "apps.videoface.technical_toggle", "Ejecuciones recientes y registro del escáner")} · SQLite ($snapshotsCount)",
                        fontSize = 12.sp,
                        modifier = Modifier.weight(1f)
                    )
                    Icon(
                        imageVector = if (showTechnical) Icons.Filled.KeyboardArrowUp else Icons.Filled.KeyboardArrowDown,
                        contentDescription = null
                    )
                }

                if (showTechnical) {
                    Text(
                        text = I18nDictionary.t(ctx, "apps.videoface.runs_title", "Últimas ejecuciones"),
                        style = MaterialTheme.typography.labelMedium,
                        fontWeight = FontWeight.Bold
                    )
                    runsList.take(8).forEach { r ->
                        val rid = r.optInt("id", 0)
                        val rmode = r.optString("mode", "")
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Text(
                                text = "#$rid · $rmode",
                                fontSize = 12.sp,
                                fontFamily = FontFamily.Monospace
                            )
                            if (rmode == "commit" || rmode == "promote") {
                                OutlinedButton(
                                    enabled = !busyAction,
                                    onClick = { scope.launch { runVfAction(mapOf("action" to "undo", "run_id" to rid)) } },
                                    contentPadding = PaddingValues(horizontal = 8.dp, vertical = 2.dp)
                                ) {
                                    Icon(Icons.AutoMirrored.Filled.Undo, contentDescription = null, modifier = Modifier.size(14.dp))
                                    Spacer(Modifier.width(4.dp))
                                    Text(I18nDictionary.t(ctx, "apps.videoface.btn_undo", "Deshacer"), fontSize = 11.sp)
                                }
                            }
                        }
                    }

                    Text(
                        text = I18nDictionary.t(ctx, "apps.videoface.logs_title", "Registro en vivo"),
                        style = MaterialTheme.typography.labelMedium,
                        fontWeight = FontWeight.Bold
                    )
                    if (logsList.isEmpty()) {
                        Text(
                            I18nDictionary.t(ctx, "apps.videoface.logs_empty", "Sin líneas de registro disponibles aún."),
                            fontSize = 11.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    } else {
                        Surface(
                            color = Color(0xFF0B1210),
                            shape = RoundedCornerShape(10.dp),
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Text(
                                text = logsList.takeLast(20).joinToString("\n"),
                                color = Color(0xFFD1FAE5),
                                fontSize = 10.sp,
                                fontFamily = FontFamily.Monospace,
                                modifier = Modifier.padding(10.dp)
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun NativeVideoFacePlayer(
    apiService: ApiService,
    activeUrl: String,
    assetId: String,
    onToast: (String) -> Unit,
    onHide: () -> Unit
) {
    val ctx = LocalContext.current
    val lifecycleOwner = LocalLifecycleOwner.current
    var retryNonce by remember { mutableStateOf(0) }
    var loading by remember(assetId, activeUrl, retryNonce) { mutableStateOf(true) }
    var errorMsg by remember(assetId, activeUrl, retryNonce) { mutableStateOf<String?>(null) }
    var localFile by remember(assetId, activeUrl, retryNonce) { mutableStateOf<File?>(null) }
    var isPlaying by remember { mutableStateOf(false) }
    var isPrepared by remember { mutableStateOf(false) }
    var isSeeking by remember { mutableStateOf(false) }
    var isMuted by remember { mutableStateOf(false) }
    var durationMs by remember { mutableStateOf(0) }
    var positionMs by remember { mutableStateOf(0) }
    var videoWidth by remember { mutableStateOf(0) }
    var videoHeight by remember { mutableStateOf(0) }
    val mediaPlayerRef = remember { arrayOfNulls<MediaPlayer>(1) }
    val surfaceRef = remember { arrayOfNulls<Surface>(1) }

    fun releasePlayer() {
        isPrepared = false
        val mp = mediaPlayerRef[0]
        mediaPlayerRef[0] = null
        if (mp != null) {
            try {
                if (mp.isPlaying) mp.stop()
            } catch (_: Exception) {}
            try {
                mp.setSurface(null)
            } catch (_: Exception) {}
            try {
                mp.reset()
            } catch (_: Exception) {}
            try {
                mp.release()
            } catch (_: Exception) {}
        }
        val surf = surfaceRef[0]
        surfaceRef[0] = null
        if (surf != null) {
            try {
                surf.release()
            } catch (_: Exception) {}
        }
        isPlaying = false
    }

    DisposableEffect(lifecycleOwner) {
        val obs = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_PAUSE) {
                val mp = mediaPlayerRef[0]
                if (mp != null && isPrepared) {
                    try {
                        if (mp.isPlaying) mp.pause()
                    } catch (_: Exception) {}
                }
                isPlaying = false
            }
        }
        lifecycleOwner.lifecycle.addObserver(obs)
        onDispose { lifecycleOwner.lifecycle.removeObserver(obs) }
    }

    fun applyContainTransform(tv: TextureView, vw: Int, vh: Int) {
        val viewW = tv.width
        val viewH = tv.height
        if (viewW <= 0 || viewH <= 0 || vw <= 0 || vh <= 0) return
        val scale = minOf(viewW.toFloat() / vw.toFloat(), viewH.toFloat() / vh.toFloat())
        val sx = (vw * scale) / viewW.toFloat()
        val sy = (vh * scale) / viewH.toFloat()
        val matrix = Matrix()
        matrix.setScale(sx, sy, viewW / 2f, viewH / 2f)
        tv.setTransform(matrix)
    }

    fun formatMs(ms: Int): String {
        val totalSec = (ms.coerceAtLeast(0)) / 1000
        val min = totalSec / 60
        val sec = totalSec % 60
        return String.format(Locale.ROOT, "%d:%02d", min, sec)
    }

    LaunchedEffect(assetId, activeUrl, retryNonce) {
        releasePlayer()
        loading = true
        errorMsg = null
        localFile = null
        positionMs = 0
        durationMs = 0
        val (f, code) = apiService.downloadAssetVideoToCache(activeUrl, assetId)
        if (f != null && f.isFile) {
            localFile = f
        } else {
            errorMsg = if (code > 0) {
                I18nDictionary.t(ctx, "apps.videoface.video_err_http", "No se pudo cargar el vídeo (HTTP {code}).", mapOf("code" to code))
            } else {
                I18nDictionary.t(ctx, "apps.videoface.video_err_network", "Error de red al descargar el vídeo.")
            }
        }
        loading = false
    }

    LaunchedEffect(isPlaying, localFile, isSeeking) {
        while (isPlaying && localFile != null) {
            try {
                val mp = mediaPlayerRef[0]
                if (mp != null && isPrepared && !isSeeking && mp.isPlaying) {
                    positionMs = mp.currentPosition
                }
            } catch (_: Exception) {}
            delay(250L)
        }
    }

    DisposableEffect(localFile) {
        onDispose {
            releasePlayer()
        }
    }

    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(260.dp)
                .clip(RoundedCornerShape(10.dp))
                .background(Color.Black)
                .clickable(enabled = localFile != null && errorMsg == null && isPrepared) {
                    val mp = mediaPlayerRef[0] ?: return@clickable
                    try {
                        if (mp.isPlaying) {
                            mp.pause()
                            isPlaying = false
                        } else {
                            mp.start()
                            isPlaying = true
                        }
                    } catch (_: Exception) {}
                },
            contentAlignment = Alignment.Center
        ) {
            val file = localFile
            if (loading) {
                Column(
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    CircularProgressIndicator(
                        color = Color.White,
                        modifier = Modifier.size(32.dp)
                    )
                    Text(
                        text = I18nDictionary.t(ctx, "apps.videoface.modal_loading", "Cargando vídeo..."),
                        color = Color.White.copy(alpha = 0.85f),
                        fontSize = 12.sp
                    )
                }
            } else if (errorMsg != null) {
                Column(
                    modifier = Modifier.padding(16.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Text(
                        text = errorMsg ?: "Error de reproducción",
                        color = Color(0xFFFCA5A5),
                        fontSize = 12.sp
                    )
                    OutlinedButton(onClick = { retryNonce++ }) {
                        Icon(Icons.Filled.Refresh, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(4.dp))
                        Text(I18nDictionary.t(ctx, "common.retry", "Reintentar"), fontSize = 12.sp)
                    }
                }
            } else if (file != null) {
                key(file.absolutePath) {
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
                                                readyMp.start()
                                                isPlaying = true
                                            }
                                            mp.setOnErrorListener { _, what, extra ->
                                                errorMsg = I18nDictionary.t(
                                                    ctx,
                                                    "apps.videoface.video_play_error",
                                                    "Error reproduciendo vídeo: {error}",
                                                    mapOf("error" to "$what/$extra")
                                                )
                                                releasePlayer()
                                                true
                                            }
                                            mp.prepareAsync()
                                        } catch (e: Exception) {
                                            errorMsg = I18nDictionary.t(
                                                ctx,
                                                "apps.videoface.video_play_error",
                                                "Error reproduciendo vídeo: {error}",
                                                mapOf("error" to (e.message ?: "error"))
                                            )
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

        if (localFile != null && errorMsg == null) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                IconButton(
                    enabled = isPrepared,
                    onClick = {
                        val mp = mediaPlayerRef[0] ?: return@IconButton
                        if (!isPrepared) return@IconButton
                        try {
                            if (mp.isPlaying) {
                                mp.pause()
                                isPlaying = false
                            } else {
                                mp.start()
                                isPlaying = true
                            }
                        } catch (_: Exception) {}
                    },
                    modifier = Modifier.size(36.dp)
                ) {
                    Icon(
                        imageVector = if (isPlaying) Icons.Filled.Pause else Icons.Filled.PlayArrow,
                        contentDescription = if (isPlaying) I18nDictionary.t(ctx, "apps.videoface.video_hide_player", "Pausar")
                        else I18nDictionary.t(ctx, "apps.videoface.video_play", "Reproducir")
                    )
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
                        text = "${formatMs(positionMs)} / ${formatMs(durationMs)}",
                        fontSize = 11.sp,
                        fontFamily = FontFamily.Monospace
                    )
                } else {
                    Spacer(Modifier.weight(1f))
                }

                IconButton(
                    onClick = {
                        val nextMuted = !isMuted
                        isMuted = nextMuted
                        val vol = if (nextMuted) 0f else 1f
                        if (isPrepared) {
                            try {
                                mediaPlayerRef[0]?.setVolume(vol, vol)
                            } catch (_: Exception) {}
                        }
                    },
                    modifier = Modifier.size(36.dp)
                ) {
                    Icon(
                        imageVector = if (isMuted) Icons.AutoMirrored.Filled.VolumeOff else Icons.AutoMirrored.Filled.VolumeUp,
                        contentDescription = null
                    )
                }
            }
        }

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.End,
            verticalAlignment = Alignment.CenterVertically
        ) {
            val file = localFile
            if (file != null && file.isFile) {
                OutlinedButton(
                    onClick = {
                        try {
                            val uri = FileProvider.getUriForFile(
                                ctx,
                                "${ctx.packageName}.fileprovider",
                                file
                            )
                            val intent = Intent(Intent.ACTION_VIEW).apply {
                                setDataAndType(uri, "video/mp4")
                                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                            }
                            ctx.startActivity(intent)
                        } catch (e: Exception) {
                            onToast(
                                I18nDictionary.t(
                                    ctx,
                                    "apps.videoface.video_play_error",
                                    "Error reproduciendo vídeo: {error}",
                                    mapOf("error" to (e.message ?: "no app"))
                                )
                            )
                        }
                    },
                    contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp)
                ) {
                    Icon(Icons.AutoMirrored.Filled.OpenInNew, contentDescription = null, modifier = Modifier.size(14.dp))
                    Spacer(Modifier.width(4.dp))
                    Text(I18nDictionary.t(ctx, "apps.videoface.video_open_external", "Abrir externo"), fontSize = 12.sp)
                }
                Spacer(Modifier.width(8.dp))
            }
            OutlinedButton(
                onClick = onHide,
                contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp)
            ) {
                Text(I18nDictionary.t(ctx, "apps.videoface.video_hide_player", "Ocultar reproductor"), fontSize = 12.sp)
            }
        }
    }
}
