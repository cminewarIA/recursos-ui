package com.cminewar.recursoscockpit.widget

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

class RecursosWidgetSyncWorker(
    appContext: Context,
    workerParams: WorkerParameters
) : CoroutineWorker(appContext, workerParams) {

    override suspend fun doWork(): Result {
        if (!WidgetSyncCoordinator.hasAnyWidgets(applicationContext)) {
            return Result.success()
        }
        val manual = inputData.getBoolean(KEY_MANUAL, false)
        val ok = WidgetSyncCoordinator.performSingleSync(applicationContext, manual = manual)
        return if (ok || runAttemptCount >= 3) Result.success() else Result.retry()
    }

    companion object {
        const val KEY_MANUAL = "manual_refresh"
    }
}
