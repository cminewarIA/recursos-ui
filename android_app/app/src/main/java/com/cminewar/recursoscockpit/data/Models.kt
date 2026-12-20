package com.cminewar.recursoscockpit.data

import com.google.gson.annotations.SerializedName

enum class ConnectionMode {
    DISCONNECTED,
    CONNECTING,
    SCANNING_LAN,
    CONNECTED_LAN,
    CONNECTED_WAN,
    REVOKED,
    ERROR
}

data class NativeDeviceTelemetry(
    @SerializedName("client_type") val clientType: String = "android_native",
    @SerializedName("client_label") val clientLabel: String = "App Nativa Android (.apk)",
    @SerializedName("access_level") val accessLevel: String = "FULL_NATIVE_ACCESS",
    @SerializedName("full_access") val fullAccess: Boolean = true,
    @SerializedName("dex_capable") val dexCapable: Boolean = false,
    @SerializedName("app_version") val appVersion: String = "",
    @SerializedName("client_version") val clientVersion: String = "",
    @SerializedName("root_access") val rootAccess: Boolean = false,
    @SerializedName("root_method") val rootMethod: String = "none",
    @SerializedName("hardware_id") val hardwareId: String = "",
    @SerializedName("install_id") val installId: String = "",
    @SerializedName("name") val name: String = "",
    @SerializedName("hostname") val hostname: String = "",
    @SerializedName("manufacturer") val manufacturer: String = "",
    @SerializedName("brand") val brand: String = "",
    @SerializedName("model") val model: String = "",
    @SerializedName("device_codename") val deviceCodename: String = "",
    @SerializedName("product") val product: String = "",
    @SerializedName("board") val board: String = "",
    @SerializedName("hardware_soc") val hardwareSoc: String = "",
    @SerializedName("bootloader") val bootloader: String = "",
    @SerializedName("build_display") val buildDisplay: String = "",
    @SerializedName("chassis_type") val chassisType: String = "Android Mobile / Tablet",
    @SerializedName("os_distro") val osDistro: String = "",
    @SerializedName("os_info") val osInfo: String = "",
    @SerializedName("security_patch") val securityPatch: String = "",
    @SerializedName("kernel") val kernel: String = "",
    @SerializedName("arch") val arch: String = "",
    @SerializedName("architecture") val architecture: String = "",
    @SerializedName("supported_abis") val supportedAbis: String = "",
    @SerializedName("cpu_model") val cpuModel: String = "",
    @SerializedName("cpu_cores_physical") val cpuCoresPhysical: Int = 1,
    @SerializedName("cpu_cores_logical") val cpuCoresLogical: Int = 1,
    @SerializedName("ram_total_bytes") val ramTotalBytes: Long = 0L,
    @SerializedName("ram_total_gb") val ramTotalGb: Double = 0.0,
    @SerializedName("storage_total_bytes") val storageTotalBytes: Long = 0L,
    @SerializedName("storage_total_gb") val storageTotalGb: Double = 0.0,
    @SerializedName("storage_free_gb") val storageFreeGb: Double = 0.0,
    @SerializedName("battery_percent") val batteryPercent: Int? = null,
    @SerializedName("battery_charging") val batteryCharging: Boolean? = null,
    @SerializedName("screen_resolution") val screenResolution: String = "",
    @SerializedName("local_ip") val localIp: String = "",
    @SerializedName("interface_name") val interfaceName: String = "",
    @SerializedName("mac_address") val macAddress: String = "",
    @SerializedName("telemetry_source") val telemetrySource: String = "native_os"
)

data class DiscoveredServerNode(
    val url: String,
    val host: String,
    val port: Int,
    val serverVersion: String = "",
    val isRevoked: Boolean = false
)

data class GithubAndroidReleaseInfo(
    val latestVersion: String,
    val apkUrl: String,
    val assetName: String,
    val sizeBytes: Long = 0L,
    val releaseUrl: String = "https://github.com/cminewarIA/recursos-ui/releases",
    val updateAvailable: Boolean = false
)

data class NativeThemePalette(
    val canvas: String,
    val surface: String,
    val surfaceSubtle: String,
    val border: String,
    val textPrimary: String,
    val textSecondary: String,
    val accent: String,
    val accentInk: String,
    val ok: String,
    val warn: String,
    val danger: String,
    val chartPrimary: String,
    val chartSecondary: String,
    val chartTertiary: String,
    val radiusPx: Int = 16,
    val surfaceShape: String = "rounded"
)

data class RemoteThemeItem(
    val id: String,
    val name: String,
    val description: String = "",
    val colorModePolicy: String = "dual",
    val defaultColorMode: String = "light",
    val lightPalette: NativeThemePalette,
    val darkPalette: NativeThemePalette
)

