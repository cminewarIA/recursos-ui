package com.cminewar.recursoscockpit.widget

import android.appwidget.AppWidgetManager
import android.content.BroadcastReceiver
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.os.PowerManager
import androidx.core.content.ContextCompat
import com.cminewar.recursoscockpit.data.ApiService
import com.cminewar.recursoscockpit.data.ConnectionMode
import com.cminewar.recursoscockpit.data.DiscoveryManager
import com.cminewar.recursoscockpit.data.SecurePreferences
import com.cminewar.recursoscockpit.data.TelemetrySnapshotV1
import com.cminewar.recursoscockpit.data.TelemetrySyncRepository
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import org.json.JSONObject
import java.util.concurrent.atomic.AtomicBoolean

object WidgetSyncCoordinator {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val screenReceiverRegistered = AtomicBoolean(false)

    @Volatile
    private var isAppInForeground: Boolean = false

    @Volatile
    private var activeLoopJob: Job? = null

    @Volatile
    private var lastForegroundPushMs: Long = 0L

    @Volatile
    private var lastRenderedWidgetV1: com.cminewar.recursoscockpit.data.TelemetrySnapshotV1? = null

    private const val MANUAL_COOLDOWN_MS = 3_000L
    private const val FOREGROUND_MIN_INTERVAL_MS = 5_000L

