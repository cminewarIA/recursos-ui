package com.cminewar.recursoscockpit.theme

import android.content.Context
import android.content.res.Configuration
import android.os.Build
import java.util.Locale

/**
 * Lenguaje de diseño nativo detectado automáticamente en runtime:
 * - ONE_UI: dispositivos Samsung y Samsung DeX.
 * - MATERIAL_3: resto de dispositivos Android / Google TV.
 */
enum class AndroidDesignLanguage(val displayName: String) {
    ONE_UI("One UI"),
    MATERIAL_3("Material 3")
}

object DesignSystemDetector {
    fun isSamsungDevice(): Boolean {
        val mfg = Build.MANUFACTURER.orEmpty().lowercase(Locale.ROOT)
        val brand = Build.BRAND.orEmpty().lowercase(Locale.ROOT)
        return mfg.contains("samsung") || brand.contains("samsung")
    }

    fun isSamsungDex(context: Context): Boolean {
        if (!isSamsungDevice()) return false
        return try {
            val cfg = context.resources.configuration
            val uiDesk = (cfg.uiMode and Configuration.UI_MODE_TYPE_MASK) == Configuration.UI_MODE_TYPE_DESK
            val cls = cfg.javaClass
            val dexEnabled = try {
                val field = cls.getField("SEM_DESKTOP_MODE_ENABLED")
                val modeField = cls.getField("semDesktopModeEnabled")
                modeField.getInt(cfg) == field.getInt(cfg)
            } catch (_: Exception) {
                false
            }
            uiDesk || dexEnabled
        } catch (_: Exception) {
            false
        }
    }

    fun detect(context: Context): AndroidDesignLanguage {
        return if (isSamsungDevice() || isSamsungDex(context)) {
            AndroidDesignLanguage.ONE_UI
        } else {
            AndroidDesignLanguage.MATERIAL_3
        }
    }
}
