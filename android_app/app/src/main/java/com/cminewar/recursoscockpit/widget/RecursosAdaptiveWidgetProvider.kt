package com.cminewar.recursoscockpit.widget

import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.res.Configuration
import android.graphics.Color
import android.os.Build
import android.os.Bundle
import android.util.SizeF
import android.view.View
import android.widget.RemoteViews
import com.cminewar.recursoscockpit.MainActivity
import com.cminewar.recursoscockpit.R
import com.cminewar.recursoscockpit.data.DEFAULT_ANDROID_THEMES
import com.cminewar.recursoscockpit.data.FALLBACK_DARK_PALETTE
import com.cminewar.recursoscockpit.data.FALLBACK_LIGHT_PALETTE
import com.cminewar.recursoscockpit.data.NativeThemePalette
import com.cminewar.recursoscockpit.data.SecurePreferences
import com.cminewar.recursoscockpit.data.parseRemoteThemesCatalog
import com.cminewar.recursoscockpit.i18n.I18nDictionary
import org.json.JSONObject
import java.util.Locale
import kotlin.math.roundToInt

class RecursosAdaptiveWidgetProvider : AppWidgetProvider() {

    override fun onEnabled(context: Context) {
        super.onEnabled(context)
        val appCtx = context.applicationContext
        WidgetPowerScheduler(appCtx).ensurePeriodicBackgroundWork()
        WidgetSyncCoordinator.ensurePowerReceiverRegistered(appCtx)
        WidgetSyncCoordinator.triggerDebouncedRefresh(appCtx, manual = false)
    }

    override fun onDisabled(context: Context) {
        super.onDisabled(context)
        val appCtx = context.applicationContext
        WidgetSyncCoordinator.unregisterPowerReceiver(appCtx)
        WidgetPowerScheduler(appCtx).cancelBackgroundWork()
        SparklineBitmapCache.clear()
        WidgetRenderStateCache.clear()
    }

    override fun onUpdate(context: Context, manager: AppWidgetManager, appWidgetIds: IntArray) {
        val appCtx = context.applicationContext
        WidgetSyncCoordinator.ensurePowerReceiverRegistered(appCtx)
        val snapshot = WidgetSnapshotStore.readLastValid(appCtx)
        val state = WidgetSnapshotStore.resolveLinkState(appCtx, snapshot)
        for (id in appWidgetIds) {
            pushAdaptiveViews(appCtx, manager, id, snapshot, state, force = true)
        }
        WidgetSyncCoordinator.triggerDebouncedRefresh(appCtx, manual = false)
    }

    override fun onAppWidgetOptionsChanged(
        context: Context,
        manager: AppWidgetManager,
        appWidgetId: Int,
        newOptions: Bundle
    ) {
        super.onAppWidgetOptionsChanged(context, manager, appWidgetId, newOptions)
        val appCtx = context.applicationContext
        val snapshot = WidgetSnapshotStore.readLastValid(appCtx)
        val state = WidgetSnapshotStore.resolveLinkState(appCtx, snapshot)
        pushAdaptiveViews(appCtx, manager, appWidgetId, snapshot, state, force = true)
    }

    override fun onReceive(context: Context, intent: Intent) {
        super.onReceive(context, intent)
        if (intent.action == ACTION_MANUAL_REFRESH) {
            val appCtx = context.applicationContext
            WidgetSyncCoordinator.ensurePowerReceiverRegistered(appCtx)
            WidgetSyncCoordinator.triggerDebouncedRefresh(appCtx, manual = true)
        }
    }