data class InterfacePresetItem(
    val id: String,
    val nameKey: String,
    val descKey: String,
    val fallbackName: String,
    val fallbackDesc: String,
    val density: String = "comfortable"
)

data class UiAppearanceSyncState(
    val themeId: String = "alethia-matrix",
    val interfaceId: String = "editorial-dock",
    val colorMode: String = "system",
    val updatedAt: Long = 0L
)

val CANONICAL_ANDROID_INTERFACES = listOf(
    InterfacePresetItem(
        id = "editorial-dock",
        nameKey = "more.interfaces.editorial_dock.name",
        descKey = "more.interfaces.editorial_dock.desc",
        fallbackName = "Dock Flotante Editorial",
        fallbackDesc = "Barra inferior flotante clásica y cabecera editorial"
    ),
    InterfacePresetItem(
        id = "pro-sidebar",
        nameKey = "more.interfaces.pro_sidebar.name",
        descKey = "more.interfaces.pro_sidebar.desc",
        fallbackName = "Panel Lateral Pro",
        fallbackDesc = "Rail lateral izquierdo fijo para navegación rápida"
    ),
    InterfacePresetItem(
        id = "tactical-corner",
        nameKey = "more.interfaces.tactical_corner.name",
        descKey = "more.interfaces.tactical_corner.desc",
        fallbackName = "Cockpit Táctico GTA VI",
        fallbackDesc = "Dock en esquina inferior izquierda y cabecera HUD"
    ),
    InterfacePresetItem(
        id = "top-command",
        nameKey = "more.interfaces.top_command.name",
        descKey = "more.interfaces.top_command.desc",
        fallbackName = "Barra Superior Compacta",
        fallbackDesc = "Pestañas horizontales arriba para máximo ancho libre"
    ),
    InterfacePresetItem(
        id = "right-modular",
        nameKey = "more.interfaces.right_modular.name",
        descKey = "more.interfaces.right_modular.desc",
        fallbackName = "Vista Dividida Modular",
        fallbackDesc = "Contenido principal a la izquierda y rail a la derecha"
    ),
    InterfacePresetItem(
        id = "kiosk-dense",
        nameKey = "more.interfaces.kiosk_dense.name",
        descKey = "more.interfaces.kiosk_dense.desc",
        fallbackName = "Modo Kiosco · Cuadrícula Densa",
        fallbackDesc = "Cabecera mínima y máxima densidad de datos",
        density = "dense"
    )
)

private val ALLOWED_INTERFACE_ID_SET = CANONICAL_ANDROID_INTERFACES.map { it.id }.toSet()

fun normalizeAndroidInterfaceId(raw: String?): String {
    val clean = (raw ?: "").trim().lowercase()
    return if (clean in ALLOWED_INTERFACE_ID_SET) clean else "editorial-dock"
}

val FALLBACK_LIGHT_PALETTE = NativeThemePalette(
    canvas = "#F5F4F2",
    surface = "#FFFFFF",
    surfaceSubtle = "#EEEDE9",
    border = "#E0DFDA",
    textPrimary = "#0F1F10",
    textSecondary = "#526054",
    accent = "#1E6B38",
    accentInk = "#FFFFFF",
    ok = "#1E6B38",
    warn = "#B45309",
    danger = "#C81E1E",
    chartPrimary = "#1E6B38",
    chartSecondary = "#0284C7",
    chartTertiary = "#7C3AED",
    radiusPx = 16,
    surfaceShape = "rounded"
)

val FALLBACK_DARK_PALETTE = NativeThemePalette(
    canvas = "#0A140B",
    surface = "#111F13",
    surfaceSubtle = "#18291A",
    border = "#243827",
    textPrimary = "#F5F4F2",
    textSecondary = "#A3B3A5",
    accent = "#C6F19D",
    accentInk = "#0A140B",
    ok = "#4ADE80",
    warn = "#FBBF24",
    danger = "#F87171",
    chartPrimary = "#C6F19D",
    chartSecondary = "#38BDF8",
    chartTertiary = "#C084FC",
    radiusPx = 16,
    surfaceShape = "rounded"
)

