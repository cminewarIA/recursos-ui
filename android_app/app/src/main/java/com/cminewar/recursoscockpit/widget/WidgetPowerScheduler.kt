package com.cminewar.recursoscockpit.widget

import android.content.Context
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.PowerManager
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit
import kotlin.math.min

class WidgetPowerScheduler(private val context: Context) {

    enum class SamplingPolicy(val intervalMs: Long, val allowActiveLoop: Boolean) {
        FOREGROUND_SHARED(5_000L, false),
        ACTIVE_LAN(15_000L, true),
        ACTIVE_WAN(30_000L, true),
        DEGRADED_WORKMANAGER(0L, false)
    }

    fun evaluatePolicy(isAppInForeground: Boolean): SamplingPolicy {
        if (isAppInForeground) return SamplingPolicy.FOREGROUND_SHARED

        val pm = context.getSystemService(Context.POWER_SERVICE) as? PowerManager
            ?: return SamplingPolicy.DEGRADED_WORKMANAGER
        if (!pm.isInteractive || pm.isPowerSaveMode) {
            return SamplingPolicy.DEGRADED_WORKMANAGER
        }

        val cm = context.getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager
            ?: return SamplingPolicy.DEGRADED_WORKMANAGER
        val activeNet = cm.activeNetwork ?: return SamplingPolicy.DEGRADED_WORKMANAGER
        val caps = cm.getNetworkCapabilities(activeNet) ?: return SamplingPolicy.DEGRADED_WORKMANAGER

        val dataSaverRestricted = cm.isActiveNetworkMetered &&
            cm.restrictBackgroundStatus == ConnectivityManager.RESTRICT_BACKGROUND_STATUS_ENABLED
        if (dataSaverRestricted) return SamplingPolicy.DEGRADED_WORKMANAGER

        val isUnmeteredLan = caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) ||
            caps.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET)

        return if (isUnmeteredLan) SamplingPolicy.ACTIVE_LAN else SamplingPolicy.ACTIVE_WAN
    }

    fun nextIntervalWithBackoff(baseMs: Long, unchangedStrikes: Int, failureStrikes: Int): Long {
        if (failureStrikes > 0) {
            val shift = (failureStrikes - 1).coerceAtMost(4)
            return min(600_000L, 30_000L shl shift)
        }
        val idleShift = unchangedStrikes.coerceIn(0, 3)
        return min(120_000L, baseMs shl idleShift)
    }

    fun ensurePeriodicBackgroundWork() {
        val constraints = Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .setRequiresBatteryNotLow(true)
            .build()

        val request = PeriodicWorkRequestBuilder<RecursosWidgetSyncWorker>(30, TimeUnit.MINUTES)
            .setConstraints(constraints)
            .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 60, TimeUnit.SECONDS)
            .build()

        WorkManager.getInstance(context).enqueueUniquePeriodicWork(
            UNIQUE_PERIODIC_WORK,
            ExistingPeriodicWorkPolicy.KEEP,
            request
        )
    }

    fun enqueueOneShotRefresh(manual: Boolean) {
        val constraints = Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .build()

        val request = OneTimeWorkRequestBuilder<RecursosWidgetSyncWorker>()
            .setConstraints(constraints)
            .setInputData(workDataOf(RecursosWidgetSyncWorker.KEY_MANUAL to manual))
            .build()

        WorkManager.getInstance(context).enqueueUniqueWork(
            UNIQUE_ONESHOT_WORK,
            ExistingWorkPolicy.REPLACE,
            request
        )
    }

    fun cancelBackgroundWork() {
        val wm = WorkManager.getInstance(context)
        wm.cancelUniqueWork(UNIQUE_PERIODIC_WORK)
        wm.cancelUniqueWork(UNIQUE_ONESHOT_WORK)
    }

    companion object {
        const val UNIQUE_PERIODIC_WORK = "recursos_widget_periodic_sync"
        const val UNIQUE_ONESHOT_WORK = "recursos_widget_oneshot_sync"
    }
}
