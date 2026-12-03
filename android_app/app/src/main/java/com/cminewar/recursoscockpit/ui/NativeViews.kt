package com.cminewar.recursoscockpit.ui

import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.focusable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.cminewar.recursoscockpit.BuildConfig
import org.json.JSONArray
import org.json.JSONObject
import java.net.URLEncoder
import java.util.Locale

internal fun JSONArray?.toObjectList(): List<JSONObject> {
    if (this == null) return emptyList()
    val out = ArrayList<JSONObject>(length())
    for (i in 0 until length()) {
        optJSONObject(i)?.let { out.add(it) }
    }
    return out
}

internal fun JSONArray?.toFloatList(): List<Float> {
    if (this == null) return emptyList()
    val out = ArrayList<Float>(length())
    for (i in 0 until length()) {
        val v = optDouble(i, Double.NaN)
        if (!v.isNaN() && !v.isInfinite()) out.add(v.toFloat())
    }
    return out
}

internal fun JSONArray?.toStringList(): List<String> {
    if (this == null) return emptyList()
    val out = ArrayList<String>(length())
    for (i in 0 until length()) {
        val s = optString(i, "").trim()
        if (s.isNotEmpty()) out.add(s)
    }
    return out
}

internal fun formatUptimeNative(sec: Long): String {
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

internal fun urlEnc(s: String): String = try {
    URLEncoder.encode(s, "UTF-8")
} catch (_: Exception) {
    s
}

internal fun resolveDecoupledClientVersion(vararg candidates: String?): String {
    for (raw in candidates) {
        val clean = raw?.trim()?.removePrefix("v")?.removePrefix("V") ?: ""
        if (clean.isBlank() || clean == "0.0.0") continue
        val maj = clean.split(".").firstOrNull()?.toIntOrNull() ?: 0
        if (maj >= 10) continue
        return clean
    }
    return BuildConfig.VERSION_NAME.trim().removePrefix("v").removePrefix("V")
}

internal fun formatApiError(obj: JSONObject?, code: Int, fallbackOk: String = "OK"): String {
    if (code in 200..299 && obj?.optBoolean("ok", true) != false) {
        val m = obj?.optString("message", "")?.ifBlank { obj.optString("status", "") }.orEmpty()
        return m.ifBlank { fallbackOk }
    }
    val err = obj?.optString("error", "")?.ifBlank { obj.optString("message", "") }.orEmpty()
    return err.ifBlank { if (code > 0) "HTTP $code" else "Error de conexión" }
}

internal fun parseIsoEpochSec(ts: Any?): Double {
    return when (ts) {
        is Number -> ts.toDouble()
        is String -> {
            val s = ts.trim()
            s.toDoubleOrNull() ?: try {
                java.time.Instant.parse(s).epochSecond.toDouble()
            } catch (_: Exception) {
                try {
                    java.time.OffsetDateTime.parse(s).toEpochSecond().toDouble()
                } catch (_: Exception) {
                    0.0
                }
            }
        }
        else -> 0.0
    }
}

internal fun formatShortTs(ts: Any?): String {
    val epoch = parseIsoEpochSec(ts)
    if (epoch > 100000.0) {
        val inst = java.time.Instant.ofEpochSecond(epoch.toLong())
        val dt = java.time.LocalDateTime.ofInstant(inst, java.time.ZoneId.systemDefault())
        return String.format(Locale.ROOT, "%02d/%02d %02d:%02d", dt.dayOfMonth, dt.monthValue, dt.hour, dt.minute)
    }
    val s = ts?.toString().orEmpty()
    return if (s.length >= 16) s.substring(5, 16).replace("T", " ") else s.ifBlank { "—" }
}

@Composable
internal fun NativeSubTabRow(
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
internal fun InfoMetricRow(label: String, value: String) {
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

@Composable
internal fun FocusableCard(
    onClick: (() -> Unit)? = null,
    modifier: Modifier = Modifier,
    content: @Composable ColumnScope.() -> Unit
) {
    var focused by remember { mutableStateOf(false) }
    val shape = RoundedCornerShape(16.dp)
    val mod = modifier
        .fillMaxWidth()
        .clip(shape)
        .border(
            width = if (focused) 2.dp else 0.dp,
            color = if (focused) MaterialTheme.colorScheme.primary else Color.Transparent,
            shape = shape
        )
        .then(
            if (onClick != null) {
                Modifier
                    .onFocusChanged { focused = it.isFocused }
                    .focusable()
                    .clickable(onClick = onClick)
            } else Modifier
        )
    ElevatedCard(modifier = mod, shape = shape) {
        Column(modifier = Modifier.padding(14.dp), content = content)
    }
}