val DEFAULT_ANDROID_THEMES = listOf(
    RemoteThemeItem(
        id = "alethia-matrix",
        name = "Alethia Matrix",
        description = "Piedra mineral y obsidiana botánica",
        colorModePolicy = "dual",
        defaultColorMode = "light",
        lightPalette = FALLBACK_LIGHT_PALETTE,
        darkPalette = FALLBACK_DARK_PALETTE
    ),
    RemoteThemeItem(
        id = "material-you",
        name = "Material You (Google M3)",
        description = "Estética oficial Material Design 3",
        colorModePolicy = "dual",
        defaultColorMode = "light",
        lightPalette = FALLBACK_LIGHT_PALETTE.copy(
            canvas = "#F8F9FA",
            surface = "#FFFFFF",
            surfaceSubtle = "#EDF2FA",
            border = "#DDE3EA",
            textPrimary = "#1F1F1F",
            textSecondary = "#444746",
            accent = "#0B57D0",
            accentInk = "#FFFFFF",
            chartPrimary = "#0B57D0",
            chartSecondary = "#146C2E",
            chartTertiary = "#6750A4",
            radiusPx = 20
        ),
        darkPalette = FALLBACK_DARK_PALETTE.copy(
            canvas = "#111318",
            surface = "#1D2024",
            surfaceSubtle = "#282A2F",
            border = "#36393F",
            textPrimary = "#E3E2E6",
            textSecondary = "#C4C7C5",
            accent = "#A8C7FA",
            accentInk = "#062E6F",
            chartPrimary = "#A8C7FA",
            chartSecondary = "#6DD58C",
            chartTertiary = "#D0BCFF",
            radiusPx = 20
        )
    )
)

private fun parsePaletteJson(obj: org.json.JSONObject?, fallback: NativeThemePalette): NativeThemePalette {
    if (obj == null) return fallback
    return NativeThemePalette(
        canvas = obj.optString("canvas", fallback.canvas).ifBlank { fallback.canvas },
        surface = obj.optString("surface", fallback.surface).ifBlank { fallback.surface },
        surfaceSubtle = obj.optString("surface_subtle", fallback.surfaceSubtle).ifBlank { fallback.surfaceSubtle },
        border = obj.optString("border", fallback.border).ifBlank { fallback.border },
        textPrimary = obj.optString("text_primary", fallback.textPrimary).ifBlank { fallback.textPrimary },
        textSecondary = obj.optString("text_secondary", fallback.textSecondary).ifBlank { fallback.textSecondary },
        accent = obj.optString("accent", fallback.accent).ifBlank { fallback.accent },
        accentInk = obj.optString("accent_ink", fallback.accentInk).ifBlank { fallback.accentInk },
        ok = obj.optString("ok", fallback.ok).ifBlank { fallback.ok },
        warn = obj.optString("warn", fallback.warn).ifBlank { fallback.warn },
        danger = obj.optString("danger", fallback.danger).ifBlank { fallback.danger },
        chartPrimary = obj.optString("chart_primary", fallback.chartPrimary).ifBlank { fallback.chartPrimary },
        chartSecondary = obj.optString("chart_secondary", fallback.chartSecondary).ifBlank { fallback.chartSecondary },
        chartTertiary = obj.optString("chart_tertiary", fallback.chartTertiary).ifBlank { fallback.chartTertiary },
        radiusPx = obj.optInt("radius_px", fallback.radiusPx).coerceIn(2, 24),
        surfaceShape = obj.optString("surface_shape", fallback.surfaceShape).ifBlank { fallback.surfaceShape }
    )
}

private fun resolveLocalizedThemeText(
    item: org.json.JSONObject,
    field: String,
    fallback: String
): String {
    val subObj = item.optJSONObject(field)
    if (subObj != null) {
        val lang = java.util.Locale.getDefault().language.lowercase(java.util.Locale.ROOT).substringBefore("-")
        for (cand in listOf(lang, "es", "en")) {
            val v = subObj.optString(cand, "").trim()
            if (v.isNotEmpty()) return v
        }
        val keys = subObj.keys()
        while (keys.hasNext()) {
            val k = keys.next()
            val v = subObj.optString(k, "").trim()
            if (v.isNotEmpty()) return v
        }
        return fallback
    }
    val raw = item.optString(field, "").trim()
    if (raw.startsWith("{") && raw.endsWith("}")) {
        try {
            val parsed = org.json.JSONObject(raw)
            val lang = java.util.Locale.getDefault().language.lowercase(java.util.Locale.ROOT).substringBefore("-")
            for (cand in listOf(lang, "es", "en")) {
                val v = parsed.optString(cand, "").trim()
                if (v.isNotEmpty()) return v
            }
            val keys = parsed.keys()
            while (keys.hasNext()) {
                val v = parsed.optString(keys.next(), "").trim()
                if (v.isNotEmpty()) return v
            }
        } catch (_: Exception) {}
    }
    return raw.ifBlank { fallback }
}