    private val screenPowerReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            val appCtx = context.applicationContext
            when (intent.action) {
                Intent.ACTION_SCREEN_ON -> {
                    val last = WidgetSnapshotStore.readLastValid(appCtx)
                    val ageMs = if (last != null) System.currentTimeMillis() - last.capturedEpochMs else Long.MAX_VALUE
                    if (ageMs > 20_000L) {
                        triggerDebouncedRefresh(appCtx, manual = false)
                    }
                    reevaluateLoop(appCtx)
                }
                Intent.ACTION_SCREEN_OFF,
                PowerManager.ACTION_POWER_SAVE_MODE_CHANGED -> {
                    reevaluateLoop(appCtx)
                    val snap = WidgetSnapshotStore.readLastValid(appCtx)
                    val state = WidgetSnapshotStore.resolveLinkState(appCtx, snap, isAppInForeground)
                    RecursosAdaptiveWidgetProvider.notifyAllWidgets(appCtx, snap, state, force = false)
                }
            }
        }
    }

    fun hasAnyWidgets(context: Context): Boolean {
        val manager = AppWidgetManager.getInstance(context)
        val ids = manager.getAppWidgetIds(ComponentName(context, RecursosAdaptiveWidgetProvider::class.java))
        return ids.isNotEmpty()
    }

    fun ensurePowerReceiverRegistered(context: Context) {
        val appCtx = context.applicationContext
        if (!hasAnyWidgets(appCtx)) return
        if (screenReceiverRegistered.compareAndSet(false, true)) {
            val filter = IntentFilter().apply {
                addAction(Intent.ACTION_SCREEN_ON)
                addAction(Intent.ACTION_SCREEN_OFF)
                addAction(PowerManager.ACTION_POWER_SAVE_MODE_CHANGED)
            }
            try {
                ContextCompat.registerReceiver(appCtx, screenPowerReceiver, filter, ContextCompat.RECEIVER_NOT_EXPORTED)
            } catch (_: Exception) {
                screenReceiverRegistered.set(false)
            }
        }
    }

    fun unregisterPowerReceiver(context: Context) {
        activeLoopJob?.cancel()
        activeLoopJob = null
        if (screenReceiverRegistered.compareAndSet(true, false)) {
            try {
                context.applicationContext.unregisterReceiver(screenPowerReceiver)
            } catch (_: Exception) {
            }
        }
    }

    fun onAppForegroundChanged(context: Context, inForeground: Boolean) {
        val appCtx = context.applicationContext
        isAppInForeground = inForeground
        if (!hasAnyWidgets(appCtx)) return
        ensurePowerReceiverRegistered(appCtx)
        reevaluateLoop(appCtx)
    }

    /** Reutiliza las muestras que ya obtiene MainActivity sin abrir peticiones HTTP adicionales. */
    fun onForegroundMetricsReceived(context: Context, rawMetrics: JSONObject, mode: ConnectionMode) {
        val appCtx = context.applicationContext
        if (!hasAnyWidgets(appCtx)) return
        ensurePowerReceiverRegistered(appCtx)
        val now = System.currentTimeMillis()
        if (now - lastForegroundPushMs < FOREGROUND_MIN_INTERVAL_MS) return
        lastForegroundPushMs = now

        val linkMode = when (mode) {
            ConnectionMode.CONNECTED_LAN -> "LAN"
            ConnectionMode.CONNECTED_WAN -> "WAN"
            else -> "OFFLINE"
        }
        scope.launch {
            try {
                val snap = WidgetTelemetrySnapshot.fromMetricsJson(rawMetrics, linkMode)
                WidgetSnapshotStore.saveValidSnapshot(appCtx, snap)
                RecursosAdaptiveWidgetProvider.notifyAllWidgets(appCtx, snap, WidgetLinkState.LIVE, force = false)
            } catch (_: Exception) {
            }
        }
    }

    fun triggerDebouncedRefresh(context: Context, manual: Boolean) {
        val appCtx = context.applicationContext
        if (!hasAnyWidgets(appCtx)) return
        ensurePowerReceiverRegistered(appCtx)
        val now = System.currentTimeMillis()
        val lastAttempt = WidgetSnapshotStore.getLastSyncAttemptMs(appCtx)
        if (manual && now - lastAttempt < MANUAL_COOLDOWN_MS) return

        val scheduler = WidgetPowerScheduler(appCtx)
        val policy = scheduler.evaluatePolicy(isAppInForeground)
        if (!manual && !policy.allowActiveLoop) {
            scheduler.ensurePeriodicBackgroundWork()
            return
        }
        WidgetSnapshotStore.markSyncAttemptNow(appCtx)
        scope.launch {
            performSingleSync(appCtx, manual = manual)
            reevaluateLoop(appCtx)
        }
    }

    suspend fun performSingleSync(context: Context, manual: Boolean): Boolean {
        val appCtx = context.applicationContext
        if (!hasAnyWidgets(appCtx)) return true
        return try {
            val prefs = SecurePreferences(appCtx)
            val api = ApiService(appCtx, prefs)
            val discovery = DiscoveryManager(api, prefs)

            val endpoint = discovery.trySavedNodeOnly()
            if (endpoint == null || endpoint.mode == ConnectionMode.REVOKED) {
                WidgetSnapshotStore.recordFailure(appCtx)
                val cached = WidgetSnapshotStore.readLastValid(appCtx)
                val state = WidgetSnapshotStore.resolveLinkState(appCtx, cached, isAppInForeground)
                RecursosAdaptiveWidgetProvider.notifyAllWidgets(appCtx, cached, state, force = manual)
                return false
            }

            val prevV1 = lastRenderedWidgetV1
            val freshV1 = TelemetrySyncRepository.fetchSnapshot(
                context = appCtx,
                baseUrl = endpoint.url,
                deviceToken = prefs.deviceToken.trim(),
                hostId = "default",
                profile = "widget",
                force = manual
            )
            if (freshV1 != null && !manual && !freshV1.exceedsWidgetDelta(prevV1)) {
                return true
            }
            if (freshV1 != null) lastRenderedWidgetV1 = freshV1
            val (json, isRevoked) = api.fetchWidgetMetrics(endpoint.url)
            if (isRevoked || json == null) {
                WidgetSnapshotStore.recordFailure(appCtx)
                val cached = WidgetSnapshotStore.readLastValid(appCtx)
                val state = WidgetSnapshotStore.resolveLinkState(appCtx, cached, isAppInForeground)
                RecursosAdaptiveWidgetProvider.notifyAllWidgets(appCtx, cached, state, force = manual)
                return false
            }

            val linkMode = when (endpoint.mode) {
                ConnectionMode.CONNECTED_LAN -> "LAN"
                ConnectionMode.CONNECTED_WAN -> "WAN"
                else -> "OFFLINE"
            }
            val prev = WidgetSnapshotStore.readLastValid(appCtx)
            val fresh = WidgetTelemetrySnapshot.fromMetricsJson(json, linkMode)
            val changed = fresh.exceedsDeltaFrom(prev) || (freshV1 != null && freshV1.exceedsWidgetDelta(prevV1))
            WidgetSnapshotStore.saveValidSnapshot(appCtx, fresh)
            val state = WidgetSnapshotStore.resolveLinkState(appCtx, fresh, isAppInForeground)
            RecursosAdaptiveWidgetProvider.notifyAllWidgets(appCtx, fresh, state, force = manual || changed)
            true
        } catch (_: Exception) {
            WidgetSnapshotStore.recordFailure(appCtx)
            val cached = WidgetSnapshotStore.readLastValid(appCtx)
            val state = WidgetSnapshotStore.resolveLinkState(appCtx, cached, isAppInForeground)
            RecursosAdaptiveWidgetProvider.notifyAllWidgets(appCtx, cached, state, force = manual)
            false
        }
    }

    fun reevaluateLoop(context: Context) {
        val appCtx = context.applicationContext
        if (!hasAnyWidgets(appCtx)) {
            unregisterPowerReceiver(appCtx)
            return
        }
        val scheduler = WidgetPowerScheduler(appCtx)
        val policy = scheduler.evaluatePolicy(isAppInForeground)
        if (!policy.allowActiveLoop) {
            activeLoopJob?.cancel()
            activeLoopJob = null
            scheduler.ensurePeriodicBackgroundWork()
            return
        }
        if (activeLoopJob?.isActive == true) return

        activeLoopJob = scope.launch {
            var unchangedStrikes = 0
            while (isActive) {
                val curPolicy = scheduler.evaluatePolicy(isAppInForeground)
                if (!curPolicy.allowActiveLoop || !hasAnyWidgets(appCtx)) break
                val failures = WidgetSnapshotStore.getConsecutiveFailures(appCtx)
                val waitMs = scheduler.nextIntervalWithBackoff(curPolicy.intervalMs, unchangedStrikes, failures)
                delay(waitMs)

                val postDelayPolicy = scheduler.evaluatePolicy(isAppInForeground)
                if (!postDelayPolicy.allowActiveLoop || !hasAnyWidgets(appCtx)) break

                val prev = WidgetSnapshotStore.readLastValid(appCtx)
                val ok = performSingleSync(appCtx, manual = false)
                val next = WidgetSnapshotStore.readLastValid(appCtx)
                unchangedStrikes = if (!ok) {
                    0
                } else if (next != null && next.exceedsDeltaFrom(prev)) {
                    0
                } else {
                    (unchangedStrikes + 1).coerceAtMost(3)
                }
            }
            activeLoopJob = null
        }
    }
}
