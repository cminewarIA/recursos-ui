package com.cminewar.recursoscockpit.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import org.json.JSONObject
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min

fun fmtBytesNative(bytes: Double): String {
    if (bytes <= 0.0 || bytes.isNaN()) return "0 B"
    val units = arrayOf("B", "KB", "MB", "GB", "TB", "PB")
    var v = bytes
    var idx = 0
    while (v >= 1024.0 && idx < units.lastIndex) {
        v /= 1024.0
        idx++
    }
    return if (idx == 0) "${v.toLong()} B" else String.format("%.1f %s", v, units[idx])
}

fun fmtSpeedNative(bps: Double): String {
    if (bps <= 0.0 || bps.isNaN()) return "0 B/s"
    return when {
        bps < 1024.0 -> String.format("%.0f B/s", bps)
        bps < 1024.0 * 1024.0 -> String.format("%.1f KB/s", bps / 1024.0)
        bps < 1024.0 * 1024.0 * 1024.0 -> String.format("%.2f MB/s", bps / (1024.0 * 1024.0))
        else -> String.format("%.2f GB/s", bps / (1024.0 * 1024.0 * 1024.0))
    }
}

@Composable
fun semanticStatusColor(level: String, isDark: Boolean): Color {
    return when (level) {
        "critical" -> if (isDark) Color(0xFFFFB4AB) else Color(0xFFBA1A1A)
        "warning" -> if (isDark) Color(0xFFFFD166) else Color(0xFFB45309)
        "info" -> MaterialTheme.colorScheme.primary
        "secondary" -> MaterialTheme.colorScheme.tertiary
        else -> if (isDark) Color(0xFF7BE495) else Color(0xFF146C2E)
    }
}

fun levelForPercent(pct: Float): String = when {
    pct >= 85f -> "critical"
    pct >= 68f -> "warning"
    else -> "nominal"
}

@Composable
fun NativeRadialGauge(
    title: String,
    percent: Float,
    valueText: String,
    subtitle: String,
    statusText: String,
    isDark: Boolean,
    level: String = levelForPercent(percent),
    modifier: Modifier = Modifier
) {
    val clamped = percent.coerceIn(0f, 100f)
    val activeColor = semanticStatusColor(level, isDark)
    val trackColor = MaterialTheme.colorScheme.surfaceVariant

    ElevatedCard(
        modifier = modifier,
        shape = MaterialTheme.shapes.large
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(12.dp),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Box(
                modifier = Modifier.size(96.dp),
                contentAlignment = Alignment.Center
            ) {
                Canvas(modifier = Modifier.fillMaxSize()) {
                    val strokeW = 9.dp.toPx()
                    val inset = strokeW / 2f + 2f
                    val arcSize = Size(size.width - inset * 2f, size.height - inset * 2f)
                    drawArc(
                        color = trackColor,
                        startAngle = 135f,
                        sweepAngle = 270f,
                        useCenter = false,
                        topLeft = Offset(inset, inset),
                        size = arcSize,
                        style = Stroke(width = strokeW, cap = StrokeCap.Round)
                    )
                    if (clamped > 0.5f) {
                        drawArc(
                            color = activeColor,
                            startAngle = 135f,
                            sweepAngle = 270f * (clamped / 100f),
                            useCenter = false,
                            topLeft = Offset(inset, inset),
                            size = arcSize,
                            style = Stroke(width = strokeW, cap = StrokeCap.Round)
                        )
                    }
                }
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Text(
                        text = valueText,
                        fontFamily = FontFamily.Monospace,
                        fontWeight = FontWeight.Bold,
                        fontSize = 18.sp,
                        color = MaterialTheme.colorScheme.onSurface
                    )
                    if (subtitle.isNotBlank()) {
                        Text(
                            text = subtitle,
                            fontSize = 10.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                }
            }
            Spacer(Modifier.height(4.dp))
            Text(
                text = title,
                style = MaterialTheme.typography.labelLarge,
                color = MaterialTheme.colorScheme.onSurface,
                maxLines = 1
            )
            Text(
                text = statusText,
                style = MaterialTheme.typography.labelSmall,
                color = activeColor,
                maxLines = 1
            )
        }
    }
}