fun parseRemoteThemesCatalog(rootObj: org.json.JSONObject?): List<RemoteThemeItem> {
    if (rootObj == null) return DEFAULT_ANDROID_THEMES
    val arr = rootObj.optJSONArray("themes") ?: return DEFAULT_ANDROID_THEMES
    val out = mutableListOf<RemoteThemeItem>()
    for (i in 0 until arr.length()) {
        val item = arr.optJSONObject(i) ?: continue
        val id = item.optString("id", "").trim().lowercase(java.util.Locale.ROOT)
        if (id.isEmpty()) continue
        val name = resolveLocalizedThemeText(item, "name", id)
        val desc = resolveLocalizedThemeText(item, "description", "")
        val policy = item.optString("colorModePolicy", "dual").ifBlank { "dual" }
        val defMode = item.optString("defaultColorMode", "light").ifBlank { "light" }
        val np = item.optJSONObject("native_palette")
        val prev = item.optJSONObject("preview")
        val lightPal = if (np?.optJSONObject("light") != null) {
            parsePaletteJson(np.optJSONObject("light"), FALLBACK_LIGHT_PALETTE)
        } else {
            val pl = prev?.optJSONObject("light")
            FALLBACK_LIGHT_PALETTE.copy(
                canvas = (pl?.optString("bg", "")?.ifBlank { pl.optString("canvas", "") })?.ifBlank { FALLBACK_LIGHT_PALETTE.canvas } ?: FALLBACK_LIGHT_PALETTE.canvas,
                surface = pl?.optString("surface", FALLBACK_LIGHT_PALETTE.surface)?.ifBlank { FALLBACK_LIGHT_PALETTE.surface } ?: FALLBACK_LIGHT_PALETTE.surface,
                accent = pl?.optString("accent", FALLBACK_LIGHT_PALETTE.accent)?.ifBlank { FALLBACK_LIGHT_PALETTE.accent } ?: FALLBACK_LIGHT_PALETTE.accent,
                chartPrimary = pl?.optString("accent", FALLBACK_LIGHT_PALETTE.chartPrimary)?.ifBlank { FALLBACK_LIGHT_PALETTE.chartPrimary } ?: FALLBACK_LIGHT_PALETTE.chartPrimary,
                textPrimary = pl?.optString("text", FALLBACK_LIGHT_PALETTE.textPrimary)?.ifBlank { FALLBACK_LIGHT_PALETTE.textPrimary } ?: FALLBACK_LIGHT_PALETTE.textPrimary
            )
        }
        val darkPal = if (np?.optJSONObject("dark") != null) {
            parsePaletteJson(np.optJSONObject("dark"), FALLBACK_DARK_PALETTE)
        } else {
            val pd = prev?.optJSONObject("dark")
            FALLBACK_DARK_PALETTE.copy(
                canvas = (pd?.optString("bg", "")?.ifBlank { pd.optString("canvas", "") })?.ifBlank { FALLBACK_DARK_PALETTE.canvas } ?: FALLBACK_DARK_PALETTE.canvas,
                surface = pd?.optString("surface", FALLBACK_DARK_PALETTE.surface)?.ifBlank { FALLBACK_DARK_PALETTE.surface } ?: FALLBACK_DARK_PALETTE.surface,
                accent = pd?.optString("accent", FALLBACK_DARK_PALETTE.accent)?.ifBlank { FALLBACK_DARK_PALETTE.accent } ?: FALLBACK_DARK_PALETTE.accent,
                chartPrimary = pd?.optString("accent", FALLBACK_DARK_PALETTE.chartPrimary)?.ifBlank { FALLBACK_DARK_PALETTE.chartPrimary } ?: FALLBACK_DARK_PALETTE.chartPrimary,
                textPrimary = pd?.optString("text", FALLBACK_DARK_PALETTE.textPrimary)?.ifBlank { FALLBACK_DARK_PALETTE.textPrimary } ?: FALLBACK_DARK_PALETTE.textPrimary
            )
        }
        out.add(
            RemoteThemeItem(
                id = id,
                name = name,
                description = desc,
                colorModePolicy = policy,
                defaultColorMode = defMode,
                lightPalette = lightPal,
                darkPalette = darkPal
            )
        )
    }
    return if (out.isNotEmpty()) out else DEFAULT_ANDROID_THEMES
}

fun parseUiAppearanceJson(obj: org.json.JSONObject?): UiAppearanceSyncState? {
    if (obj == null) return null
    val updatedAt = obj.optLong("updated_at", 0L)
    if (updatedAt <= 0L && !obj.has("theme_id") && !obj.has("interface_id")) return null
    val tid = obj.optString("theme_id", "alethia-matrix").trim().lowercase().ifBlank { "alethia-matrix" }
    val iid = normalizeAndroidInterfaceId(obj.optString("interface_id", "editorial-dock"))
    val cm = obj.optString("color_mode", "system").trim().lowercase().let {
        if (it == "light" || it == "dark" || it == "system") it else "system"
    }
    return UiAppearanceSyncState(themeId = tid, interfaceId = iid, colorMode = cm, updatedAt = updatedAt)
}



