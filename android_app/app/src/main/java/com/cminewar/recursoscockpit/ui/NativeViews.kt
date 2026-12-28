package com.cminewar.recursoscockpit.ui

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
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

internal fun resolveDecoupledClientVersion(
    vararg candidates: String?,
    fallback: String = BuildConfig.VERSION_NAME.trim().removePrefix("v").removePrefix("V")
): String {
    for (raw in candidates) {
        val clean = raw?.trim()?.removePrefix("v")?.removePrefix("V") ?: ""
        if (clean.isBlank() || clean == "0.0.0") continue
        val maj = clean.split(".").firstOrNull()?.toIntOrNull() ?: 0
        if (maj >= 10) continue
        return clean
    }
    return fallback
}

internal fun formatApiError(obj: JSONObject?, code: Int, fallbackOk: String = "OK"): String {
    if (code in 200..299 && obj?.optBoolean("ok", true) != false && obj?.optBoolean("success", true) != false) {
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
            maxLines = 2,
            overflow = TextOverflow.Ellipsis,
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

/**
 * Rejilla adaptativa 1 columna (móvil < 720dp) / 2 columnas iguales (tablet, DeX, Android TV >= 720dp).
 */
@Composable
internal fun AdaptivePairRow(
    first: @Composable () -> Unit,
    second: @Composable () -> Unit,
    modifier: Modifier = Modifier,
    breakpointDp: Int = 720
) {
    BoxWithConstraints(modifier = modifier.fillMaxWidth()) {
        if (maxWidth >= breakpointDp.dp) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(12.dp),
                verticalAlignment = Alignment.Top
            ) {
                Box(modifier = Modifier.weight(1f)) { first() }
                Box(modifier = Modifier.weight(1f)) { second() }
            }
        } else {
            Column(
                modifier = Modifier.fillMaxWidth(),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                first()
                second()
            }
        }
    }
}

/**
 * Rejilla adaptativa para 4 KPIs: 4 en fila en tablet/DeX/TV (>= 720dp) o 2x2 en móvil.
 */
@Composable
internal fun AdaptiveFourUpGrid(
    a: @Composable (Modifier) -> Unit,
    b: @Composable (Modifier) -> Unit,
    c: @Composable (Modifier) -> Unit,
    d: @Composable (Modifier) -> Unit,
    modifier: Modifier = Modifier
) {
    BoxWithConstraints(modifier = modifier.fillMaxWidth()) {
        if (maxWidth >= 720.dp) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                a(Modifier.weight(1f))
                b(Modifier.weight(1f))
                c(Modifier.weight(1f))
                d(Modifier.weight(1f))
            }
        } else {
            Column(
                modifier = Modifier.fillMaxWidth(),
                verticalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    a(Modifier.weight(1f))
                    b(Modifier.weight(1f))
                }
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    c(Modifier.weight(1f))
                    d(Modifier.weight(1f))
                }
            }
        }
    }
}

/**
 * Contenedor envolvente de botones de acción que evita cortes o compresión en móviles estrechos (360dp).
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun AdaptiveActionFlow(
    modifier: Modifier = Modifier,
    content: @Composable FlowRowScope.() -> Unit
) {
    FlowRow(
        modifier = modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
        content = content
    )
}

