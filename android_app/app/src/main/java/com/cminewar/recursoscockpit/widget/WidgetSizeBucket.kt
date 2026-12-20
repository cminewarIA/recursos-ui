package com.cminewar.recursoscockpit.widget

import android.appwidget.AppWidgetManager
import android.os.Bundle
import android.util.SizeF

enum class WidgetSizeBucket(val maxSeriesPoints: Int) {
    COMPACT_1X1(0),
    MEDIUM_2X1(0),
    WIDE_3X2(16),
    EXPANDED_4X2(24),
    MAX_4X4(32);

    companion object {
        fun fromDp(widthDp: Float, heightDp: Float): WidgetSizeBucket = when {
            widthDp < 130f || heightDp < 100f -> COMPACT_1X1
            heightDp < 145f -> MEDIUM_2X1
            widthDp < 250f -> WIDE_3X2
            heightDp < 260f -> EXPANDED_4X2
            else -> MAX_4X4
        }

        fun fromOptions(options: Bundle, isLandscape: Boolean): WidgetSizeBucket {
            val w = if (isLandscape) {
                options.getInt(AppWidgetManager.OPTION_APPWIDGET_MAX_WIDTH, 160)
            } else {
                options.getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_WIDTH, 160)
            }
            val h = if (isLandscape) {
                options.getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_HEIGHT, 90)
            } else {
                options.getInt(AppWidgetManager.OPTION_APPWIDGET_MAX_HEIGHT, 90)
            }
            return fromDp(w.toFloat(), h.toFloat())
        }

        /** Conjuntos representativos para API 31+ RemoteViews(Map<SizeF, RemoteViews>). */
        fun responsiveSizeAnchors(): List<Pair<SizeF, WidgetSizeBucket>> = listOf(
            SizeF(56f, 56f) to COMPACT_1X1,
            SizeF(140f, 70f) to MEDIUM_2X1,
            SizeF(180f, 155f) to WIDE_3X2,
            SizeF(270f, 160f) to EXPANDED_4X2,
            SizeF(290f, 280f) to MAX_4X4
        )
    }
}
