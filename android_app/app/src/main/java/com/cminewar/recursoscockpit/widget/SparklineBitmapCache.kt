package com.cminewar.recursoscockpit.widget

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.DashPathEffect
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Path
import android.graphics.Shader
import android.util.LruCache
import kotlin.math.max
import kotlin.math.roundToInt

private data class SparklineCacheKey(
    val metricTag: String,
    val widthPx: Int,
    val heightPx: Int,
    val bgColor: Int,
    val primaryColor: Int,
    val secondaryColor: Int,
    val seriesHash: Int
)

/**
 * Caché LRU de bitmaps RGB_565 para sparklines de RemoteViews.
 * Usar RGB_565 + tamaños compactos garantiza que el lote completo de los 5 buckets
 * en API 31+ quede muy por debajo del límite de 1 MB de transacciones Binder IPC.
 */
object SparklineBitmapCache {
    private val cache = object : LruCache<SparklineCacheKey, Bitmap>(2 * 1024 * 1024) {
        override fun sizeOf(key: SparklineCacheKey, value: Bitmap): Int = value.allocationByteCount
    }

    fun getOrRender(
        metricTag: String,
        primarySeries: List<Float>,
        secondarySeries: List<Float>? = null,
        widthPx: Int,
        heightPx: Int,
        bgColor: Int,
        primaryColor: Int,
        secondaryColor: Int = Color.TRANSPARENT,
        fixedMax: Float? = 100f
    ): Bitmap {
        val safeW = widthPx.coerceIn(72, 260)
        val safeH = heightPx.coerceIn(24, 64)
        val pNorm = primarySeries.takeLast(32)
        val sNorm = secondarySeries?.takeLast(32)

        val hash = buildHash(pNorm, sNorm, fixedMax)
        val key = SparklineCacheKey(metricTag, safeW, safeH, bgColor, primaryColor, secondaryColor, hash)
        cache.get(key)?.let { cached ->
            if (!cached.isRecycled) return cached
        }

        val bmp = Bitmap.createBitmap(safeW, safeH, Bitmap.Config.RGB_565)
        val canvas = Canvas(bmp)
        canvas.drawColor(bgColor)
        drawSeries(canvas, pNorm, sNorm, safeW.toFloat(), safeH.toFloat(), primaryColor, secondaryColor, fixedMax)
        cache.put(key, bmp)
        return bmp
    }

    fun clear() = cache.evictAll()

    private fun buildHash(primary: List<Float>, secondary: List<Float>?, fixedMax: Float?): Int {
        var h = (fixedMax ?: -1f).roundToInt()
        for (v in primary) h = 31 * h + (v * 2f).roundToInt()
        if (secondary != null) {
            h = 31 * h + 997
            for (v in secondary) h = 31 * h + (v * 2f).roundToInt()
        }
        return h
    }

    private fun drawSeries(
        canvas: Canvas,
        primary: List<Float>,
        secondary: List<Float>?,
        w: Float,
        h: Float,
        primaryColor: Int,
        secondaryColor: Int,
        fixedMax: Float?
    ) {
        val pad = 3f
        val plotW = (w - pad * 2f).coerceAtLeast(1f)
        val plotH = (h - pad * 2f).coerceAtLeast(1f)

        // Línea base sutil incluso cuando no hay suficientes muestras todavía
        val basePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            style = Paint.Style.STROKE
            color = Color.argb(45, Color.red(primaryColor), Color.green(primaryColor), Color.blue(primaryColor))
            strokeWidth = 1f
        }
        canvas.drawLine(pad, h - pad, w - pad, h - pad, basePaint)

        if (primary.size < 2) return

        val maxVal = fixedMax ?: max(
            1f,
            max(primary.maxOrNull() ?: 1f, secondary?.maxOrNull() ?: 0f) * 1.12f
        )

        fun buildLine(values: List<Float>): Path {
            val path = Path()
            val stepX = plotW / (values.size - 1).coerceAtLeast(1)
            values.forEachIndexed { idx, raw ->
                val safe = if (raw.isNaN() || raw.isInfinite()) 0f else raw
                val x = pad + idx * stepX
                val y = pad + plotH * (1f - (safe.coerceIn(0f, maxVal) / maxVal))
                if (idx == 0) path.moveTo(x, y) else path.lineTo(x, y)
            }
            return path
        }

        val linePath = buildLine(primary)
        val fillPath = Path(linePath).apply {
            lineTo(pad + plotW, h - pad)
            lineTo(pad, h - pad)
            close()
        }

        val fillPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            style = Paint.Style.FILL
            shader = LinearGradient(
                0f, pad, 0f, h - pad,
                Color.argb(80, Color.red(primaryColor), Color.green(primaryColor), Color.blue(primaryColor)),
                Color.argb(8, Color.red(primaryColor), Color.green(primaryColor), Color.blue(primaryColor)),
                Shader.TileMode.CLAMP
            )
        }
        canvas.drawPath(fillPath, fillPaint)

        val strokePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            style = Paint.Style.STROKE
            color = primaryColor
            strokeWidth = 2.4f
            strokeCap = Paint.Cap.ROUND
            strokeJoin = Paint.Join.ROUND
        }
        canvas.drawPath(linePath, strokePaint)

        if (!secondary.isNullOrEmpty() && secondary.size >= 2 && secondaryColor != Color.TRANSPARENT) {
            val secPaint = Paint(strokePaint).apply {
                color = secondaryColor
                strokeWidth = 1.9f
                pathEffect = DashPathEffect(floatArrayOf(6f, 4f), 0f)
            }
            canvas.drawPath(buildLine(secondary), secPaint)
        }
    }
}
