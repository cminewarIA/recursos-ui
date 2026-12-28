package com.cminewar.recursoscockpit.ui

import android.graphics.BitmapFactory
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowLeft
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.cminewar.recursoscockpit.data.ApiService
import com.cminewar.recursoscockpit.i18n.I18nDictionary
import com.cminewar.recursoscockpit.theme.*
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlin.math.*

fun statusSemanticColor(level: String, isDark: Boolean): Color {
    return when (level.lowercase()) {
        "critical", "crit", "danger" -> if (isDark) StatusDangerDark else StatusDangerLight
        "warning", "warn" -> if (isDark) StatusWarnDark else StatusWarnLight
        "info" -> if (isDark) Color(0xFF7AD7F0) else Color(0xFF0E7490)
        "secondary" -> if (isDark) Color(0xFFC8A6FF) else Color(0xFF6D28D9)
        "temp" -> if (isDark) Color(0xFFFF9E64) else Color(0xFFEA580C)
        else -> if (isDark) StatusOkDark else StatusOkLight
    }
}

@Composable
fun themeSemanticColor(level: String, isDark: Boolean): Color {
    val pal = LocalCockpitPalette.current
    return when (level.lowercase()) {
        "critical", "crit", "danger" -> pal.danger
        "warning", "warn" -> pal.warn
        "info" -> pal.chartSecondary
        "secondary" -> pal.chartTertiary
        "temp" -> if (isDark) Color(0xFFFF9E64) else Color(0xFFEA580C)
        else -> pal.chartPrimary
    }
}

fun formatBytesNative(bytes: Double): String {
    if (bytes <= 0.0 || bytes.isNaN() || bytes.isInfinite()) return "0 B"
    val units = arrayOf("B", "KB", "MB", "GB", "TB")
    var v = bytes
    var i = 0
    while (v >= 1024.0 && i < units.lastIndex) {
        v /= 1024.0
        i++
    }
    return if (v >= 100 || i == 0) String.format("%.0f %s", v, units[i])
    else String.format("%.1f %s", v, units[i])
}

fun formatRateNative(bytesPerSec: Double): String = "${formatBytesNative(bytesPerSec)}/s"

private fun formatChartValue(value: Float, unit: String): String {
    if (!value.isFinite()) return "—"
    val safe = if (abs(value) < 1e-6f) 0f else value
    return when {
        unit == "%" -> String.format("%.0f%%", safe)
        unit.contains("°C") -> String.format("%.0f°C", safe)
        abs(safe) >= 100f -> String.format("%.0f %s", safe, unit).trim()
        abs(safe) >= 10f -> String.format("%.1f %s", safe, unit).trim()
        else -> String.format("%.2f %s", safe, unit).trim()
    }
}