@Composable
fun NativeAreaChart(
    title: String,
    seriesA: List<Float>,
    seriesB: List<Float> = emptyList(),
    unit: String = "%",
    labelA: String = "",
    labelB: String = "",
    fixedMax: Float? = null,
    isDark: Boolean,
    primaryLevel: String = "nominal",
    secondaryLevel: String = "info",
    height: Dp = 152.dp,
    modifier: Modifier = Modifier
) {
    val colorA = semanticStatusColor(primaryLevel, isDark)
    val colorB = semanticStatusColor(secondaryLevel, isDark)
    val gridColor = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.45f)

    fun fmt(v: Float): String = when (unit) {
        "%" -> String.format("%.1f%%", v)
        "B/s" -> fmtSpeedNative(v.toDouble())
        else -> String.format("%.1f %s", v, unit).trim()
    }

    ElevatedCard(modifier = modifier.fillMaxWidth(), shape = MaterialTheme.shapes.large) {
        Column(modifier = Modifier.padding(14.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = title,
                    style = MaterialTheme.typography.titleSmall,
                    color = MaterialTheme.colorScheme.onSurface
                )
                if (seriesA.isNotEmpty()) {
                    val avg = seriesA.average().toFloat()
                    val peak = seriesA.maxOrNull() ?: 0f
                    val cur = seriesA.last()
                    Text(
                        text = "M ${fmt(avg)} · P ${fmt(peak)} · ${fmt(cur)}",
                        fontFamily = FontFamily.Monospace,
                        fontSize = 10.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                }
            }
            Spacer(Modifier.height(10.dp))
            if (seriesA.size < 2) {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(height),
                    contentAlignment = Alignment.Center
                ) {
                    Text(
                        text = "Esperando muestras en vivo...",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            } else {
                Canvas(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(height)
                ) {
                    val w = size.width
                    val h = size.height
                    val allVals = seriesA + seriesB
                    val maxVal = fixedMax ?: max((allVals.maxOrNull() ?: 1f) * 1.15f, 1f)

                    for (i in 0..3) {
                        val y = h * (i / 3f)
                        drawLine(gridColor, Offset(0f, y), Offset(w, y), strokeWidth = 1f)
                    }

                    fun drawOne(vals: List<Float>, strokeCol: Color, fillAlpha: Float) {
                        if (vals.size < 2) return
                        val stepX = w / (vals.size - 1).coerceAtLeast(1)
                        val linePath = Path()
                        val fillPath = Path()
                        vals.forEachIndexed { idx, v ->
                            val x = idx * stepX
                            val y = h * (1f - (v / maxVal).coerceIn(0f, 1f))
                            if (idx == 0) {
                                linePath.moveTo(x, y)
                                fillPath.moveTo(x, h)
                                fillPath.lineTo(x, y)
                            } else {
                                val prevX = (idx - 1) * stepX
                                val prevY = h * (1f - (vals[idx - 1] / maxVal).coerceIn(0f, 1f))
                                val midX = (prevX + x) / 2f
                                linePath.cubicTo(midX, prevY, midX, y, x, y)
                                fillPath.cubicTo(midX, prevY, midX, y, x, y)
                            }
                        }
                        fillPath.lineTo(w, h)
                        fillPath.close()
                        drawPath(fillPath, strokeCol.copy(alpha = fillAlpha))
                        drawPath(linePath, strokeCol, style = Stroke(width = 2.4.dp.toPx(), cap = StrokeCap.Round))
                    }

                    if (seriesB.size >= 2) drawOne(seriesB, colorB, 0.14f)
                    drawOne(seriesA, colorA, 0.22f)

                    // Línea discontinua de media
                    val avg = seriesA.average().toFloat()
                    val avgY = h * (1f - (avg / maxVal).coerceIn(0f, 1f))
                    drawLine(
                        color = colorA.copy(alpha = 0.65f),
                        start = Offset(0f, avgY),
                        end = Offset(w, avgY),
                        strokeWidth = 1.2.dp.toPx(),
                        pathEffect = PathEffect.dashPathEffect(floatArrayOf(10f, 8f), 0f)
                    )
                }
            }
            if (labelA.isNotBlank() || labelB.isNotBlank()) {
                Spacer(Modifier.height(6.dp))
                Text(
                    text = listOf(labelA, labelB).filter { it.isNotBlank() }.joinToString("  ·  "),
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }
    }
}

@Composable
fun NativeHorizontalBarRow(
    label: String,
    percent: Float,
    rightText: String,
    isDark: Boolean,
    level: String = levelForPercent(percent)
) {
    val barColor = semanticStatusColor(level, isDark)
    val clamped = (percent / 100f).coerceIn(0f, 1f)
    Column(modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                text = label,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurface,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.weight(1f)
            )
            Spacer(Modifier.width(8.dp))
            Text(
                text = rightText,
                fontFamily = FontFamily.Monospace,
                fontWeight = FontWeight.SemiBold,
                fontSize = 11.sp,
                color = MaterialTheme.colorScheme.onSurface
            )
        }
        Spacer(Modifier.height(4.dp))
        LinearProgressIndicator(
            progress = { clamped },
            modifier = Modifier
                .fillMaxWidth()
                .height(6.dp),
            color = barColor,
            trackColor = MaterialTheme.colorScheme.surfaceVariant
        )
    }
}