    companion object {
        const val ACTION_MANUAL_REFRESH = "com.cminewar.recursoscockpit.widget.ACTION_REFRESH"

        fun notifyThemeChanged(context: Context) {
            val appCtx = context.applicationContext
            val snapshot = WidgetSnapshotStore.readLastValid(appCtx)
            val state = WidgetSnapshotStore.resolveLinkState(appCtx, snapshot)
            notifyAllWidgets(appCtx, snapshot, state, force = true)
        }

        fun notifyAllWidgets(
            context: Context,
            snapshot: WidgetTelemetrySnapshot?,
            linkState: WidgetLinkState,
            force: Boolean = false
        ) {
            val manager = AppWidgetManager.getInstance(context)
            val ids = manager.getAppWidgetIds(ComponentName(context, RecursosAdaptiveWidgetProvider::class.java))
            if (ids.isEmpty()) return
            for (id in ids) {
                pushAdaptiveViews(context, manager, id, snapshot, linkState, force)
            }
        }

        private fun resolveActivePalette(context: Context): Pair<NativeThemePalette, String> {
            val sysDark = (context.resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK) ==
                Configuration.UI_MODE_NIGHT_YES
            return try {
                val prefs = SecurePreferences(context)
                val lang = com.cminewar.recursoscockpit.theme.DesignSystemDetector.detect(context)
                val isOneUi = lang == com.cminewar.recursoscockpit.theme.AndroidDesignLanguage.ONE_UI
                val isDark = when (prefs.uiTheme) {
                    "dark" -> true
                    "light" -> false
                    else -> sysDark
                }
                val palette = if (isDark) {
                    NativeThemePalette(
                        canvas = if (isOneUi) "#000000" else "#0C0D10",
                        surface = if (isOneUi) "#1C1C1E" else "#14161B",
                        surfaceSubtle = if (isOneUi) "#262629" else "#1A1D24",
                        border = if (isOneUi) "#323236" else "#282C35",
                        textPrimary = "#F3F4F6",
                        textSecondary = "#9CA3AF",
                        accent = if (isOneUi) "#3B9AFF" else "#58A6FF",
                        accentInk = "#0C0D10",
                        ok = "#3FB950",
                        warn = "#D29922",
                        danger = "#F85149",
                        chartPrimary = if (isOneUi) "#3B9AFF" else "#58A6FF",
                        chartSecondary = "#3FB950",
                        chartTertiary = "#9CA3AF"
                    )
                } else {
                    NativeThemePalette(
                        canvas = if (isOneUi) "#F2F2F7" else "#F6F7F9",
                        surface = "#FFFFFF",
                        surfaceSubtle = if (isOneUi) "#E9E9EF" else "#EEF0F3",
                        border = if (isOneUi) "#D6D6DC" else "#DCDFE4",
                        textPrimary = "#111318",
                        textSecondary = "#5A606B",
                        accent = if (isOneUi) "#0381FE" else "#1F6FEB",
                        accentInk = "#FFFFFF",
                        ok = "#1A7F37",
                        warn = "#9A6700",
                        danger = "#CF222E",
                        chartPrimary = if (isOneUi) "#0381FE" else "#1F6FEB",
                        chartSecondary = "#1A7F37",
                        chartTertiary = "#5A606B"
                    )
                }
                palette to "${if (isOneUi) "oneui" else "m3"}:${if (isDark) "dark" else "light"}"
            } catch (_: Exception) {
                (if (sysDark) FALLBACK_DARK_PALETTE else FALLBACK_LIGHT_PALETTE) to "fallback:${if (sysDark) "dark" else "light"}"
            }
        }

        private fun safeParseColor(hex: String, fallback: Int): Int {
            return try {
                Color.parseColor(hex)
            } catch (_: Exception) {
                fallback
            }
        }

        private fun pushAdaptiveViews(
            context: Context,
            manager: AppWidgetManager,
            widgetId: Int,
            snapshot: WidgetTelemetrySnapshot?,
            linkState: WidgetLinkState,
            force: Boolean
        ) {
            val (palette, themeSig) = resolveActivePalette(context)
            if (!force && !WidgetRenderStateCache.shouldPush(widgetId, snapshot, linkState, themeSig)) return

            val remoteViews = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                val sizeMap: Map<SizeF, RemoteViews> = WidgetSizeBucket.responsiveSizeAnchors()
                    .associate { (sizeF, bucket) ->
                        sizeF to buildBucketRemoteViews(context, widgetId, bucket, snapshot, linkState, palette)
                    }
                RemoteViews(sizeMap)
            } else {
                val options = manager.getAppWidgetOptions(widgetId)
                val isLand = context.resources.configuration.orientation == Configuration.ORIENTATION_LANDSCAPE
                val bucket = WidgetSizeBucket.fromOptions(options, isLand)
                buildBucketRemoteViews(context, widgetId, bucket, snapshot, linkState, palette)
            }

            manager.updateAppWidget(widgetId, remoteViews)
            WidgetRenderStateCache.markPushed(widgetId, snapshot, linkState, themeSig)
        }