@Composable
fun NativeRadialGauge(
    title: String,
    percent: Float,
    centerText: String,
    subText: String,
    isDark: Boolean,
    modifier: Modifier = Modifier,
    onClick: (() -> Unit)? = null
) {
    val clamped = if (percent.isFinite()) percent.coerceIn(0f, 100f) else 0f
    val level = when {
        clamped >= 90f -> "critical"
        clamped >= 70f -> "warning"
        else -> "nominal"
    }
    val pal = LocalCockpitPalette.current
    val accent = themeSemanticColor(level, isDark)
    val track = MaterialTheme.colorScheme.outline.copy(alpha = if (isDark) 0.35f else 0.45f)
    val cardShape = MaterialTheme.shapes.medium
    var focused by remember { mutableStateOf(false) }

    val cardModifier = modifier
        .clip(cardShape)
        .border(
            width = if (focused) 2.dp else 0.dp,
            color = if (focused) MaterialTheme.colorScheme.primary else Color.Transparent,
            shape = cardShape
        )
        .then(
            if (onClick != null) {
                Modifier
                    .onFocusChanged { focused = it.hasFocus }
                    .clickable(onClick = onClick)
            } else {
                Modifier
            }
        )

    ElevatedCard(
        modifier = cardModifier,
        shape = cardShape
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(if (pal.isDense) 8.dp else 12.dp),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Text(
                text = title,
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
            Spacer(Modifier.height(8.dp))
            Box(modifier = Modifier.size(86.dp), contentAlignment = Alignment.Center) {
                Canvas(modifier = Modifier.fillMaxSize()) {
                    val strokeW = 9.dp.toPx()
                    val pad = strokeW / 2f
                    val arcSize = Size(size.width - strokeW, size.height - strokeW)
                    drawArc(
                        color = track,
                        startAngle = 135f,
                        sweepAngle = 270f,
                        useCenter = false,
                        topLeft = Offset(pad, pad),
                        size = arcSize,
                        style = Stroke(width = strokeW, cap = StrokeCap.Round)
                    )
                    if (clamped > 0.3f) {
                        drawArc(
                            color = accent,
                            startAngle = 135f,
                            sweepAngle = 270f * (clamped / 100f),
                            useCenter = false,
                            topLeft = Offset(pad, pad),
                            size = arcSize,
                            style = Stroke(width = strokeW, cap = StrokeCap.Round)
                        )
                    }
                }
                Text(
                    text = centerText,
                    fontFamily = FontFamily.Monospace,
                    fontWeight = FontWeight.Bold,
                    fontSize = 15.sp,
                    maxLines = 1,
                    softWrap = false,
                    overflow = TextOverflow.Ellipsis,
                    color = MaterialTheme.colorScheme.onSurface
                )
            }
            Spacer(Modifier.height(6.dp))
            Text(
                text = subText,
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
        }
    }
}

@Composable
fun NativeAreaChart(
    title: String,
    primaryValues: List<Float>,
    secondaryValues: List<Float> = emptyList(),
    unit: String = "%",
    isDark: Boolean,
    primaryLevel: String = "nominal",
    secondaryLevel: String = "info",
    maxFixed: Float? = null,
    rightAxisValues: List<Float> = emptyList(),
    rightAxisUnit: String = "°C",
    rightAxisLevel: String = "temp",
    primaryLabel: String = "",
    secondaryLabel: String = "",
    rightAxisLabel: String = "",
    onExpand: (() -> Unit)? = null,
    modifier: Modifier = Modifier
) {
    val ctx = LocalContext.current
    val pal = LocalCockpitPalette.current
    val cPrimary = themeSemanticColor(primaryLevel, isDark)
    val cSecondary = themeSemanticColor(secondaryLevel, isDark)
    val cRight = themeSemanticColor(rightAxisLevel, isDark)
    val gridColor = MaterialTheme.colorScheme.onSurface.copy(alpha = if (isDark) 0.14f else 0.10f)
    val meanColor = MaterialTheme.colorScheme.onSurface.copy(alpha = if (isDark) 0.42f else 0.34f)

    val validPrimary = primaryValues.filter { !it.isNaN() && !it.isInfinite() }
    val validSecondary = secondaryValues.filter { !it.isNaN() && !it.isInfinite() }
    val validRight = rightAxisValues.filter { !it.isNaN() && !it.isInfinite() }

    val peakVal = max(validPrimary.maxOrNull() ?: 0f, validSecondary.maxOrNull() ?: 0f)
    val avgVal = if (validPrimary.isNotEmpty()) validPrimary.average().toFloat() else 0f
    val curVal = validPrimary.lastOrNull() ?: 0f
    val maxY = maxFixed ?: max(peakVal * 1.15f, 1f)
    val rMax = if (validRight.isNotEmpty()) max((validRight.maxOrNull() ?: 80f) + 5f, 50f) else 100f
    val rMin = if (validRight.isNotEmpty()) min((validRight.minOrNull() ?: 20f) - 5f, rMax - 15f).coerceAtLeast(0f) else 0f

    var selectedIndex by remember(primaryValues.size) { mutableStateOf<Int?>(null) }

    ElevatedCard(modifier = modifier.fillMaxWidth(), shape = MaterialTheme.shapes.medium) {
        Column(modifier = Modifier.padding(if (pal.isDense) 10.dp else 14.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = title,
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f)
                )
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    val badgeTxt = if (validRight.isNotEmpty()) {
                        "${formatChartValue(curVal, unit)} · ${String.format("%.0f%s", validRight.last(), rightAxisUnit)}"
                    } else {
                        formatChartValue(curVal, unit)
                    }
                    Text(
                        text = badgeTxt,
                        fontFamily = FontFamily.Monospace,
                        fontWeight = FontWeight.Bold,
                        fontSize = 13.sp,
                        color = cPrimary
                    )
                    if (onExpand != null) {
                        IconButton(
                            onClick = onExpand,
                            modifier = Modifier.size(28.dp)
                        ) {
                            Icon(
                                Icons.Default.OpenInFull,
                                contentDescription = I18nDictionary.t(ctx, "charts.history_inspect", "Historial"),
                                modifier = Modifier.size(16.dp),
                                tint = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }
                }
            }

            Spacer(Modifier.height(6.dp))

            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(116.dp)
                    .pointerInput(primaryValues) {
                        detectTapGestures { offset ->
                            if (primaryValues.isNotEmpty()) {
                                val idx = ((offset.x / size.width.coerceAtLeast(1)) * (primaryValues.size - 1))
                                    .toInt()
                                    .coerceIn(0, primaryValues.lastIndex)
                                selectedIndex = if (selectedIndex == idx) null else idx
                            }
                        }
                    }
                    .pointerInput(primaryValues) {
                        detectHorizontalDragGestures(
                            onHorizontalDrag = { change, _ ->
                                change.consume()
                                if (primaryValues.isNotEmpty()) {
                                    val idx = ((change.position.x / size.width.coerceAtLeast(1)) * (primaryValues.size - 1))
                                        .toInt()
                                        .coerceIn(0, primaryValues.lastIndex)
                                    selectedIndex = idx
                                }
                            }
                        )
                    }
            ) {
                Canvas(modifier = Modifier.fillMaxSize()) {
                    val w = size.width
                    val h = size.height
                    for (step in 1..3) {
                        val y = h * step / 4f
                        drawLine(
                            color = gridColor,
                            start = Offset(0f, y),
                            end = Offset(w, y),
                            strokeWidth = 1.dp.toPx()
                        )
                    }

                    // Línea discontinua de media (Zeus Vision)
                    if (validPrimary.size >= 2) {
                        val meanY = h - ((avgVal / maxY).coerceIn(0f, 1f) * (h - 6f)) - 3f
                        drawLine(
                            color = meanColor,
                            start = Offset(0f, meanY),
                            end = Offset(w, meanY),
                            strokeWidth = 1.2.dp.toPx(),
                            pathEffect = PathEffect.dashPathEffect(floatArrayOf(10f, 8f), 0f)
                        )
                    }

                    fun drawSeries(vals: List<Float>, col: Color, fillArea: Boolean, minBound: Float, maxBound: Float, dashed: Boolean = false) {
                        val pts = vals.mapIndexedNotNull { i, v ->
                            if (v.isNaN() || v.isInfinite()) null else {
                                val x = if (vals.size <= 1) w else (i.toFloat() / (vals.size - 1).toFloat()) * w
                                val span = (maxBound - minBound).coerceAtLeast(0.01f)
                                val norm = ((v - minBound) / span).coerceIn(0f, 1f)
                                val y = h - (norm * (h - 8f)) - 4f
                                Offset(x, y)
                            }
                        }
                        if (pts.size < 2) return
                        val strokePath = Path().apply {
                            moveTo(pts.first().x, pts.first().y)
                            for (i in 1 until pts.size) {
                                lineTo(pts[i].x, pts[i].y)
                            }
                        }
                        if (fillArea) {
                            val areaPath = Path().apply {
                                addPath(strokePath)
                                lineTo(pts.last().x, h)
                                lineTo(pts.first().x, h)
                                close()
                            }
                            drawPath(
                                path = areaPath,
                                brush = Brush.verticalGradient(
                                    colors = listOf(col.copy(alpha = 0.28f), col.copy(alpha = 0.02f))
                                )
                            )
                        }
                        drawPath(
                            path = strokePath,
                            color = col,
                            style = Stroke(
                                width = if (dashed) 1.7.dp.toPx() else 2.2.dp.toPx(),
                                cap = StrokeCap.Round,
                                pathEffect = if (dashed) PathEffect.dashPathEffect(floatArrayOf(9f, 6f), 0f) else null
                            )
                        )
                    }

                    if (secondaryValues.size >= 2) {
                        drawSeries(secondaryValues, cSecondary, fillArea = false, minBound = 0f, maxBound = maxY)
                    }
                    if (primaryValues.size >= 2) {
                        drawSeries(primaryValues, cPrimary, fillArea = true, minBound = 0f, maxBound = maxY)
                    }
                    if (rightAxisValues.size >= 2) {
                        drawSeries(rightAxisValues, cRight, fillArea = false, minBound = rMin, maxBound = rMax, dashed = true)
                    }

                    val sel = selectedIndex
                    if (sel != null && sel in primaryValues.indices) {
                        val sx = if (primaryValues.size <= 1) w else (sel.toFloat() / (primaryValues.size - 1).toFloat()) * w
                        drawLine(
                            color = cPrimary.copy(alpha = 0.7f),
                            start = Offset(sx, 0f),
                            end = Offset(sx, h),
                            strokeWidth = 1.2.dp.toPx()
                        )
                        val sv = primaryValues[sel]
                        if (!sv.isNaN()) {
                            val sy = h - ((sv / maxY).coerceIn(0f, 1f) * (h - 8f)) - 4f
                            drawCircle(color = cPrimary, radius = 4.dp.toPx(), center = Offset(sx, sy))
                        }
                    }
                }

                // Etiquetas discretas del eje Y izquierdo y derecho
                Row(
                    modifier = Modifier.fillMaxSize(),
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Column(
                        modifier = Modifier.fillMaxHeight(),
                        verticalArrangement = Arrangement.SpaceBetween
                    ) {
                        Text(formatChartValue(maxY, unit), fontFamily = FontFamily.Monospace, fontSize = 9.sp, color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.75f))
                        Text(formatChartValue(0f, unit), fontFamily = FontFamily.Monospace, fontSize = 9.sp, color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.75f))
                    }
                    if (validRight.isNotEmpty()) {
                        Column(
                            modifier = Modifier.fillMaxHeight(),
                            verticalArrangement = Arrangement.SpaceBetween,
                            horizontalAlignment = Alignment.End
                        ) {
                            Text(String.format("%.0f%s", rMax, rightAxisUnit), fontFamily = FontFamily.Monospace, fontSize = 9.sp, color = cRight)
                            Text(String.format("%.0f%s", rMin, rightAxisUnit), fontFamily = FontFamily.Monospace, fontSize = 9.sp, color = cRight)
                        }
                    }
                }
            }

            Spacer(Modifier.height(6.dp))
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                val avgLbl = I18nDictionary.t(ctx, "charts.stat_avg", "Media")
                val peakLbl = I18nDictionary.t(ctx, "charts.stat_peak", "Pico")
                val selIdx = selectedIndex
                if (selIdx != null && selIdx in primaryValues.indices) {
                    val v1 = formatChartValue(primaryValues[selIdx], unit)
                    val v2 = if (selIdx in secondaryValues.indices && !secondaryValues[selIdx].isNaN()) {
                        " · ${secondaryLabel.ifBlank { "S2" }} ${formatChartValue(secondaryValues[selIdx], unit)}"
                    } else ""
                    val v3 = if (selIdx in rightAxisValues.indices && !rightAxisValues[selIdx].isNaN()) {
                        " · ${String.format("%.1f%s", rightAxisValues[selIdx], rightAxisUnit)}"
                    } else ""
                    Text(
                        text = "#${selIdx + 1}: $v1$v2$v3",
                        fontFamily = FontFamily.Monospace,
                        fontSize = 11.sp,
                        color = cPrimary
                    )
                } else {
                    Text(
                        text = "$avgLbl ${formatChartValue(avgVal, unit)} · $peakLbl ${formatChartValue(peakVal, unit)}",
                        fontFamily = FontFamily.Monospace,
                        fontSize = 10.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.weight(1f)
                    )
                }
                if (primaryLabel.isNotBlank() || secondaryLabel.isNotBlank() || rightAxisLabel.isNotBlank()) {
                    val parts = buildList {
                        if (primaryLabel.isNotBlank()) add(primaryLabel)
                        if (secondaryLabel.isNotBlank()) add(secondaryLabel)
                        if (rightAxisLabel.isNotBlank() && validRight.isNotEmpty()) add(rightAxisLabel)
                    }
                    Text(
                        text = parts.joinToString(" / "),
                        fontFamily = FontFamily.Monospace,
                        fontSize = 10.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                }
            }
        }
    }
}

