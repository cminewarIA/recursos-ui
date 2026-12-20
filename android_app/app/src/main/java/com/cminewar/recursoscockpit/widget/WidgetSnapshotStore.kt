package com.cminewar.recursoscockpit.widget

import android.content.Context
import org.json.JSONObject
import java.io.File
import java.util.concurrent.ConcurrentHashMap

object WidgetSnapshotStore {
    private const val SNAPSHOT_FILE = "widget_snapshot_v1.json"
    private const val META_PREFS = "recursos_widget_meta"
    private const val KEY_FAILURES = "consecutive_failures"
    private const val KEY_LAST_FAIL_MS = "last_failure_epoch_ms"
    private const val KEY_LAST_SYNC_ATTEMPT_MS = "last_sync_attempt_ms"

    @Volatile
    private var memorySnapshot: WidgetTelemetrySnapshot? = null

    fun saveValidSnapshot(context: Context, snapshot: WidgetTelemetrySnapshot) {
        memorySnapshot = snapshot
        try {
            val file = File(context.filesDir, SNAPSHOT_FILE)
            val tmp = File(context.filesDir, "$SNAPSHOT_FILE.tmp")
            tmp.writeText(snapshot.toJson().toString(), Charsets.UTF_8)
            if (!tmp.renameTo(file)) {
                tmp.copyTo(file, overwrite = true)
                tmp.delete()
            }
        } catch (_: Exception) {
        }
        resetFailures(context)
    }

    fun readLastValid(context: Context): WidgetTelemetrySnapshot? {
        memorySnapshot?.let { return it }
        return try {
            val file = File(context.filesDir, SNAPSHOT_FILE)
            if (!file.isFile) return null
            val parsed = WidgetTelemetrySnapshot.fromJson(JSONObject(file.readText(Charsets.UTF_8)))
            memorySnapshot = parsed
            parsed
        } catch (_: Exception) {
            null
        }
    }

    fun getConsecutiveFailures(context: Context): Int =
        context.getSharedPreferences(META_PREFS, Context.MODE_PRIVATE).getInt(KEY_FAILURES, 0)

    fun recordFailure(context: Context): Int {
        val prefs = context.getSharedPreferences(META_PREFS, Context.MODE_PRIVATE)
        val next = (prefs.getInt(KEY_FAILURES, 0) + 1).coerceAtMost(20)
        prefs.edit()
            .putInt(KEY_FAILURES, next)
            .putLong(KEY_LAST_FAIL_MS, System.currentTimeMillis())
            .apply()
        return next
    }

    fun resetFailures(context: Context) {
        context.getSharedPreferences(META_PREFS, Context.MODE_PRIVATE).edit()
            .putInt(KEY_FAILURES, 0)
            .putLong(KEY_LAST_FAIL_MS, 0L)
            .apply()
    }

    fun getLastSyncAttemptMs(context: Context): Long =
        context.getSharedPreferences(META_PREFS, Context.MODE_PRIVATE).getLong(KEY_LAST_SYNC_ATTEMPT_MS, 0L)

    fun markSyncAttemptNow(context: Context) {
        context.getSharedPreferences(META_PREFS, Context.MODE_PRIVATE).edit()
            .putLong(KEY_LAST_SYNC_ATTEMPT_MS, System.currentTimeMillis())
            .apply()
    }

    fun resolveLinkState(
        context: Context,
        snapshot: WidgetTelemetrySnapshot?,
        isAppInForeground: Boolean = false
    ): WidgetLinkState {
        val scheduler = WidgetPowerScheduler(context)
        val policy = scheduler.evaluatePolicy(isAppInForeground)
        val failures = getConsecutiveFailures(context)
        if (snapshot == null) {
            return if (policy == WidgetPowerScheduler.SamplingPolicy.DEGRADED_WORKMANAGER && failures == 0) {
                WidgetLinkState.PAUSED_POWER_SAVE
            } else {
                WidgetLinkState.OFFLINE
            }
        }
        if (failures >= 3) return WidgetLinkState.OFFLINE
        val ageMs = (System.currentTimeMillis() - snapshot.capturedEpochMs).coerceAtLeast(0L)
        if (policy == WidgetPowerScheduler.SamplingPolicy.DEGRADED_WORKMANAGER && failures == 0) {
            return if (ageMs < 45_000L) WidgetLinkState.LIVE else WidgetLinkState.PAUSED_POWER_SAVE
        }
        return when {
            failures == 0 && ageMs < 45_000L -> WidgetLinkState.LIVE
            ageMs <= 300_000L -> WidgetLinkState.STALE
            failures > 0 -> WidgetLinkState.OFFLINE
            else -> WidgetLinkState.STALE
        }
    }
}

object WidgetRenderStateCache {
    private data class PushedState(
        val snapshot: WidgetTelemetrySnapshot?,
        val linkState: WidgetLinkState,
        val themeSignature: String,
        val pushedAtMs: Long
    )

    private val pushedByWidget = ConcurrentHashMap<Int, PushedState>()

    fun shouldPush(
        widgetId: Int,
        snapshot: WidgetTelemetrySnapshot?,
        linkState: WidgetLinkState,
        themeSignature: String
    ): Boolean {
        val prev = pushedByWidget[widgetId] ?: return true
        if (prev.linkState != linkState || prev.themeSignature != themeSignature) return true
        if (snapshot == null && prev.snapshot != null) return true
        if (snapshot != null && snapshot.exceedsDeltaFrom(prev.snapshot)) return true
        // Permitir refrescar etiqueta de antigüedad en STALE/PAUSED cada ~60s
        if ((linkState == WidgetLinkState.STALE || linkState == WidgetLinkState.PAUSED_POWER_SAVE) &&
            System.currentTimeMillis() - prev.pushedAtMs >= 60_000L
        ) {
            return true
        }
        return false
    }

    fun markPushed(
        widgetId: Int,
        snapshot: WidgetTelemetrySnapshot?,
        linkState: WidgetLinkState,
        themeSignature: String
    ) {
        pushedByWidget[widgetId] = PushedState(snapshot, linkState, themeSignature, System.currentTimeMillis())
    }

    fun clear() = pushedByWidget.clear()
}