        private fun buildStatusBadgeText(
            context: Context,
            snap: WidgetTelemetrySnapshot?,
            state: WidgetLinkState
        ): String {
            val base = when (state) {
                WidgetLinkState.LIVE -> I18nDictionary.t(context, "widget.status.live", "En vivo")
                WidgetLinkState.STALE -> I18nDictionary.t(context, "widget.status.stale", "Desactualizado")
                WidgetLinkState.OFFLINE -> I18nDictionary.t(context, "widget.status.offline", "Sin conexión")
                WidgetLinkState.PAUSED_POWER_SAVE -> I18nDictionary.t(context, "widget.status.power_save", "Ahorro")
            }
            if (snap != null && (state == WidgetLinkState.STALE || state == WidgetLinkState.PAUSED_POWER_SAVE)) {
                val ageSec = ((System.currentTimeMillis() - snap.capturedEpochMs) / 1000L).coerceAtLeast(1L)
                val ageLabel = if (ageSec < 60L) {
                    I18nDictionary.t(context, "widget.ago_sec", "hace ${ageSec}s", mapOf("n" to ageSec))
                } else {
                    val mins = (ageSec / 60L).coerceAtLeast(1L)
                    I18nDictionary.t(context, "widget.ago_min", "hace ${mins}m", mapOf("n" to mins))
                }
                return "$base · $ageLabel"
            }
            return base
        }

