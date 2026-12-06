package com.cminewar.recursoscockpit.data

import android.content.Context
import android.content.SharedPreferences
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey

class SecurePreferences(context: Context) {

    private val prefs: SharedPreferences = run {
        val prefName = "recursos_cockpit_secure_prefs"
        fun openEncrypted(): SharedPreferences {
            val masterKey = MasterKey.Builder(context)
                .setKeyScheme(MasterKey.KeyScheme.AES256_GCM)
                .build()
            return EncryptedSharedPreferences.create(
                context,
                prefName,
                masterKey,
                EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
                EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM
            )
        }
        try {
            openEncrypted()
        } catch (_: Exception) {
            try {
                context.deleteSharedPreferences(prefName)
                openEncrypted()
            } catch (_: Exception) {
                context.getSharedPreferences("recursos_cockpit_prefs", Context.MODE_PRIVATE)
            }
        }
    }

    var deviceToken: String
        get() = prefs.getString(KEY_DEVICE_TOKEN, "") ?: ""
        set(value) = prefs.edit().putString(KEY_DEVICE_TOKEN, value).apply()

    var savedHost: String
        get() = prefs.getString(KEY_SAVED_HOST, "") ?: ""
        set(value) = prefs.edit().putString(KEY_SAVED_HOST, value).apply()

    var manualPort: Int
        get() = prefs.getInt(KEY_MANUAL_PORT, 8085)
        set(value) = prefs.edit().putInt(KEY_MANUAL_PORT, value).apply()

    var wanDomain: String
        get() = prefs.getString(KEY_WAN_DOMAIN, "") ?: ""
        set(value) = prefs.edit().putString(KEY_WAN_DOMAIN, value).apply()

    var isCertRevoked: Boolean
        get() = prefs.getBoolean(KEY_CERT_REVOKED, false)
        set(value) = prefs.edit().putBoolean(KEY_CERT_REVOKED, value).apply()

    var uiTheme: String
        get() = prefs.getString(KEY_UI_THEME, "") ?: ""
        set(value) = prefs.edit().putString(KEY_UI_THEME, value).apply()

    var uiThemeId: String
        get() = prefs.getString(KEY_UI_THEME_ID, "alethia-matrix") ?: "alethia-matrix"
        set(value) = prefs.edit().putString(KEY_UI_THEME_ID, value).apply()

    var uiInterfaceId: String
        get() = prefs.getString(KEY_UI_INTERFACE_ID, "editorial-dock") ?: "editorial-dock"
        set(value) = prefs.edit().putString(KEY_UI_INTERFACE_ID, value).apply()

    var uiAppearanceUpdatedAt: Long
        get() = prefs.getLong(KEY_UI_APPEARANCE_UPDATED_AT, 0L)
        set(value) = prefs.edit().putLong(KEY_UI_APPEARANCE_UPDATED_AT, value).apply()

    var cachedThemesCatalogJson: String
        get() = prefs.getString(KEY_CACHED_THEMES_JSON, "") ?: ""
        set(value) = prefs.edit().putString(KEY_CACHED_THEMES_JSON, value).apply()

    var uiLocale: String
        get() = prefs.getString(KEY_UI_LOCALE, "") ?: ""
        set(value) = prefs.edit().putString(KEY_UI_LOCALE, value).apply()

    var lastServerVersion: String
        get() = prefs.getString(KEY_LAST_SERVER_VERSION, "") ?: ""
        set(value) = prefs.edit().putString(KEY_LAST_SERVER_VERSION, value).apply()

    var lastConnectedUrl: String
        get() = prefs.getString(KEY_LAST_CONNECTED_URL, "") ?: ""
        set(value) = prefs.edit().putString(KEY_LAST_CONNECTED_URL, value).apply()

    companion object {
        private const val KEY_DEVICE_TOKEN = "device_token"
        private const val KEY_SAVED_HOST = "saved_host"
        private const val KEY_MANUAL_PORT = "manual_port"
        private const val KEY_WAN_DOMAIN = "wan_domain"
        private const val KEY_CERT_REVOKED = "cert_revoked"
        private const val KEY_UI_THEME = "ui_theme"
        private const val KEY_UI_THEME_ID = "ui_theme_id"
        private const val KEY_UI_INTERFACE_ID = "ui_interface_id"
        private const val KEY_UI_APPEARANCE_UPDATED_AT = "ui_appearance_updated_at"
        private const val KEY_CACHED_THEMES_JSON = "cached_themes_catalog_json"
        private const val KEY_UI_LOCALE = "ui_locale"
        private const val KEY_LAST_SERVER_VERSION = "last_server_version"
        private const val KEY_LAST_CONNECTED_URL = "last_connected_url"
    }
}