data class StackedSeriesItem(
    val label: String,
    val values: List<Float>,
    val color: Color,
    val avg: Float = 0f,
    val peak: Float = 0f,
    val last: Float = 0f
)

@Composable
fun NativeStackedAreaChart(
    title: String,
    series: List<StackedSeriesItem>,
    unit: String,
    isDark: Boolean,
    modifier: Modifier = Modifier
) {
    val ctx = LocalContext.current
    val gridColor = if (isDark) Color(0x33F5F4F2) else Color(0x220F1F10)
    val nPts = series.maxOfOrNull { it.values.size } ?: 0
    val stackedMax = remember(series) {
        if (nPts == 0) 1f else {
            (0 until nPts).maxOf { i ->
                series.sumOf { s -> (s.values.getOrNull(i) ?: 0f).toDouble().coerceAtLeast(0.0) }.toFloat()
            }.coerceAtLeast(1f)
        }
    }
    var selectedIdx by remember(nPts) { mutableStateOf<Int?>(null) }

    ElevatedCard(modifier = modifier.fillMaxWidth(), shape = RoundedCornerShape(18.dp)) {
        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Text(title, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold)
                Text(
                    "${I18nDictionary.t(ctx, "charts.stat_peak", "Pico")}: ${formatChartValue(stackedMax, unit)}",
                    fontFamily = FontFamily.Monospace,
                    fontSize = 11.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
            if (nPts < 2 || series.isEmpty()) {
                Text(
                    I18nDictionary.t(ctx, "apps.process_history_empty", "Sin suficiente historial apilado aún..."),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            } else {
                val cursorColor = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.65f)
                Canvas(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(142.dp)
                        .pointerInput(nPts) {
                            detectTapGestures { offset ->
                                val idx = ((offset.x / size.width.coerceAtLeast(1)) * (nPts - 1)).toInt().coerceIn(0, nPts - 1)
                                selectedIdx = if (selectedIdx == idx) null else idx
                            }
                        }
                ) {
                    val w = size.width
                    val h = size.height
                    for (step in 1..3) {
                        val y = h * step / 4f
                        drawLine(gridColor, Offset(0f, y), Offset(w, y), 1.dp.toPx())
                    }
                    val cumulativePrev = FloatArray(nPts) { 0f }
                    series.forEach { s ->
                        val topPts = ArrayList<Offset>(nPts)
                        val botPts = ArrayList<Offset>(nPts)
                        for (i in 0 until nPts) {
                            val v = (s.values.getOrNull(i) ?: 0f).coerceAtLeast(0f)
                            val y0 = cumulativePrev[i]
                            val y1 = y0 + v
                            cumulativePrev[i] = y1
                            val x = if (nPts <= 1) w else (i.toFloat() / (nPts - 1).toFloat()) * w
                            val py1 = h - ((y1 / stackedMax).coerceIn(0f, 1f) * (h - 6f)) - 3f
                            val py0 = h - ((y0 / stackedMax).coerceIn(0f, 1f) * (h - 6f)) - 3f
                            topPts.add(Offset(x, py1))
                            botPts.add(Offset(x, py0))
                        }
                        if (topPts.size >= 2) {
                            val area = Path().apply {
                                moveTo(topPts.first().x, topPts.first().y)
                                for (i in 1 until topPts.size) lineTo(topPts[i].x, topPts[i].y)
                                for (i in botPts.lastIndex downTo 0) lineTo(botPts[i].x, botPts[i].y)
                                close()
                            }
                            drawPath(area, color = s.color.copy(alpha = 0.55f))
                            val topLine = Path().apply {
                                moveTo(topPts.first().x, topPts.first().y)
                                for (i in 1 until topPts.size) lineTo(topPts[i].x, topPts[i].y)
                            }
                            drawPath(topLine, color = s.color, style = Stroke(width = 1.6.dp.toPx()))
                        }
                    }
                    val sel = selectedIdx
                    if (sel != null && sel in 0 until nPts) {
                        val sx = if (nPts <= 1) w else (sel.toFloat() / (nPts - 1).toFloat()) * w
                        drawLine(
                            color = cursorColor,
                            start = Offset(sx, 0f),
                            end = Offset(sx, h),
                            strokeWidth = 1.2.dp.toPx()
                        )
                    }
                }

                series.take(8).forEach { item ->
                    val sel = selectedIdx
                    val showVal = if (sel != null && sel in item.values.indices) item.values[sel] else item.last
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Row(
                            modifier = Modifier.weight(1f),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(6.dp)
                        ) {
                            Canvas(Modifier.size(9.dp)) {
                                drawCircle(color = item.color)
                            }
                            Text(item.label, style = MaterialTheme.typography.bodySmall, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        }
                        Text(
                            "${I18nDictionary.t(ctx, "charts.stat_avg", "Media")} ${formatChartValue(item.avg, unit)} · ${formatChartValue(showVal, unit)}",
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

@Composable
fun NativeHorizontalBarRow(
    label: String,
    percent: Float,
    rightText: String,
    isDark: Boolean,
    level: String? = null,
    maxValue: Float = 100f
) {
    val normMax = maxValue.coerceAtLeast(0.01f)
    val pctScaled = ((percent / normMax) * 100f).coerceIn(0f, 100f)
    val frac = (pctScaled / 100f).coerceIn(0f, 1f)
    val effLevel = level ?: when {
        pctScaled >= 90f -> "critical"
        pctScaled >= 75f -> "warning"
        else -> "nominal"
    }
    val col = statusSemanticColor(effLevel, isDark)
    val trackColor = if (isDark) Color(0xFF1F3223) else Color(0xFFE6E5DF)

    Column(modifier = Modifier.fillMaxWidth().padding(vertical = 3.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                text = label,
                style = MaterialTheme.typography.bodySmall,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.weight(1f)
            )
            Spacer(Modifier.width(8.dp))
            Text(
                text = rightText,
                fontFamily = FontFamily.Monospace,
                fontSize = 11.sp,
                fontWeight = FontWeight.SemiBold,
                color = MaterialTheme.colorScheme.onSurface
            )
        }
        Spacer(Modifier.height(4.dp))
        Canvas(modifier = Modifier.fillMaxWidth().height(6.dp)) {
            drawRoundRect(
                color = trackColor,
                size = size,
                cornerRadius = CornerRadius(3.dp.toPx(), 3.dp.toPx())
            )
            if (frac > 0.005f) {
                drawRoundRect(
                    color = col,
                    size = Size(size.width * frac, size.height),
                    cornerRadius = CornerRadius(3.dp.toPx(), 3.dp.toPx())
                )
            }
        }
    }
}

data class GeoPin(
    val id: String,
    val label: String,
    val lat: Float,
    val lon: Float,
    val level: String = "nominal"
)

private data class GeoCluster(
    val x: Float,
    val y: Float,
    val representative: GeoPin,
    val pins: List<GeoPin>
)

@Composable
fun NativeGeoMapCanvas(
    points: List<GeoPin>,
    serverLat: Float?,
    serverLon: Float?,
    isDark: Boolean,
    selectedPinId: String?,
    onSelectPin: (GeoPin) -> Unit,
    apiService: ApiService? = null,
    activeUrl: String = "",
    modifier: Modifier = Modifier
) {
    val ctx = LocalContext.current
    var tileZoom by remember { mutableFloatStateOf(2.0f) }
    var centerLat by remember { mutableFloatStateOf(25.0f) }
    var centerLon by remember { mutableFloatStateOf(5.0f) }
    var mapSize by remember { mutableStateOf(IntSize.Zero) }
    var tileTick by remember { mutableIntStateOf(0) }
    val tileCache = remember {
        object : LinkedHashMap<String, ImageBitmap?>(96, 0.75f, true) {
            override fun removeEldestEntry(eldest: MutableMap.MutableEntry<String, ImageBitmap?>?): Boolean = size > 96
        }
    }

    val oceanColor = if (isDark) Color(0xFF0E1418) else Color(0xFFE5ECF2)
    val landFill = if (isDark) Color(0xFF1A252B) else Color(0xFFD5DDD7)
    val landStroke = if (isDark) Color(0xFF2B3B44) else Color(0xFFB5C0B8)
    val arcColor = if (isDark) Color(0x88C6F19D) else Color(0x881E6B38)

    fun latLonToWorld(lat: Double, lon: Double, z: Double): Pair<Double, Double> {
        val latC = lat.coerceIn(-85.0511, 85.0511)
        val lonC = (((lon + 180.0) % 360.0) + 360.0) % 360.0 - 180.0
        val world = 256.0 * 2.0.pow(z)
        val x = (lonC + 180.0) / 360.0 * world
        val rad = Math.toRadians(latC)
        val y = (1.0 - ln(tan(rad) + (1.0 / cos(rad))) / PI) / 2.0 * world
        return x to y
    }

    fun worldToLatLon(wx: Double, wy: Double, z: Double): Pair<Float, Float> {
        val world = 256.0 * 2.0.pow(z)
        val lon = ((wx / world) * 360.0 - 180.0).coerceIn(-180.0, 180.0)
        val n = PI - 2.0 * PI * (wy / world)
        val lat = Math.toDegrees(atan(0.5 * (exp(n) - exp(-n)))).coerceIn(-78.0, 78.0)
        return lat.toFloat() to lon.toFloat()
    }

    fun projectPoint(lat: Float, lon: Float, w: Float, h: Float, z: Float, cLat: Float, cLon: Float): Offset {
        val (cx, cy) = latLonToWorld(cLat.toDouble(), cLon.toDouble(), z.toDouble())
        val (wx, wy) = latLonToWorld(lat.toDouble(), lon.toDouble(), z.toDouble())
        val world = 256.0 * 2.0.pow(z.toDouble())
        var dx = wx - cx
        if (dx > world / 2.0) dx -= world else if (dx < -world / 2.0) dx += world
        return Offset((w / 2.0 + dx).toFloat(), (h / 2.0 + (wy - cy)).toFloat())
    }

    // Descarga asíncrona de teselas reales Web Mercator (/api/maps/tile/)
    val tileStyle = if (isDark) "dark" else "light"
    LaunchedEffect(activeUrl, tileStyle, tileZoom, centerLat, centerLon, mapSize) {
        if (apiService == null || activeUrl.isBlank() || mapSize.width <= 0 || mapSize.height <= 0) return@LaunchedEffect
        val tz = tileZoom.roundToInt().coerceIn(1, 12)
        val scale = 2.0.pow((tileZoom - tz).toDouble())
        val (cxTz, cyTz) = latLonToWorld(centerLat.toDouble(), centerLon.toDouble(), tz.toDouble())
        val halfW = (mapSize.width / 2.0) / scale
        val halfH = (mapSize.height / 2.0) / scale
        val nTiles = 1 shl tz
        val x0 = floor((cxTz - halfW) / 256.0).toInt()
        val x1 = floor((cxTz + halfW) / 256.0).toInt()
        val y0 = floor((cyTz - halfH) / 256.0).toInt().coerceAtLeast(0)
        val y1 = floor((cyTz + halfH) / 256.0).toInt().coerceAtMost(nTiles - 1)
        var fetchedAny = false
        for (ty in y0..y1) {
            for (tx in x0..x1) {
                val txWrap = ((tx % nTiles) + nTiles) % nTiles
                val key = "$tileStyle:$tz:$txWrap:$ty"
                if (tileCache.containsKey(key)) continue
                val bytes = apiService.apiGetBytes(activeUrl, "/api/maps/tile/$tileStyle/$tz/$txWrap/$ty.png?v=3", timeoutMs = 8000L)
                val bmp = if (bytes != null && bytes.size > 100) {
                    withContext(Dispatchers.Default) {
                        runCatching { BitmapFactory.decodeByteArray(bytes, 0, bytes.size)?.asImageBitmap() }.getOrNull()
                    }
                } else null
                tileCache[key] = bmp
                if (bmp != null) fetchedAny = true
            }
        }
        if (fetchedAny) tileTick++
    }

    val clusters = remember(points, tileZoom, centerLat, centerLon, mapSize) {
        val w = mapSize.width.toFloat()
        val h = mapSize.height.toFloat()
        if (w <= 0f || h <= 0f) emptyList()
        else {
            val raw = points.map { pin ->
                pin to projectPoint(pin.lat, pin.lon, w, h, tileZoom, centerLat, centerLon)
            }
            val result = mutableListOf<GeoCluster>()
            val used = BooleanArray(raw.size)
            for (i in raw.indices) {
                if (used[i]) continue
                used[i] = true
                val (p0, pos0) = raw[i]
                val group = mutableListOf(p0)
                var sx = pos0.x
                var sy = pos0.y
                for (j in i + 1 until raw.size) {
                    if (used[j]) continue
                    val (pj, posj) = raw[j]
                    if (hypot((posj.x - pos0.x).toDouble(), (posj.y - pos0.y).toDouble()) < 34.0) {
                        used[j] = true
                        group.add(pj)
                        sx += posj.x
                        sy += posj.y
                    }
                }
                val rep = group.firstOrNull { it.level == "critical" }
                    ?: group.firstOrNull { it.level == "warning" }
                    ?: p0
                result.add(GeoCluster(sx / group.size, sy / group.size, rep, group))
            }
            result
        }
    }

    ElevatedCard(modifier = modifier.fillMaxWidth(), shape = RoundedCornerShape(18.dp)) {
        Column(modifier = Modifier.padding(12.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = "${I18nDictionary.t(ctx, "network.map_title", "Mapa GeoIP")} (${points.size})",
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f)
                )
                Row(horizontalArrangement = Arrangement.spacedBy(2.dp)) {
                    IconButton(onClick = { tileZoom = (tileZoom + 0.6f).coerceIn(1.5f, 12f) }, modifier = Modifier.size(32.dp)) {
                        Icon(Icons.Default.ZoomIn, contentDescription = "+", modifier = Modifier.size(18.dp))
                    }
                    IconButton(onClick = { tileZoom = (tileZoom - 0.6f).coerceIn(1.5f, 12f) }, modifier = Modifier.size(32.dp)) {
                        Icon(Icons.Default.ZoomOut, contentDescription = "-", modifier = Modifier.size(18.dp))
                    }
                    IconButton(onClick = { tileZoom = 2.0f; centerLat = 25.0f; centerLon = 5.0f }, modifier = Modifier.size(32.dp)) {
                        Icon(Icons.Default.CenterFocusStrong, contentDescription = "Reset", modifier = Modifier.size(18.dp))
                    }
                }
            }

            // Botonera de desplazamiento accesible por D-Pad para Android TV
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    I18nDictionary.t(ctx, "network.map_destinations_visible", "Nodos visibles: {count}", params = mapOf("count" to points.size)),
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Row(horizontalArrangement = Arrangement.spacedBy(2.dp)) {
                    fun panByPx(dx: Double, dy: Double) {
                        val (wx, wy) = latLonToWorld(centerLat.toDouble(), centerLon.toDouble(), tileZoom.toDouble())
                        val world = 256.0 * 2.0.pow(tileZoom.toDouble())
                        val (nLat, nLon) = worldToLatLon(wx + dx, (wy + dy).coerceIn(0.0, world), tileZoom.toDouble())
                        centerLat = nLat
                        centerLon = nLon
                    }
                    IconButton(onClick = { panByPx(-90.0, 0.0) }, modifier = Modifier.size(28.dp)) {
                        Icon(Icons.AutoMirrored.Filled.KeyboardArrowLeft, contentDescription = "Izquierda", modifier = Modifier.size(16.dp))
                    }
                    IconButton(onClick = { panByPx(0.0, -70.0) }, modifier = Modifier.size(28.dp)) {
                        Icon(Icons.Default.KeyboardArrowUp, contentDescription = "Arriba", modifier = Modifier.size(16.dp))
                    }
                    IconButton(onClick = { panByPx(0.0, 70.0) }, modifier = Modifier.size(28.dp)) {
                        Icon(Icons.Default.KeyboardArrowDown, contentDescription = "Abajo", modifier = Modifier.size(16.dp))
                    }
                    IconButton(onClick = { panByPx(90.0, 0.0) }, modifier = Modifier.size(28.dp)) {
                        Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, contentDescription = "Derecha", modifier = Modifier.size(16.dp))
                    }
                }
            }

            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(250.dp)
                    .clip(RoundedCornerShape(14.dp))
                    .onSizeChanged { mapSize = it }
                    .pointerInput(Unit) {
                        detectTransformGestures { _, pan, gestureZoom, _ ->
                            val newZ = (tileZoom + ln(gestureZoom.toDouble().coerceAtLeast(0.5)) / ln(2.0)).toFloat().coerceIn(1.5f, 12f)
                            val (wx, wy) = latLonToWorld(centerLat.toDouble(), centerLon.toDouble(), newZ.toDouble())
                            val world = 256.0 * 2.0.pow(newZ.toDouble())
                            val (nLat, nLon) = worldToLatLon(wx - pan.x, (wy - pan.y).coerceIn(0.0, world), newZ.toDouble())
                            tileZoom = newZ
                            centerLat = nLat
                            centerLon = nLon
                        }
                    }
                    .pointerInput(clusters) {
                        detectTapGestures { tap ->
                            val hit = clusters.minByOrNull { hypot((it.x - tap.x).toDouble(), (it.y - tap.y).toDouble()) }
                            if (hit != null && hypot((hit.x - tap.x).toDouble(), (hit.y - tap.y).toDouble()) < 36.0) {
                                onSelectPin(hit.representative)
                            }
                        }
                    }
            ) {
                Canvas(modifier = Modifier.fillMaxSize()) {
                    // Suscripción reactiva a nuevas teselas decodificadas
                    @Suppress("UNUSED_EXPRESSION")
                    tileTick
                    val w = size.width
                    val h = size.height
                    drawRect(color = oceanColor)

                    val continents = listOf(
                        listOf(70f to -165f, 70f to -55f, 45f to -52f, 25f to -80f, 10f to -84f, 15f to -95f, 32f to -117f, 55f to -135f),
                        listOf(12f to -78f, 10f to -60f, -5f to -35f, -25f to -45f, -55f to -68f, -45f to -75f, -5f to -81f),
                        listOf(70f to -10f, 70f to 40f, 55f to 58f, 40f to 42f, 36f to -6f, 48f to -5f, 60f to 5f),
                        listOf(35f to -16f, 32f to 32f, 12f to 50f, -15f to 40f, -35f to 20f, -18f to 12f, 5f to 5f, 15f to -17f),
                        listOf(70f to 40f, 70f to 170f, 50f to 142f, 22f to 114f, 8f to 105f, 10f to 77f, 25f to 62f, 38f to 42f),
                        listOf(-12f to 130f, -20f to 152f, -38f to 145f, -35f to 115f, -22f to 114f)
                    )
                    continents.forEach { poly ->
                        val p = Path()
                        poly.forEachIndexed { idx, (la, lo) ->
                            val pt = projectPoint(la, lo, w, h, tileZoom, centerLat, centerLon)
                            if (idx == 0) p.moveTo(pt.x, pt.y) else p.lineTo(pt.x, pt.y)
                        }
                        p.close()
                        drawPath(p, color = landFill)
                        drawPath(p, color = landStroke, style = Stroke(width = 1.dp.toPx()))
                    }

                    // Teselas cartográficas reales Web Mercator
                    val tz = tileZoom.roundToInt().coerceIn(1, 12)
                    val scale = 2.0.pow((tileZoom - tz).toDouble())
                    val tilePx = (256.0 * scale).toFloat()
                    val (cxTz, cyTz) = latLonToWorld(centerLat.toDouble(), centerLon.toDouble(), tz.toDouble())
                    val halfW = (w / 2.0) / scale
                    val halfH = (h / 2.0) / scale
                    val nTiles = 1 shl tz
                    val x0 = floor((cxTz - halfW) / 256.0).toInt()
                    val x1 = floor((cxTz + halfW) / 256.0).toInt()
                    val y0 = floor((cyTz - halfH) / 256.0).toInt().coerceAtLeast(0)
                    val y1 = floor((cyTz + halfH) / 256.0).toInt().coerceAtMost(nTiles - 1)
                    for (ty in y0..y1) {
                        for (tx in x0..x1) {
                            val txWrap = ((tx % nTiles) + nTiles) % nTiles
                            val bmp = tileCache["$tileStyle:$tz:$txWrap:$ty"] ?: continue
                            val dx = (w / 2.0 + (tx * 256.0 - cxTz) * scale).toFloat().roundToInt()
                            val dy = (h / 2.0 + (ty * 256.0 - cyTz) * scale).toFloat().roundToInt()
                            val sz = ceil(tilePx.toDouble()).toInt() + 1
                            drawImage(
                                image = bmp,
                                dstOffset = IntOffset(dx, dy),
                                dstSize = IntSize(sz, sz)
                            )
                        }
                    }

                    val srvOffset = if (serverLat != null && serverLon != null) {
                        projectPoint(serverLat, serverLon, w, h, tileZoom, centerLat, centerLon)
                    } else null

                    clusters.forEach { cl ->
                        val pos = Offset(cl.x, cl.y)
                        val pin = cl.representative
                        val pinColor = statusSemanticColor(pin.level, isDark)
                        if (srvOffset != null) {
                            val mid = Offset(
                                (srvOffset.x + pos.x) / 2f,
                                min(srvOffset.y, pos.y) - 22f * (tileZoom / 2f).coerceIn(0.8f, 2f)
                            )
                            val arcPath = Path().apply {
                                moveTo(srvOffset.x, srvOffset.y)
                                quadraticBezierTo(mid.x, mid.y, pos.x, pos.y)
                            }
                            drawPath(arcPath, color = arcColor, style = Stroke(width = 1.4.dp.toPx()))
                        }
                        val isSel = cl.pins.any { it.id == selectedPinId }
                        val baseR = if (cl.pins.size > 1) 9.dp.toPx() else if (isSel) 8.dp.toPx() else 5.5.dp.toPx()
                        if (isSel || cl.pins.size > 1) {
                            drawCircle(color = pinColor.copy(alpha = 0.25f), radius = baseR + 5.dp.toPx(), center = pos)
                        }
                        drawCircle(color = pinColor, radius = baseR, center = pos)
                        drawCircle(color = oceanColor, radius = if (cl.pins.size > 1) 2.5.dp.toPx() else 1.8.dp.toPx(), center = pos)
                    }

                    if (srvOffset != null) {
                        val okCol = statusSemanticColor("nominal", isDark)
                        drawCircle(color = okCol.copy(alpha = 0.28f), radius = 11.dp.toPx(), center = srvOffset)
                        drawCircle(color = okCol, radius = 5.dp.toPx(), center = srvOffset)
                    }
                }
            }
        }
    }
}