        private fun buildBucketRemoteViews(
            context: Context,
            widgetId: Int,
            bucket: WidgetSizeBucket,
            snap: WidgetTelemetrySnapshot?,
            state: WidgetLinkState,
            pal: NativeThemePalette
        ): RemoteViews {
            val layoutId = when (bucket) {
                WidgetSizeBucket.COMPACT_1X1 -> R.layout.widget_recursos_compact
                WidgetSizeBucket.MEDIUM_2X1 -> R.layout.widget_recursos_medium
                WidgetSizeBucket.WIDE_3X2 -> R.layout.widget_recursos_wide
                WidgetSizeBucket.EXPANDED_4X2 -> R.layout.widget_recursos_expanded
                WidgetSizeBucket.MAX_4X4 -> R.layout.widget_recursos_max
            }
            val rv = RemoteViews(context.packageName, layoutId)

            val slotBgColor = safeParseColor(pal.surface, Color.DKGRAY)
            val primaryTextColor = safeParseColor(pal.textPrimary, Color.WHITE)
            val secondaryTextColor = safeParseColor(pal.textSecondary, Color.LTGRAY)
            val accentColor = safeParseColor(pal.accent, Color.GREEN)
            val okColor = safeParseColor(pal.ok, Color.GREEN)
            val warnColor = safeParseColor(pal.warn, Color.YELLOW)
            val dangerColor = safeParseColor(pal.danger, Color.RED)
            val chartPrimary = safeParseColor(pal.chartPrimary, accentColor)
            val chartSecondary = safeParseColor(pal.chartSecondary, Color.CYAN)
            val chartTertiary = safeParseColor(pal.chartTertiary, Color.MAGENTA)

            val statusColor = when (state) {
                WidgetLinkState.LIVE -> okColor
                WidgetLinkState.STALE, WidgetLinkState.PAUSED_POWER_SAVE -> warnColor
                WidgetLinkState.OFFLINE -> dangerColor
            }

            val noServerText = I18nDictionary.t(context, "widget.no_server", "Sin servidor")
            val hwLabel = I18nDictionary.t(context, "widget.hw_avg", "Hardware")
            val netLabel = I18nDictionary.t(context, "widget.net_avg", "Red")
            val hwPct = snap?.consolidatedHardwarePercent?.roundToInt()
            val hostLabel = snap?.hostname?.ifBlank { noServerText } ?: noServerText
            val statusText = buildStatusBadgeText(context, snap, state)
            val netFormatted = if (snap != null) formatRate(snap.consolidatedNetBps) else "-- Mb/s"

            rv.setTextViewText(R.id.tv_hw_avg, if (hwPct != null) "$hwPct%" else "--%")
            rv.setTextViewText(R.id.tv_host_origin, hostLabel)
            rv.setInt(R.id.iv_status_dot, "setColorFilter", statusColor)
            rv.setTextColor(R.id.tv_host_origin, if (bucket == WidgetSizeBucket.COMPACT_1X1) secondaryTextColor else primaryTextColor)

            if (bucket == WidgetSizeBucket.COMPACT_1X1) {
                rv.setTextViewText(R.id.tv_hw_label, hwLabel.take(2).uppercase(Locale.ROOT))
            } else {
                rv.setTextViewText(R.id.tv_net_summary, netFormatted)
            }

            if (bucket == WidgetSizeBucket.MEDIUM_2X1 || bucket == WidgetSizeBucket.EXPANDED_4X2 || bucket == WidgetSizeBucket.MAX_4X4) {
                rv.setTextViewText(R.id.tv_status_label, statusText)
                rv.setTextColor(R.id.tv_status_label, statusColor)
            }

            if (bucket == WidgetSizeBucket.MEDIUM_2X1) {
                rv.setTextViewText(R.id.tv_hw_label, hwLabel)
                rv.setTextViewText(R.id.tv_net_label, netLabel)
                if (snap != null) {
                    val hwSub = if (snap.gpuAvailable) "CPU · GPU · RAM" else "CPU · RAM"
                    rv.setTextViewText(R.id.tv_hw_sub, hwSub)
                    val lanTxt = formatRateCompact(snap.consolidatedLanBps)
                    val wanTxt = formatRateCompact(snap.consolidatedWanBps)
                    rv.setTextViewText(R.id.tv_net_sub, "LAN $lanTxt · WAN $wanTxt")
                }
            }

            if (bucket == WidgetSizeBucket.EXPANDED_4X2 || bucket == WidgetSizeBucket.MAX_4X4) {
                val meta = if (snap != null) {
                    buildString {
                        append(snap.linkMode)
                        if (snap.lanLatencyMs != null) {
                            append(" · ")
                            append(String.format(Locale.getDefault(), "%.1f ms", snap.lanLatencyMs))
                        }
                    }
                } else ""
                rv.setTextViewText(R.id.tv_origin_meta, meta)
            }

            // Accesibilidad completa
            val a11y = I18nDictionary.t(
                context,
                "widget.a11y_summary",
                "Monitor de recursos de {host}. Estado {state}. Hardware medio {hw}%. Red {net}.",
                mapOf(
                    "host" to hostLabel,
                    "state" to statusText,
                    "hw" to (hwPct?.toString() ?: "--"),
                    "net" to netFormatted
                )
            )
            rv.setContentDescription(R.id.widget_root, a11y)
            rv.setContentDescription(
                R.id.btn_status_refresh,
                I18nDictionary.t(context, "widget.tap_refresh", "Pulsa para actualizar")
            )

            // Acciones de toque
            val openAppPi = PendingIntent.getActivity(
                context,
                widgetId,
                Intent(context, MainActivity::class.java).addFlags(
                    Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP
                ),
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
            )
            rv.setOnClickPendingIntent(R.id.widget_root, openAppPi)

            val refreshPi = PendingIntent.getBroadcast(
                context,
                widgetId + 10_000,
                Intent(context, RecursosAdaptiveWidgetProvider::class.java).setAction(ACTION_MANUAL_REFRESH),
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
            )
            rv.setOnClickPendingIntent(R.id.btn_status_refresh, refreshPi)

            if (snap != null && bucket.maxSeriesPoints > 0) {
                // Dimensiones compactas RGB_565 -> ~170 KB totales sumando todos los buckets en API 31+
                val sparkW = when (bucket) {
                    WidgetSizeBucket.WIDE_3X2 -> 112
                    WidgetSizeBucket.EXPANDED_4X2 -> 144
                    WidgetSizeBucket.MAX_4X4 -> 168
                    else -> 112
                }
                val sparkH = when (bucket) {
                    WidgetSizeBucket.WIDE_3X2 -> 36
                    WidgetSizeBucket.EXPANDED_4X2 -> 44
                    WidgetSizeBucket.MAX_4X4 -> 48
                    else -> 36
                }

                val cpuBmp = SparklineBitmapCache.getOrRender(
                    "cpu_${bucket.name}",
                    snap.cpuSeries.takeLast(bucket.maxSeriesPoints),
                    null, sparkW, sparkH, slotBgColor, chartPrimary
                )
                rv.setImageViewBitmap(R.id.iv_spark_cpu, cpuBmp)
                rv.setTextViewText(R.id.tv_cpu_val, "${snap.cpuPercent.roundToInt()}%")

                if (snap.gpuAvailable) {
                    rv.setViewVisibility(R.id.slot_gpu, View.VISIBLE)
                    val gpuBmp = SparklineBitmapCache.getOrRender(
                        "gpu_${bucket.name}",
                        snap.gpuSeries.takeLast(bucket.maxSeriesPoints),
                        null, sparkW, sparkH, slotBgColor, chartTertiary
                    )
                    rv.setImageViewBitmap(R.id.iv_spark_gpu, gpuBmp)
                    rv.setTextViewText(R.id.tv_gpu_val, "${snap.gpuPercent.roundToInt()}%")
                } else {
                    rv.setViewVisibility(R.id.slot_gpu, View.GONE)
                }

                val ramBmp = SparklineBitmapCache.getOrRender(
                    "ram_${bucket.name}",
                    snap.ramActiveSeries.takeLast(bucket.maxSeriesPoints),
                    null, sparkW, sparkH, slotBgColor, chartSecondary
                )
                rv.setImageViewBitmap(R.id.iv_spark_ram, ramBmp)
                rv.setTextViewText(R.id.tv_ram_val, "${snap.ramActivePercent.roundToInt()}%")

                val netW = if (bucket == WidgetSizeBucket.MAX_4X4) 240 else sparkW
                val netBmp = SparklineBitmapCache.getOrRender(
                    "lan_${bucket.name}",
                    snap.lanRxSeriesMbps.takeLast(bucket.maxSeriesPoints),
                    snap.lanTxSeriesMbps.takeLast(bucket.maxSeriesPoints),
                    netW, sparkH, slotBgColor, okColor, warnColor, fixedMax = null
                )
                rv.setImageViewBitmap(R.id.iv_spark_net, netBmp)

                if (bucket == WidgetSizeBucket.EXPANDED_4X2 || bucket == WidgetSizeBucket.MAX_4X4) {
                    val cpuParts = mutableListOf<String>()
                    snap.cpuTempC?.let { cpuParts.add(String.format(Locale.getDefault(), "%.0f °C", it)) }
                    if (bucket == WidgetSizeBucket.MAX_4X4) {
                        snap.cpuPowerW?.let { cpuParts.add(String.format(Locale.getDefault(), "%.0f W", it)) }
                    }
                    rv.setTextViewText(R.id.tv_cpu_sub, cpuParts.joinToString(" · ").ifBlank { "--" })

                    if (snap.gpuAvailable) {
                        val gpuParts = mutableListOf<String>()
                        if (bucket == WidgetSizeBucket.MAX_4X4) {
                            snap.gpuVramPercent?.let { gpuParts.add("VRAM ${it.roundToInt()}%") }
                        }
                        snap.gpuTempC?.let { gpuParts.add(String.format(Locale.getDefault(), "%.0f °C", it)) }
                        rv.setTextViewText(R.id.tv_gpu_sub, gpuParts.joinToString(" · ").ifBlank { "--" })
                    }

                    val ramSub = if (snap.ramTotalBytes > 0L) {
                        val usedGb = snap.ramUsedBytes.toDouble() / (1024.0 * 1024.0 * 1024.0)
                        val totGb = snap.ramTotalBytes.toDouble() / (1024.0 * 1024.0 * 1024.0)
                        String.format(Locale.getDefault(), "%.1f / %.1f GB", usedGb, totGb)
                    } else {
                        "${snap.ramActivePercent.roundToInt()}%"
                    }
                    rv.setTextViewText(R.id.tv_ram_sub, ramSub)

                    val rxTxt = formatRateCompact(snap.lanRxBps)
                    val txTxt = formatRateCompact(snap.lanTxBps)
                    val netSub = buildString {
                        append("RX ").append(rxTxt).append(" · TX ").append(txTxt)
                        if (bucket == WidgetSizeBucket.MAX_4X4) {
                            append(" · WAN ").append(formatRateCompact(snap.consolidatedWanBps))
                        }
                        snap.lanLatencyMs?.let {
                            append(" · ").append(String.format(Locale.getDefault(), "%.1f ms", it))
                        }
                    }
                    rv.setTextViewText(R.id.tv_net_sub, netSub)
                }

                if (bucket == WidgetSizeBucket.MAX_4X4) {
                    rv.setTextViewText(
                        R.id.tv_ram_cache_label,
                        I18nDictionary.t(context, "widget.ram_cache_swap", "Caché/Swap")
                    )
                    rv.setTextViewText(
                        R.id.tv_ram_cache_val,
                        String.format(
                            Locale.getDefault(),
                            "C %d%% · S %d%%",
                            snap.ramCachedPercent.roundToInt(),
                            snap.ramSwapPercent.roundToInt()
                        )
                    )
                    val swapKind = if (snap.zramActive) "ZRAM" else "Swap"
                    rv.setTextViewText(R.id.tv_ram_cache_sub, "Caché ${snap.ramCachedPercent.roundToInt()}% · $swapKind ${snap.ramSwapPercent.roundToInt()}%")
                    val cacheBmp = SparklineBitmapCache.getOrRender(
                        "ram_cache_max",
                        snap.ramTotalSeries.takeLast(bucket.maxSeriesPoints),
                        null, sparkW, sparkH, slotBgColor, warnColor
                    )
                    rv.setImageViewBitmap(R.id.iv_spark_ram_cache, cacheBmp)
                    rv.setTextViewText(R.id.tv_net_source, snap.networkSourceLabel)
                }
            }

            return rv
        }

        private fun formatRate(bps: Double): String {
            val mbps = (bps * 8.0) / 1_000_000.0
            return when {
                mbps >= 1000.0 -> String.format(Locale.getDefault(), "%.2f Gb/s", mbps / 1000.0)
                mbps >= 10.0 -> String.format(Locale.getDefault(), "%.0f Mb/s", mbps)
                mbps >= 0.1 -> String.format(Locale.getDefault(), "%.1f Mb/s", mbps)
                else -> String.format(Locale.getDefault(), "%.0f Kb/s", (bps * 8.0) / 1_000.0)
            }
        }

        private fun formatRateCompact(bps: Double): String {
            val mbps = (bps * 8.0) / 1_000_000.0
            return when {
                mbps >= 1000.0 -> String.format(Locale.getDefault(), "%.1fG", mbps / 1000.0)
                mbps >= 10.0 -> String.format(Locale.getDefault(), "%.0fM", mbps)
                mbps >= 0.1 -> String.format(Locale.getDefault(), "%.1fM", mbps)
                else -> String.format(Locale.getDefault(), "%.0fK", (bps * 8.0) / 1_000.0)
            }
        }
    }
}