// Contornos vectoriales compactos de continentes (lat, lon) para mapa 100% nativo offline
private val WORLD_CONTINENTS: List<List<Pair<Double, Double>>> = listOf(
    listOf(70.0 to -165.0, 72.0 to -130.0, 62.0 to -92.0, 55.0 to -58.0, 44.0 to -64.0, 30.0 to -81.0, 25.0 to -80.0, 29.0 to -95.0, 18.0 to -96.0, 14.0 to -84.0, 9.0 to -78.0, 15.0 to -92.0, 23.0 to -106.0, 32.0 to -117.0, 49.0 to -125.0, 60.0 to -148.0),
    listOf(82.0 to -35.0, 75.0 to -18.0, 60.0 to -44.0, 66.0 to -54.0, 78.0 to -68.0),
    listOf(11.0 to -74.0, 10.0 to -61.0, 1.0 to -50.0, -6.0 to -35.0, -23.0 to -43.0, -35.0 to -54.0, -54.0 to -68.0, -53.0 to -74.0, -38.0 to -73.0, -18.0 to -71.0, -5.0 to -81.0),
    listOf(36.0 to -9.0, 43.0 to -9.0, 48.0 to -4.0, 51.0 to 2.0, 58.0 to 5.0, 70.0 to 20.0, 70.0 to 31.0, 60.0 to 30.0, 55.0 to 21.0, 46.0 to 30.0, 41.0 to 29.0, 37.0 to 23.0, 45.0 to 13.0, 36.0 to -5.0),
    listOf(35.0 to -6.0, 37.0 to 10.0, 31.0 to 32.0, 12.0 to 44.0, 11.0 to 51.0, -2.0 to 41.0, -15.0 to 40.0, -34.0 to 20.0, -34.0 to 18.0, -18.0 to 12.0, 4.0 to 9.0, 5.0 to -8.0, 15.0 to -17.0),
    listOf(70.0 to 31.0, 73.0 to 75.0, 75.0 to 110.0, 68.0 to 175.0, 60.0 to 165.0, 52.0 to 141.0, 40.0 to 129.0, 31.0 to 122.0, 22.0 to 114.0, 10.0 to 106.0, 1.0 to 104.0, 22.0 to 88.0, 8.0 to 77.0, 25.0 to 56.0, 13.0 to 45.0, 36.0 to 36.0, 47.0 to 39.0),
    listOf(-12.0 to 130.0, -11.0 to 142.0, -25.0 to 153.0, -38.0 to 149.0, -38.0 to 140.0, -34.0 to 115.0, -21.0 to 114.0)
)

@Composable
fun NativeGeoMapCanvas(
    connections: List<JSONObject>,
    serverNode: JSONObject?,
    selectedId: String?,
    isDark: Boolean,
    onSelectConnection: (JSONObject) -> Unit,
    modifier: Modifier = Modifier
) {
    var zoom by remember { mutableStateOf(1f) }
    var pan by remember { mutableStateOf(Offset.Zero) }
    var screenPins by remember { mutableStateOf<List<Triple<Float, Float, JSONObject>>>(emptyList()) }

    val oceanColor = if (isDark) Color(0xFF10171D) else Color(0xFFE7EFF4)
    val landColor = if (isDark) Color(0xFF233038) else Color(0xFFCAD7CE)
    val borderColor = if (isDark) Color(0x28FFFFFF) else Color(0x24000000)
    val nomCol = semanticStatusColor("nominal", isDark)
    val infoCol = semanticStatusColor("info", isDark)
    val warnCol = semanticStatusColor("warning", isDark)
    val critCol = semanticStatusColor("critical", isDark)

    ElevatedCard(modifier = modifier.fillMaxWidth(), shape = MaterialTheme.shapes.large) {
        Column(modifier = Modifier.padding(12.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = "Mapa GeoIP Nativo (${connections.size})",
                    style = MaterialTheme.typography.titleSmall,
                    modifier = Modifier.weight(1f)
                )
                FilledTonalButton(onClick = { zoom = (zoom * 1.3f).coerceAtMost(5f) }, contentPadding = PaddingValues(horizontal = 12.dp, vertical = 4.dp)) {
                    Text("+")
                }
                FilledTonalButton(onClick = { zoom = (zoom / 1.3f).coerceAtLeast(1f) }, contentPadding = PaddingValues(horizontal = 12.dp, vertical = 4.dp)) {
                    Text("−")
                }
                OutlinedButton(onClick = { zoom = 1f; pan = Offset.Zero }, contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp)) {
                    Text("Reset")
                }
            }
            Spacer(Modifier.height(8.dp))
            Canvas(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(240.dp)
                    .pointerInput(Unit) {
                        detectTransformGestures { _, panChange, zoomChange, _ ->
                            zoom = (zoom * zoomChange).coerceIn(1f, 6f)
                            pan += panChange
                        }
                    }
                    .pointerInput(screenPins) {
                        detectTapGestures { tap ->
                            var best: JSONObject? = null
                            var bestD = 42f
                            for ((px, py, obj) in screenPins) {
                                val d = hypot(px - tap.x, py - tap.y)
                                if (d < bestD) {
                                    bestD = d
                                    best = obj
                                }
                            }
                            if (best != null) onSelectConnection(best)
                        }
                    }
            ) {
                drawRect(oceanColor)
                val w = size.width
                val h = size.height
                val cx = w / 2f
                val cy = h / 2f

                fun project(lat: Double, lon: Double): Offset {
                    val xn = ((lon + 180.0) / 360.0).toFloat()
                    val yn = ((90.0 - lat) / 180.0).toFloat()
                    return Offset((xn * w - cx) * zoom + cx + pan.x, (yn * h - cy) * zoom + cy + pan.y)
                }

                // Continentes vectoriales
                for (poly in WORLD_CONTINENTS) {
                    val path = Path()
                    poly.forEachIndexed { idx, (lat, lon) ->
                        val p = project(lat, lon)
                        if (idx == 0) path.moveTo(p.x, p.y) else path.lineTo(p.x, p.y)
                    }
                    path.close()
                    drawPath(path, landColor)
                    drawPath(path, borderColor, style = Stroke(width = 1f))
                }

                val srvPt = if (serverNode != null && !serverNode.isNull("lat") && !serverNode.isNull("lng")) {
                    project(serverNode.optDouble("lat", 0.0), serverNode.optDouble("lng", 0.0))
                } else null

                val pins = mutableListOf<Triple<Float, Float, JSONObject>>()
                for (c in connections.take(140)) {
                    if (c.isNull("lat") || c.isNull("lng")) continue
                    val pt = project(c.optDouble("lat", 0.0), c.optDouble("lng", 0.0))
                    val dir = c.optString("direction", "outgoing").lowercase()
                    val col = when (dir) {
                        "blocked" -> critCol
                        "incoming" -> warnCol
                        else -> infoCol
                    }
                    if (srvPt != null) {
                        val arcPath = Path().apply {
                            moveTo(srvPt.x, srvPt.y)
                            val midX = (srvPt.x + pt.x) / 2f
                            val midY = (srvPt.y + pt.y) / 2f - min(42f, hypot(pt.x - srvPt.x, pt.y - srvPt.y) * 0.2f)
                            quadraticBezierTo(midX, midY, pt.x, pt.y)
                        }
                        drawPath(arcPath, col.copy(alpha = 0.42f), style = Stroke(width = 1.4.dp.toPx()))
                    }
                    val cid = c.optString("id", "").ifBlank { c.optString("remote_ip", c.optString("ip", "")) }
                    val isSel = selectedId != null && cid == selectedId
                    drawCircle(col.copy(alpha = 0.28f), radius = if (isSel) 11.dp.toPx() else 6.5.dp.toPx(), center = pt)
                    drawCircle(col, radius = if (isSel) 5.5.dp.toPx() else 3.5.dp.toPx(), center = pt)
                    pins.add(Triple(pt.x, pt.y, c))
                }
                screenPins = pins

                if (srvPt != null) {
                    drawCircle(nomCol.copy(alpha = 0.28f), radius = 12.dp.toPx(), center = srvPt)
                    drawCircle(nomCol, radius = 6.dp.toPx(), center = srvPt)
                }
            }
        }
    }
}
