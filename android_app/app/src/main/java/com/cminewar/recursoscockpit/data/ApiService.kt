package com.cminewar.recursoscockpit.data

import android.annotation.SuppressLint
import android.app.ActivityManager
import android.app.UiModeManager
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.content.res.Configuration
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.BatteryManager
import android.os.Build
import android.os.Environment
import android.os.StatFs
import android.provider.Settings
import android.util.Base64
import android.util.Log
import com.cminewar.recursoscockpit.BuildConfig
import com.cminewar.recursoscockpit.i18n.I18nDictionary
import com.google.gson.Gson
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import okhttp3.Dispatcher
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import java.io.File
import java.io.FileOutputStream
import java.net.Inet4Address
import java.net.NetworkInterface
import java.net.URI
import java.security.MessageDigest
import java.util.Locale
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.TimeUnit
import javax.net.SocketFactory
import kotlin.math.roundToInt

data class HealthCheckResult(
    val isOnline: Boolean,
    val isRevoked: Boolean = false,
    val isRecursosServer: Boolean = false,
    val serverVersion: String = ""
)

data class MasterUnlockResult(
    val success: Boolean,
    val token: String = "",
    val lockedOut: Boolean = false,
    val retryAfterSec: Int = 0,
    val remainingAttempts: Int? = null,
    val errorMessage: String = ""
)

class ApiService(
    private val context: Context,
    private val securePreferences: SecurePreferences
) {
    val appContext: Context
        get() = context

    private val gson = Gson()

    private val client = OkHttpClient.Builder()
        .connectTimeout(3500, TimeUnit.MILLISECONDS)
        .readTimeout(4500, TimeUnit.MILLISECONDS)
        .build()

    // Cliente ultrarrápido de alta concurrencia para escaneo /24 en LAN
    private val scanDispatcher = Dispatcher().apply {
        maxRequests = 128
        maxRequestsPerHost = 16
    }

    private val scanClient = OkHttpClient.Builder()
        .dispatcher(scanDispatcher)
        .connectTimeout(700, TimeUnit.MILLISECONDS)
        .readTimeout(900, TimeUnit.MILLISECONDS)
        .build()

    // Caché de clientes HTTP ligados a la SocketFactory de Wi-Fi/Ethernet para sortear VPN/5G
    private val boundNormalClients = ConcurrentHashMap<SocketFactory, OkHttpClient>()
    private val boundScanClients = ConcurrentHashMap<SocketFactory, OkHttpClient>()

    @Volatile
    private var cachedTelemetryB64: String = ""

    @Volatile
    private var cachedTelemetryTsMs: Long = 0L

    fun invalidateTelemetryCache() {
        cachedTelemetryB64 = ""
        cachedTelemetryTsMs = 0L
    }

    private val allowedGithubHosts = setOf(
        "github.com",
        "api.github.com",
        "raw.githubusercontent.com",
        "objects.githubusercontent.com",
        "release-assets.githubusercontent.com"
    )

    fun isAllowedGithubUrl(url: String): Boolean {
        return try {
            val uri = URI(url.trim())
            uri.scheme.equals("https", ignoreCase = true) &&
                (uri.host?.lowercase(Locale.ROOT) in allowedGithubHosts)
        } catch (_: Exception) {
            false
        }
    }

    private fun getHttpClient(isQuickScan: Boolean, socketFactory: SocketFactory?): OkHttpClient {
        val base = if (isQuickScan) scanClient else client
        if (socketFactory == null) return base
        val cache = if (isQuickScan) boundScanClients else boundNormalClients
        if (cache.size > 8) cache.clear()
        return cache.getOrPut(socketFactory) {
            base.newBuilder().socketFactory(socketFactory).build()
        }
    }

    fun isTelevisionDevice(): Boolean {
        return try {
            val uiModeMgr = context.getSystemService(Context.UI_MODE_SERVICE) as? UiModeManager
            val isTvUiMode = uiModeMgr?.currentModeType == Configuration.UI_MODE_TYPE_TELEVISION
            val pm = context.packageManager
            val hasLeanback = pm.hasSystemFeature(PackageManager.FEATURE_LEANBACK) ||
                pm.hasSystemFeature("android.hardware.type.television")
            isTvUiMode || hasLeanback
        } catch (_: Exception) {
            false
        }
    }

    @Suppress("DEPRECATION")
    private fun resolveActiveLanIpInfo(): Triple<String, String, String> {
        // 1. Priorizar red Wi-Fi / Ethernet real vía ConnectivityManager (sin VPN ni celular)
        try {
            val cm = context.getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager
            if (cm != null) {
                val candidates = (listOfNotNull(cm.activeNetwork) + cm.allNetworks.toList()).distinct()
                for (network in candidates) {
                    val caps = cm.getNetworkCapabilities(network) ?: continue
                    val isLan = caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) ||
                        caps.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET)
                    if (!isLan || caps.hasTransport(NetworkCapabilities.TRANSPORT_VPN) || caps.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR)) {
                        continue
                    }
                    val lp = cm.getLinkProperties(network) ?: continue
                    val ifName = lp.interfaceName ?: "wlan0"
                    for (la in lp.linkAddresses) {
                        val addr = la.address
                        if (addr is Inet4Address && !addr.isLoopbackAddress) {
                            val ip = addr.hostAddress ?: continue
                            if (isPrivateRfc1918Ipv4(ip)) {
                                var mac = ""
                                try {
                                    val hw = NetworkInterface.getByName(ifName)?.hardwareAddress
                                    if (hw != null && hw.isNotEmpty()) {
                                        mac = hw.joinToString(":") { String.format("%02X", it) }
                                    }
                                } catch (_: Exception) {}
                                return Triple(ip, ifName, mac)
                            }
                        }
                    }
                }
            }
        } catch (_: Exception) {}

        // 2. Fallback por NetworkInterface excluyendo interfaces celulares, VPN y virtuales
        var fallbackCandidate: Triple<String, String, String>? = null
        try {
            val interfaces = NetworkInterface.getNetworkInterfaces()
            while (interfaces != null && interfaces.hasMoreElements()) {
                val iface = interfaces.nextElement()
                if (!iface.isUp || iface.isLoopback) continue
                val name = iface.name ?: ""
                if (isExcludedNonLanInterfaceName(name)) continue
                val addrs = iface.inetAddresses
                while (addrs.hasMoreElements()) {
                    val addr = addrs.nextElement()
                    if (addr is Inet4Address && !addr.isLoopbackAddress) {
                        val ip = addr.hostAddress ?: continue
                        if (!isPrivateRfc1918Ipv4(ip)) continue
                        var mac = ""
                        try {
                            val hw = iface.hardwareAddress
                            if (hw != null && hw.isNotEmpty()) {
                                mac = hw.joinToString(":") { String.format("%02X", it) }
                            }
                        } catch (_: Exception) {}
                        val item = Triple(ip, name.ifBlank { "wlan0" }, mac)
                        if (isPreferredLanInterfaceName(name)) {
                            return item
                        }
                        if (fallbackCandidate == null) {
                            fallbackCandidate = item
                        }
                    }
                }
            }
        } catch (_: Exception) {}
        return fallbackCandidate ?: Triple("", "", "")
    }

    @SuppressLint("HardwareIds")
    fun collectDeviceTelemetry(): NativeDeviceTelemetry {
        val manufacturer = (Build.MANUFACTURER ?: "Android").replaceFirstChar {
            if (it.isLowerCase()) it.titlecase(Locale.getDefault()) else it.toString()
        }
        val brand = (Build.BRAND ?: manufacturer).replaceFirstChar {
            if (it.isLowerCase()) it.titlecase(Locale.getDefault()) else it.toString()
        }
        val model = Build.MODEL ?: "Android Device"
        val deviceCodename = Build.DEVICE ?: ""
        val product = Build.PRODUCT ?: ""
        val board = Build.BOARD ?: ""
        val hardwareSoc = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            listOfNotNull(Build.SOC_MANUFACTURER, Build.SOC_MODEL)
                .filter { it.isNotBlank() && it != Build.UNKNOWN }
                .joinToString(" ")
                .ifBlank { Build.HARDWARE ?: "" }
        } else {
            Build.HARDWARE ?: ""
        }
        val bootloader = Build.BOOTLOADER ?: ""
        val buildDisplay = Build.DISPLAY ?: ""

        val osDistro = "Android ${Build.VERSION.RELEASE ?: ""} (API ${Build.VERSION.SDK_INT})"
        val securityPatch = Build.VERSION.SECURITY_PATCH ?: ""
        val kernelVer = System.getProperty("os.version") ?: ""
        val kernel = if (kernelVer.isNotBlank()) "Linux $kernelVer" else "Linux Android Kernel"
        val abis = Build.SUPPORTED_ABIS ?: emptyArray()
        val arch = abis.firstOrNull() ?: (System.getProperty("os.arch") ?: "arm64-v8a")
        val supportedAbis = abis.joinToString(", ")

        // CPU Model & Cores
        val cores = Runtime.getRuntime().availableProcessors().coerceAtLeast(1)
        var cpuModel = hardwareSoc
        try {
            val cpuInfoFile = File("/proc/cpuinfo")
            if (cpuInfoFile.exists() && cpuInfoFile.canRead()) {
                cpuInfoFile.forEachLine { line ->
                    val parts = line.split(":", limit = 2)
                    if (parts.size == 2) {
                        val k = parts[0].trim().lowercase(Locale.ROOT)
                        val v = parts[1].trim()
                        if ((k == "hardware" || k == "model name" || k == "processor") && v.isNotBlank() && v.toIntOrNull() == null) {
                            if (cpuModel.isBlank()) cpuModel = v
                        }
                    }
                }
            }
        } catch (_: Exception) {}
        if (cpuModel.isBlank()) {
            cpuModel = "$brand SoC ($arch)"
        }

        // RAM Total
        var ramTotalBytes = 0L
        try {
            val am = context.getSystemService(Context.ACTIVITY_SERVICE) as? ActivityManager
            if (am != null) {
                val memInfo = ActivityManager.MemoryInfo()
                am.getMemoryInfo(memInfo)
                ramTotalBytes = memInfo.totalMem
            }
        } catch (_: Exception) {}
        val ramTotalGb = if (ramTotalBytes > 0) {
            ((ramTotalBytes.toDouble() / (1024.0 * 1024.0 * 1024.0)) * 10.0).roundToInt() / 10.0
        } else 0.0

        // Almacenamiento Interno
        var storageTotalBytes = 0L
        var storageFreeBytes = 0L
        try {
            val stat = StatFs(Environment.getDataDirectory().path)
            storageTotalBytes = stat.blockCountLong * stat.blockSizeLong
            storageFreeBytes = stat.availableBlocksLong * stat.blockSizeLong
        } catch (_: Exception) {}
        val storageTotalGb = if (storageTotalBytes > 0) {
            ((storageTotalBytes.toDouble() / (1024.0 * 1024.0 * 1024.0)) * 10.0).roundToInt() / 10.0
        } else 0.0
        val storageFreeGb = if (storageFreeBytes > 0) {
            ((storageFreeBytes.toDouble() / (1024.0 * 1024.0 * 1024.0)) * 10.0).roundToInt() / 10.0
        } else 0.0

        val isTvDevice = isTelevisionDevice()
        // Batería (solo si el equipo tiene batería física real; nunca en Android TV)
        var batteryPercent: Int? = null
        var batteryCharging: Boolean? = null
        if (!isTvDevice) {
            try {
                val batIntent = context.registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
                val isPresent = batIntent?.getBooleanExtra(BatteryManager.EXTRA_PRESENT, false) ?: false
                if (isPresent) {
                    val bm = context.getSystemService(Context.BATTERY_SERVICE) as? BatteryManager
                    if (bm != null) {
                        val cap = bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)
                        if (cap in 0..100) batteryPercent = cap
                        batteryCharging = bm.isCharging
                    }
                }
            } catch (_: Exception) {}
        }

        // Pantalla
        var screenRes = ""
        try {
            val dm = context.resources.displayMetrics
            if (dm != null && dm.widthPixels > 0 && dm.heightPixels > 0) {
                screenRes = "${dm.widthPixels}x${dm.heightPixels} (${dm.densityDpi} dpi)"
            }
        } catch (_: Exception) {}

        // Red Local Wi-Fi / Ethernet prioritaria
        val (localIp, ifaceName, macAddr) = resolveActiveLanIpInfo()

        // Android ID & Huella Criptográfica Única
        val androidId = try {
            Settings.Secure.getString(context.contentResolver, Settings.Secure.ANDROID_ID) ?: ""
        } catch (_: Exception) {
            ""
        }
        val seed = "android_native:${androidId.ifBlank { Build.FINGERPRINT ?: model }}:$model:$board"
        val digest = MessageDigest.getInstance("SHA-256").digest(seed.toByteArray(Charsets.UTF_8))
        val hexFp = digest.joinToString("") { "%02x".format(it) }.take(16)
        val hardwareId = "and_$hexFp"

        val displayModel = if (model.lowercase(Locale.ROOT).startsWith(manufacturer.lowercase(Locale.ROOT))) {
            model
        } else {
            "$manufacturer $model"
        }
        val cleanHost = "${brand}-${model}".replace(Regex("[^a-zA-Z0-9_-]"), "-")

        return NativeDeviceTelemetry(
            clientType = "android_native",
            clientLabel = if (isTvDevice) {
                I18nDictionary.t(context, "native_android.client_label_tv", "App Nativa Android TV (.apk)")
            } else {
                I18nDictionary.t(context, "native_android.client_label_mobile", "App Nativa Android (.apk)")
            },
            accessLevel = "FULL_NATIVE_ACCESS",
            fullAccess = true,
            dexCapable = false,
            appVersion = getInstalledClientVersion(),
            clientVersion = getInstalledClientVersion(),
            rootAccess = RootManager.hasRootAccess,
            rootMethod = RootManager.rootMethod,
            hardwareId = hardwareId,
            installId = hardwareId,
            name = if (deviceCodename.isNotBlank()) "$displayModel ($deviceCodename)" else displayModel,
            hostname = cleanHost,
            manufacturer = manufacturer,
            brand = brand,
            model = model,
            deviceCodename = deviceCodename,
            product = product,
            board = board,
            hardwareSoc = hardwareSoc,
            bootloader = bootloader,
            buildDisplay = buildDisplay,
            chassisType = if (isTvDevice) {
                I18nDictionary.t(context, "native_android.chassis_tv", "Android TV / Smart TV")
            } else {
                I18nDictionary.t(context, "native_android.chassis_mobile", "Android Mobile / Tablet")
            },
            osDistro = osDistro,
            osInfo = osDistro,
            securityPatch = securityPatch,
            kernel = kernel,
            arch = arch,
            architecture = arch,
            supportedAbis = supportedAbis,
            cpuModel = cpuModel,
            cpuCoresPhysical = cores,
            cpuCoresLogical = cores,
            ramTotalBytes = ramTotalBytes,
            ramTotalGb = ramTotalGb,
            storageTotalBytes = storageTotalBytes,
            storageTotalGb = storageTotalGb,
            storageFreeGb = storageFreeGb,
            batteryPercent = batteryPercent,
            batteryCharging = batteryCharging,
            telemetrySource = "native_os",
            screenResolution = screenRes,
            localIp = localIp,
            interfaceName = ifaceName,
            macAddress = macAddr
        )
    }

    fun getDeviceTelemetryJson(): String {
        return try {
            gson.toJson(collectDeviceTelemetry())
        } catch (e: Exception) {
            "{}"
        }
    }

    private fun getEncodedTelemetryHeader(): String {
        val now = System.currentTimeMillis()
        val existing = cachedTelemetryB64
        if (existing.isNotEmpty() && (now - cachedTelemetryTsMs) < 30_000L) {
            return existing
        }
        return try {
            val jsonBytes = getDeviceTelemetryJson().toByteArray(Charsets.UTF_8)
            val encoded = Base64.encodeToString(jsonBytes, Base64.NO_WRAP)
            cachedTelemetryB64 = encoded
            cachedTelemetryTsMs = now
            encoded
        } catch (e: Exception) {
            ""
        }
    }

    fun isValidWanDomain(raw: String): Boolean {
        val clean = raw.trim()
        if (clean.isEmpty()) return false
        val host = clean.removePrefix("https://").removePrefix("http://")
            .substringBefore("/")
            .substringBefore(":")
            .trim()
            .lowercase(Locale.ROOT)
        if (host.isEmpty() || host == "localhost" || host == "127.0.0.1" || host == "::1" || host.endsWith(".local")) {
            return false
        }
        if (host.matches(Regex("""^\d{1,3}(\.\d{1,3}){3}$""")) || host.contains(":")) {
            return false
        }
        return host.contains(".")
    }

    fun learnWanDomain(raw: String) {
        val clean = raw.trim()
        if (isValidWanDomain(clean) && clean != securePreferences.wanDomain) {
            securePreferences.wanDomain = clean
        }
    }

    fun isRemoteVersionNewer(remoteVer: String, localVer: String): Boolean {
        fun parseParts(raw: String): List<Int> {
            return raw.trim().removePrefix("v").removePrefix("V")
                .split(".")
                .map { it.takeWhile { ch -> ch.isDigit() }.toIntOrNull() ?: 0 }
        }
        val r = parseParts(remoteVer)
        val l = parseParts(localVer)
        val maxLen = maxOf(r.size, l.size, 3)
        for (i in 0 until maxLen) {
            val rv = r.getOrElse(i) { 0 }
            val lv = l.getOrElse(i) { 0 }
            if (rv != lv) return rv > lv
        }
        return false
    }

    private fun applyAuthAndTelemetryHeaders(reqBuilder: Request.Builder, includeTelemetry: Boolean = true) {
        val tvFlag = if (isTelevisionDevice()) "; AndroidTV" else ""
        reqBuilder.header("User-Agent", "RecursosCockpit-Android/${BuildConfig.VERSION_NAME} (Android ${Build.VERSION.RELEASE}; ${Build.MANUFACTURER} ${Build.MODEL}$tvFlag; ComposeNative; FullAccess)")
        reqBuilder.header("X-Recursos-Client", "android_native")
        if (includeTelemetry) {
            val telemetryB64 = getEncodedTelemetryHeader()
            if (telemetryB64.isNotEmpty()) {
                reqBuilder.header("X-Device-Telemetry", telemetryB64)
            }
        }
        val token = securePreferences.deviceToken.trim()
        if (token.isNotEmpty()) {
            reqBuilder.header("X-Device-Token", token)
            reqBuilder.header("Authorization", "Bearer $token")
        }
    }

    suspend fun probeNode(
        baseUrl: String,
        isQuickScan: Boolean = false,
        socketFactory: SocketFactory? = null
    ): HealthCheckResult = withContext(Dispatchers.IO) {
        try {
            val url = "${baseUrl.trimEnd('/')}/api/version"
            val reqBuilder = Request.Builder().url(url)
            applyAuthAndTelemetryHeaders(reqBuilder, includeTelemetry = !isQuickScan)

            val httpClient = getHttpClient(isQuickScan, socketFactory)
            httpClient.newCall(reqBuilder.build()).execute().use { response ->
                if (response.isSuccessful) {
                    val body = response.body?.string() ?: ""
                    var detectedVer = ""
                    try {
                        val jsonObj = org.json.JSONObject(body)
                        learnWanDomain(jsonObj.optString("public_domain", ""))
                        detectedVer = jsonObj.optString("current_version", "")
                            .ifBlank { jsonObj.optString("local_version", "") }
                            .ifBlank { jsonObj.optString("version", "") }
                            .trim()
                    } catch (_: Exception) {}
                    val isRecursos = body.contains("Recursos") || body.contains("version") || body.contains("current_version")
                    HealthCheckResult(isOnline = true, isRevoked = false, isRecursosServer = isRecursos, serverVersion = detectedVer)
                } else if (response.code == 403) {
                    val body = response.body?.string() ?: ""
                    val isLocked = body.isBlank() ||
                        body.contains("locked", ignoreCase = true) ||
                        body.contains("denegado", ignoreCase = true) ||
                        body.contains("certificado", ignoreCase = true) ||
                        body.contains("protegido", ignoreCase = true)
                    HealthCheckResult(isOnline = true, isRevoked = isLocked, isRecursosServer = true)
                } else {
                    if (!isQuickScan) {
                        Log.w("RecursosCockpit", "Sonda $url devolvió HTTP ${response.code}")
                    }
                    HealthCheckResult(isOnline = false)
                }
            }
        } catch (e: Exception) {
            if (!isQuickScan) {
                Log.w("RecursosCockpit", "Fallo sondeando $baseUrl: ${e.javaClass.simpleName}: ${e.message}")
            }
            HealthCheckResult(isOnline = false)
        }
    }

    suspend fun unlockWithMasterPassword(baseUrl: String, masterPassword: String): MasterUnlockResult = withContext(Dispatchers.IO) {
        val cleanPwd = masterPassword.trim()
        if (cleanPwd.isEmpty()) {
            return@withContext MasterUnlockResult(success = false, errorMessage = "empty")
        }
        try {
            val url = "${baseUrl.trimEnd('/')}/api/auth/unlock"
            val payload = mapOf(
                "key" to cleanPwd,
                "device_telemetry" to collectDeviceTelemetry()
            )
            val jsonBody = gson.toJson(payload).toRequestBody("application/json; charset=utf-8".toMediaType())
            val reqBuilder = Request.Builder().url(url).post(jsonBody)
            applyAuthAndTelemetryHeaders(reqBuilder)

            client.newCall(reqBuilder.build()).execute().use { response ->
                val body = response.body?.string() ?: ""
                if (response.isSuccessful) {
                    val jsonObj = try {
                        org.json.JSONObject(body)
                    } catch (_: Exception) {
                        org.json.JSONObject()
                    }
                    val ok = jsonObj.optBoolean("success", false)
                    val returnedToken = jsonObj.optString("token", "").trim()
                    if (ok && returnedToken.isNotEmpty()) {
                        securePreferences.deviceToken = returnedToken
                        securePreferences.isCertRevoked = false
                        return@withContext MasterUnlockResult(success = true, token = returnedToken)
                    }
                    return@withContext MasterUnlockResult(success = false, errorMessage = "invalid_response")
                } else if (response.code == 429) {
                    val jsonObj = try { org.json.JSONObject(body) } catch (_: Exception) { org.json.JSONObject() }
                    val retrySec = jsonObj.optInt(
                        "retry_after",
                        response.header("Retry-After")?.toIntOrNull() ?: 900
                    )
                    return@withContext MasterUnlockResult(
                        success = false,
                        lockedOut = true,
                        retryAfterSec = retrySec
                    )
                } else if (response.code == 403) {
                    val jsonObj = try { org.json.JSONObject(body) } catch (_: Exception) { org.json.JSONObject() }
                    val rem = if (jsonObj.has("remaining_attempts")) jsonObj.optInt("remaining_attempts", -1).takeIf { it >= 0 } else null
                    return@withContext MasterUnlockResult(
                        success = false,
                        remainingAttempts = rem
                    )
                } else {
                    return@withContext MasterUnlockResult(
                        success = false,
                        errorMessage = "http_${response.code}"
                    )
                }
            }
        } catch (e: Exception) {
            Log.w("RecursosCockpit", "Fallo en /api/auth/unlock contra $baseUrl: ${e.javaClass.simpleName}")
            MasterUnlockResult(success = false, errorMessage = e.javaClass.simpleName)
        }
    }

    suspend fun registerDeviceWithServer(baseUrl: String): Boolean = withContext(Dispatchers.IO) {
        try {
            val url = "${baseUrl.trimEnd('/')}/api/auth/register-device"
            val payload = mapOf("device_telemetry" to collectDeviceTelemetry())
            val jsonBody = gson.toJson(payload).toRequestBody("application/json; charset=utf-8".toMediaType())
            val reqBuilder = Request.Builder().url(url).post(jsonBody)
            applyAuthAndTelemetryHeaders(reqBuilder)

            client.newCall(reqBuilder.build()).execute().use { response ->
                if (response.isSuccessful) {
                    val body = response.body?.string() ?: ""
                    try {
                        val jsonObj = org.json.JSONObject(body)
                        val returnedToken = jsonObj.optString("token", "").trim()
                        if (returnedToken.isNotEmpty() && returnedToken != securePreferences.deviceToken) {
                            securePreferences.deviceToken = returnedToken
                        }
                        securePreferences.isCertRevoked = false
                    } catch (_: Exception) {}
                    true
                } else {
                    if (response.code == 403) {
                        securePreferences.isCertRevoked = true
                    }
                    false
                }
            }
        } catch (_: Exception) {
            false
        }
    }

    private fun isRevocationResponse(body: String): Boolean {
        return try {
            val trimmed = body.trim()
            if (trimmed.isEmpty()) return true
            if (!trimmed.startsWith("{")) return false
            val obj = org.json.JSONObject(trimmed)
            if (obj.optBoolean("revoked", false) || obj.optBoolean("is_trusted", true) == false) return true
            val code = obj.optString("code", "").lowercase(Locale.ROOT)
            val err = (obj.optString("error", "") + " " + obj.optString("message", "")).lowercase(Locale.ROOT)
            code.contains("revoked") || code.contains("unauthorized") || code.contains("cert") ||
                err.contains("revocad") || err.contains("certificad") || err.contains("no autorizado") || err.contains("unauthorized")
        } catch (_: Exception) {
            false
        }
    }

    suspend fun apiGetJson(
        baseUrl: String,
        path: String,
        timeoutMs: Long = 6000L
    ): Pair<org.json.JSONObject?, Int> = withContext(Dispatchers.IO) {
        val cleanBase = baseUrl.trim().trimEnd('/')
        if (cleanBase.isEmpty()) return@withContext Pair(null, 0)
        val normPath = if (path.startsWith("/")) path else "/$path"
        try {
            val reqBuilder = Request.Builder().url("$cleanBase$normPath")
            applyAuthAndTelemetryHeaders(reqBuilder, includeTelemetry = false)
            val callClient = if (timeoutMs != 4500L) {
                client.newBuilder().readTimeout(timeoutMs, TimeUnit.MILLISECONDS).build()
            } else {
                client
            }
            callClient.newCall(reqBuilder.build()).execute().use { response ->
                val body = response.body?.string() ?: ""
                if (response.code == 403) {
                    if (isRevocationResponse(body) || normPath.startsWith("/api/metrics") || normPath.startsWith("/api/health")) {
                        securePreferences.isCertRevoked = true
                    }
                    return@withContext Pair(null, 403)
                }
                if (response.isSuccessful) {
                    val obj = try {
                        val trimmed = body.trim()
                        if (trimmed.startsWith("[")) {
                            org.json.JSONObject().apply { put("items", org.json.JSONArray(trimmed)) }
                        } else {
                            org.json.JSONObject(trimmed.ifBlank { "{}" })
                        }
                    } catch (_: Exception) {
                        org.json.JSONObject()
                    }
                    Pair(obj, response.code)
                } else {
                    Pair(null, response.code)
                }
            }
        } catch (e: Exception) {
            Log.w("RecursosCockpit", "GET $normPath falló: ${e.message}")
            Pair(null, 0)
        }
    }

    suspend fun apiGetBytes(
        baseUrl: String,
        path: String,
        timeoutMs: Long = 8000L
    ): ByteArray? = withContext(Dispatchers.IO) {
        val cleanBase = baseUrl.trim().trimEnd('/')
        if (cleanBase.isEmpty()) return@withContext null
        val normPath = if (path.startsWith("/")) path else "/$path"
        try {
            val reqBuilder = Request.Builder().url("$cleanBase$normPath")
            applyAuthAndTelemetryHeaders(reqBuilder, includeTelemetry = false)
            val callClient = if (timeoutMs != 4500L) {
                client.newBuilder().readTimeout(timeoutMs, TimeUnit.MILLISECONDS).build()
            } else {
                client
            }
            callClient.newCall(reqBuilder.build()).execute().use { response ->
                if (response.isSuccessful) response.body?.bytes() else null
            }
        } catch (_: Exception) {
            null
        }
    }

    suspend fun downloadAssetVideoToCache(
        baseUrl: String,
        assetId: String,
        timeoutMs: Long = 45000L
    ): Pair<File?, Int> = withContext(Dispatchers.IO) {
        val cleanBase = baseUrl.trim().trimEnd('/')
        if (cleanBase.isEmpty() || assetId.isBlank()) return@withContext Pair(null, 0)
        val safeId = assetId.replace(Regex("[^A-Za-z0-9._-]"), "_")
        val cacheDir = File(context.cacheDir, "videoface_cache").apply { mkdirs() }
        val outFile = File(cacheDir, "$safeId.mp4")
        if (outFile.isFile && outFile.length() > 1024L) {
            outFile.setLastModified(System.currentTimeMillis())
            return@withContext Pair(outFile, 200)
        }
        val tmpFile = File.createTempFile("vf_", ".mp4.part", cacheDir)
        val url = "$cleanBase/api/videoface/asset-video?asset_id=${android.net.Uri.encode(assetId)}"
        try {
            val reqBuilder = Request.Builder().url(url)
            applyAuthAndTelemetryHeaders(reqBuilder, includeTelemetry = false)
            val dlClient = client.newBuilder()
                .connectTimeout(10, TimeUnit.SECONDS)
                .readTimeout(timeoutMs, TimeUnit.MILLISECONDS)
                .build()
            dlClient.newCall(reqBuilder.build()).execute().use { response ->
                val code = response.code
                if (!response.isSuccessful) {
                    tmpFile.delete()
                    return@withContext Pair(null, code)
                }
                val body = response.body ?: run {
                    tmpFile.delete()
                    return@withContext Pair(null, code)
                }
                var bytesWritten = 0L
                val buf = ByteArray(16384)
                FileOutputStream(tmpFile).use { fos ->
                    body.byteStream().use { ins ->
                        while (true) {
                            ensureActive()
                            val read = ins.read(buf)
                            if (read <= 0) break
                            fos.write(buf, 0, read)
                            bytesWritten += read
                        }
                    }
                }
                if (bytesWritten <= 1024L) {
                    tmpFile.delete()
                    return@withContext Pair(null, code)
                }
                if (outFile.exists()) outFile.delete()
                if (!tmpFile.renameTo(outFile)) {
                    tmpFile.copyTo(outFile, overwrite = true)
                    tmpFile.delete()
                }
                outFile.setLastModified(System.currentTimeMillis())
                val cached = cacheDir.listFiles { f -> f.isFile && f.name.endsWith(".mp4") }
                    ?.sortedByDescending { it.lastModified() }
                    ?: emptyList()
                if (cached.size > 12) {
                    cached.drop(12).forEach { old ->
                        try {
                            old.delete()
                        } catch (_: Exception) {}
                    }
                }
                Pair(outFile, code)
            }
        } catch (ce: CancellationException) {
            tmpFile.delete()
            throw ce
        } catch (e: Exception) {
            Log.w("RecursosCockpit", "Descarga vídeo $assetId falló: ${e.message}")
            tmpFile.delete()
            Pair(null, 0)
        }
    }

    suspend fun downloadDubbingVideoToCache(
        baseUrl: String,
        videoId: Int,
        track: String = "dubbed",
        forceRefresh: Boolean = false,
        timeoutMs: Long = 60000L
    ): Pair<File?, Int> = withContext(Dispatchers.IO) {
        val cleanBase = baseUrl.trim().trimEnd('/')
        if (cleanBase.isEmpty() || videoId <= 0) return@withContext Pair(null, 0)
        val safeTrack = if (track == "original") "original" else "dubbed"
        val cacheDir = File(context.cacheDir, "dubbing_cache").apply { mkdirs() }
        val outFile = File(cacheDir, "dub_${videoId}_${safeTrack}.mp4")
        if (!forceRefresh && outFile.isFile && outFile.length() > 1024L) {
            outFile.setLastModified(System.currentTimeMillis())
            return@withContext Pair(outFile, 200)
        }
        val tmpFile = File.createTempFile("dub_", ".mp4.part", cacheDir)
        val url = "$cleanBase/api/dubbing/video?video_id=$videoId&track=${android.net.Uri.encode(safeTrack)}"
        try {
            val reqBuilder = Request.Builder().url(url)
            applyAuthAndTelemetryHeaders(reqBuilder, includeTelemetry = false)
            val dlClient = client.newBuilder()
                .connectTimeout(10, TimeUnit.SECONDS)
                .readTimeout(timeoutMs, TimeUnit.MILLISECONDS)
                .build()
            dlClient.newCall(reqBuilder.build()).execute().use { response ->
                val code = response.code
                if (!response.isSuccessful) {
                    tmpFile.delete()
                    return@withContext Pair(null, code)
                }
                val body = response.body ?: run {
                    tmpFile.delete()
                    return@withContext Pair(null, code)
                }
                var bytesWritten = 0L
                val buf = ByteArray(16384)
                FileOutputStream(tmpFile).use { fos ->
                    body.byteStream().use { ins ->
                        while (true) {
                            ensureActive()
                            val read = ins.read(buf)
                            if (read <= 0) break
                            fos.write(buf, 0, read)
                            bytesWritten += read
                        }
                    }
                }
                if (bytesWritten <= 1024L) {
                    tmpFile.delete()
                    return@withContext Pair(null, code)
                }
                if (outFile.exists()) outFile.delete()
                if (!tmpFile.renameTo(outFile)) {
                    tmpFile.copyTo(outFile, overwrite = true)
                    tmpFile.delete()
                }
                outFile.setLastModified(System.currentTimeMillis())
                val cached = cacheDir.listFiles { f -> f.isFile && f.name.endsWith(".mp4") }
                    ?.sortedByDescending { it.lastModified() }
                    ?: emptyList()
                if (cached.size > 8) {
                    cached.drop(8).forEach { old ->
                        try {
                            old.delete()
                        } catch (_: Exception) {}
                    }
                }
                Pair(outFile, code)
            }
        } catch (ce: CancellationException) {
            tmpFile.delete()
            throw ce
        } catch (e: Exception) {
            Log.w("RecursosCockpit", "Descarga vídeo doblaje $videoId ($safeTrack) falló: ${e.message}")
            tmpFile.delete()
            Pair(null, 0)
        }
    }

    suspend fun apiGetJsonArray(
        baseUrl: String,
        path: String,
        timeoutMs: Long = 6000L
    ): Pair<org.json.JSONArray?, Int> = withContext(Dispatchers.IO) {
        val cleanBase = baseUrl.trim().trimEnd('/')
        if (cleanBase.isEmpty()) return@withContext Pair(null, 0)
        val normPath = if (path.startsWith("/")) path else "/$path"
        try {
            val reqBuilder = Request.Builder().url("$cleanBase$normPath")
            applyAuthAndTelemetryHeaders(reqBuilder, includeTelemetry = false)
            val callClient = if (timeoutMs != 4500L) {
                client.newBuilder().readTimeout(timeoutMs, TimeUnit.MILLISECONDS).build()
            } else {
                client
            }
            callClient.newCall(reqBuilder.build()).execute().use { response ->
                val body = response.body?.string() ?: ""
                if (response.code == 403) {
                    if (isRevocationResponse(body)) securePreferences.isCertRevoked = true
                    return@withContext Pair(null, 403)
                }
                if (response.isSuccessful) {
                    val arr = try {
                        val trimmed = body.trim()
                        when {
                            trimmed.startsWith("[") -> org.json.JSONArray(trimmed)
                            trimmed.startsWith("{") -> {
                                val obj = org.json.JSONObject(trimmed)
                                obj.optJSONArray("devices") ?: obj.optJSONArray("items") ?: org.json.JSONArray()
                            }
                            else -> org.json.JSONArray()
                        }
                    } catch (_: Exception) {
                        org.json.JSONArray()
                    }
                    Pair(arr, response.code)
                } else {
                    Pair(null, response.code)
                }
            }
        } catch (e: Exception) {
            Log.w("RecursosCockpit", "GET array $normPath falló: ${e.message}")
            Pair(null, 0)
        }
    }

    suspend fun fetchProcessHistory(
        baseUrl: String,
        metric: String = "cpu",
        hours: Int = 24
    ): Pair<org.json.JSONObject?, Int> {
        val encMetric = java.net.URLEncoder.encode(metric, "UTF-8")
        return apiGetJson(
            baseUrl,
            "/api/metrics/process-history?hours=$hours&metric=$encMetric",
            timeoutMs = 8000L
        )
    }

    suspend fun runLocalSpeedtest(
        baseUrl: String,
        sizeMb: Int = 16
    ): org.json.JSONObject = withContext(Dispatchers.IO) {
        val result = org.json.JSONObject()
        val cleanBase = baseUrl.trim().trimEnd('/')
        if (cleanBase.isEmpty()) {
            return@withContext result.put("ok", false).put("error", "No server")
        }
        try {
            // 1. Medición de latencia local (/api/version) y descarga (/api/net/speedtest/payload?bytes=...)
            val latencies = mutableListOf<Double>()
            repeat(3) {
                val t0 = System.nanoTime()
                val reqPing = Request.Builder().url("$cleanBase/api/version").get()
                applyAuthAndTelemetryHeaders(reqPing, includeTelemetry = false)
                client.newCall(reqPing.build()).execute().use { r ->
                    r.body?.close()
                    if (r.isSuccessful) {
                        latencies.add((System.nanoTime() - t0) / 1_000_000.0)
                    }
                }
            }
            val pingAvg = if (latencies.isNotEmpty()) latencies.average() else 0.0
            val jitter = if (latencies.size > 1) {
                latencies.zipWithNext { a, b -> kotlin.math.abs(a - b) }.average()
            } else 0.0

            val dlSizeBytes = sizeMb.coerceIn(2, 32) * 1024 * 1024
            val tDlStart = System.nanoTime()
            var dlBytes = 0L
            val dlClient = client.newBuilder().readTimeout(25, TimeUnit.SECONDS).build()
            val reqDl = Request.Builder().url("$cleanBase/api/net/speedtest/payload?bytes=$dlSizeBytes").get()
            applyAuthAndTelemetryHeaders(reqDl, includeTelemetry = false)
            dlClient.newCall(reqDl.build()).execute().use { r ->
                if (!r.isSuccessful) throw IllegalStateException("HTTP ${r.code}")
                val buf = ByteArray(32768)
                r.body?.byteStream()?.use { ins ->
                    while (true) {
                        val n = ins.read(buf)
                        if (n <= 0) break
                        dlBytes += n
                    }
                }
            }
            val dlElapsedSec = ((System.nanoTime() - tDlStart) / 1_000_000_000.0).coerceAtLeast(0.05)
            val dlMbps = (dlBytes * 8.0) / (dlElapsedSec * 1_000_000.0)

            // 2. Medición de subida local
            val uploadBytes = (minOf(sizeMb, 12).coerceAtLeast(2)) * 1024 * 1024
            val upPayload = ByteArray(uploadBytes)
            val tUlStart = System.nanoTime()
            val reqUl = Request.Builder()
                .url("$cleanBase/api/net/speedtest/payload")
                .post(upPayload.toRequestBody("application/octet-stream".toMediaType()))
            applyAuthAndTelemetryHeaders(reqUl, includeTelemetry = false)
            dlClient.newCall(reqUl.build()).execute().use { r ->
                r.body?.close()
                if (!r.isSuccessful) throw IllegalStateException("HTTP ${r.code}")
            }
            val ulElapsedSec = ((System.nanoTime() - tUlStart) / 1_000_000_000.0).coerceAtLeast(0.05)
            val ulMbps = (uploadBytes * 8.0) / (ulElapsedSec * 1_000_000.0)

            result.put("ok", true)
            result.put("download_mbps", dlMbps)
            result.put("upload_mbps", ulMbps)
            result.put("ping_ms", pingAvg)
            result.put("jitter_ms", jitter)
            result.put("bytes_transferred", dlBytes + uploadBytes)
        } catch (e: Exception) {
            result.put("ok", false)
            result.put("error", e.message ?: "Error speedtest LAN")
        }
        result
    }

    suspend fun apiPostJson(
        baseUrl: String,
        path: String,
        payload: Map<String, Any?> = emptyMap(),
        timeoutMs: Long = 10000L
    ): Pair<org.json.JSONObject?, Int> = withContext(Dispatchers.IO) {
        val cleanBase = baseUrl.trim().trimEnd('/')
        if (cleanBase.isEmpty()) return@withContext Pair(null, 0)
        val normPath = if (path.startsWith("/")) path else "/$path"
        try {
            val jsonBody = gson.toJson(payload).toRequestBody("application/json; charset=utf-8".toMediaType())
            val reqBuilder = Request.Builder().url("$cleanBase$normPath").post(jsonBody)
            applyAuthAndTelemetryHeaders(reqBuilder, includeTelemetry = false)
            val callClient = client.newBuilder().readTimeout(timeoutMs, TimeUnit.MILLISECONDS).build()
            callClient.newCall(reqBuilder.build()).execute().use { response ->
                val body = response.body?.string() ?: ""
                if (response.code == 403) {
                    if (isRevocationResponse(body)) {
                        securePreferences.isCertRevoked = true
                    }
                    val errObj = try {
                        org.json.JSONObject(body.ifBlank { "{}" })
                    } catch (_: Exception) {
                        org.json.JSONObject()
                    }
                    return@withContext Pair(errObj, 403)
                }
                val obj = try {
                    org.json.JSONObject(body.ifBlank { "{}" })
                } catch (_: Exception) {
                    org.json.JSONObject()
                }
                Pair(obj, response.code)
            }
        } catch (e: Exception) {
            Log.w("RecursosCockpit", "POST $normPath falló: ${e.message}")
            Pair(null, 0)
        }
    }

    suspend fun apiDeleteJson(
        baseUrl: String,
        path: String,
        timeoutMs: Long = 8000L
    ): Pair<org.json.JSONObject?, Int> = withContext(Dispatchers.IO) {
        val cleanBase = baseUrl.trim().trimEnd('/')
        if (cleanBase.isEmpty()) return@withContext Pair(null, 0)
        val normPath = if (path.startsWith("/")) path else "/$path"
        try {
            val reqBuilder = Request.Builder().url("$cleanBase$normPath").delete()
            applyAuthAndTelemetryHeaders(reqBuilder, includeTelemetry = false)
            val callClient = client.newBuilder().readTimeout(timeoutMs, TimeUnit.MILLISECONDS).build()
            callClient.newCall(reqBuilder.build()).execute().use { response ->
                val body = response.body?.string() ?: ""
                if (response.code == 403) {
                    if (isRevocationResponse(body)) {
                        securePreferences.isCertRevoked = true
                    }
                    val errObj = try {
                        org.json.JSONObject(body.ifBlank { "{}" })
                    } catch (_: Exception) {
                        org.json.JSONObject()
                    }
                    return@withContext Pair(errObj, 403)
                }
                val obj = try {
                    org.json.JSONObject(body.ifBlank { "{}" })
                } catch (_: Exception) {
                    org.json.JSONObject()
                }
                Pair(obj, response.code)
            }
        } catch (e: Exception) {
            Log.w("RecursosCockpit", "DELETE $normPath falló: ${e.message}")
            Pair(null, 0)
        }
    }

    suspend fun fetchRawMetrics(baseUrl: String): Pair<org.json.JSONObject?, Boolean> = withContext(Dispatchers.IO) {
        val (obj, code) = apiGetJson(baseUrl, "/api/metrics", timeoutMs = 5500L)
        if (code == 403) return@withContext Pair(null, true)
        if (obj != null) {
            val authObj = obj.optJSONObject("auth_status")
            val tok = authObj?.optString("token", "")?.trim() ?: ""
            if (tok.isNotEmpty() && tok != securePreferences.deviceToken) {
                securePreferences.deviceToken = tok
            }
            securePreferences.isCertRevoked = false
            val verObj = obj.optJSONObject("version_info")
            val sysObj = obj.optJSONObject("system")
            val pubDom = (verObj?.optString("public_domain", "") ?: "").ifBlank {
                sysObj?.optString("public_domain", "") ?: ""
            }
            learnWanDomain(pubDom)
            return@withContext Pair(obj, false)
        }
        Pair(null, false)
    }

    /** Proyección ligera (~2 KB) para el widget adaptativo; fallback automático a /api/metrics. */
    suspend fun fetchWidgetMetrics(baseUrl: String): Pair<org.json.JSONObject?, Boolean> = withContext(Dispatchers.IO) {
        val (obj, code) = apiGetJson(baseUrl, "/api/metrics?scope=widget", timeoutMs = 4500L)
        if (code == 403) return@withContext Pair(null, true)
        if (obj != null) {
            val authObj = obj.optJSONObject("auth_status")
            val tok = authObj?.optString("token", "")?.trim() ?: ""
            if (tok.isNotEmpty() && tok != securePreferences.deviceToken) {
                securePreferences.deviceToken = tok
            }
            securePreferences.isCertRevoked = false
            val sysObj = obj.optJSONObject("system")
            learnWanDomain(sysObj?.optString("public_domain", "") ?: "")
            return@withContext Pair(obj, false)
        }
        if (code == 200) return@withContext Pair(null, false)
        fetchRawMetrics(baseUrl)
    }

    private fun stripHeavyThemeAssetsForCache(obj: org.json.JSONObject): String {
        val copy = org.json.JSONObject(obj.toString())
        val arr = copy.optJSONArray("themes")
        if (arr != null) {
            for (i in 0 until arr.length()) {
                val t = arr.optJSONObject(i) ?: continue
                t.remove("assets")
            }
        }
        return copy.toString()
    }

    suspend fun fetchThemesCatalog(baseUrl: String): List<RemoteThemeItem> = withContext(Dispatchers.IO) {
        val (obj, code) = apiGetJson(baseUrl, "/api/themes", timeoutMs = 8000L)
        if (code == 200 && obj != null) {
            val parsed = parseRemoteThemesCatalog(obj)
            if (parsed.isNotEmpty()) {
                try {
                    securePreferences.cachedThemesCatalogJson = stripHeavyThemeAssetsForCache(obj)
                } catch (_: Exception) {}
                return@withContext parsed
            }
        }
        loadCachedThemesCatalog()
    }

    suspend fun syncThemesCatalog(baseUrl: String): List<RemoteThemeItem> = withContext(Dispatchers.IO) {
        apiPostJson(baseUrl, "/api/themes/sync", emptyMap(), timeoutMs = 15000L)
        fetchThemesCatalog(baseUrl)
    }

    fun loadCachedThemesCatalog(): List<RemoteThemeItem> {
        val raw = securePreferences.cachedThemesCatalogJson.trim()
        if (raw.isEmpty()) return DEFAULT_ANDROID_THEMES
        return try {
            parseRemoteThemesCatalog(org.json.JSONObject(raw))
        } catch (_: Exception) {
            DEFAULT_ANDROID_THEMES
        }
    }

    suspend fun fetchUiAppearance(baseUrl: String): UiAppearanceSyncState? = withContext(Dispatchers.IO) {
        val (obj, code) = apiGetJson(baseUrl, "/api/ui/appearance", timeoutMs = 5000L)
        if (code == 200 && obj != null) parseUiAppearanceJson(obj) else null
    }

    suspend fun pushUiAppearance(
        baseUrl: String,
        themeId: String,
        interfaceId: String,
        colorMode: String
    ): UiAppearanceSyncState? = withContext(Dispatchers.IO) {
        val payload = mapOf(
            "theme_id" to themeId.trim().lowercase(),
            "interface_id" to normalizeAndroidInterfaceId(interfaceId),
            "color_mode" to if (colorMode == "light" || colorMode == "dark" || colorMode == "system") colorMode else "system"
        )
        val (obj, code) = apiPostJson(baseUrl, "/api/ui/appearance", payload, timeoutMs = 6000L)
        if (code == 200 && obj != null) parseUiAppearanceJson(obj) else null
    }

    fun getInstalledClientVersion(): String {
        val fromPkg = try {
            val info = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                context.packageManager.getPackageInfo(
                    context.packageName,
                    PackageManager.PackageInfoFlags.of(0)
                )
            } else {
                @Suppress("DEPRECATION")
                context.packageManager.getPackageInfo(context.packageName, 0)
            }
            info?.versionName?.trim()?.removePrefix("v")?.removePrefix("V") ?: ""
        } catch (_: Exception) {
            ""
        }
        return fromPkg.ifBlank { BuildConfig.VERSION_NAME.trim().removePrefix("v").removePrefix("V") }
    }

    private fun isNativeAndroidReleaseTag(tagName: String): Boolean {
        val low = tagName.trim().lowercase(Locale.ROOT)
        return low.startsWith("android-v") || low.startsWith("native-")
    }

    private fun isCompatibleNativeAndroidVersion(candVer: String, canonicalRemoteVer: String): Boolean {
        val candMajor = candVer.split(".").firstOrNull()?.toIntOrNull() ?: return false
        val canonMajor = canonicalRemoteVer.split(".").firstOrNull()?.toIntOrNull() ?: 0
        // Descartar artefactos heredados de la etapa monolítica (14.x) cuando el cliente usa esquema 1.x
        if (canonMajor in 1..9 && candMajor >= 10) return false
        return true
    }

    suspend fun checkGithubAndroidRelease(): GithubAndroidReleaseInfo? = withContext(Dispatchers.IO) {
        val repo = "cminewarIA/recursos-ui"
        val installedVer = getInstalledClientVersion()
        val ua = "RecursosCockpit-Android/$installedVer"
        var canonicalRemoteVer = ""
        var matchedAssetVer = ""
        var apkUrl = ""
        var assetName = ""
        var sizeBytes = 0L
        var releaseUrl = "https://github.com/$repo/releases"

        // 1. Leer ANDROID_VERSION independiente desde main (referencia canónica del cliente Android)
        val rawVerUrl = "https://raw.githubusercontent.com/$repo/main/ANDROID_VERSION"
        if (isAllowedGithubUrl(rawVerUrl)) {
            try {
                val req = Request.Builder().url(rawVerUrl).header("User-Agent", ua).build()
                client.newCall(req).execute().use { resp ->
                    if (resp.isSuccessful) {
                        val txt = (resp.body?.string() ?: "").trim().removePrefix("v").removePrefix("V")
                        if (Regex("""^\d+\.\d+\.\d+$""").matches(txt)) {
                            canonicalRemoteVer = txt
                        }
                    }
                }
            } catch (_: Exception) {}
        }

        // 2. Consultar GitHub Releases filtrando estrictamente etiquetas nativas de Android (android-v* / native-*)
        val relApiUrl = "https://api.github.com/repos/$repo/releases?per_page=30"
        if (isAllowedGithubUrl(relApiUrl)) {
            try {
                val req = Request.Builder()
                    .url(relApiUrl)
                    .header("User-Agent", ua)
                    .header("Accept", "application/vnd.github+json")
                    .build()
                client.newCall(req).execute().use { resp ->
                    if (resp.isSuccessful) {
                        val body = resp.body?.string() ?: "[]"
                        val arr = org.json.JSONArray(body)
                        for (i in 0 until arr.length()) {
                            val rel = arr.optJSONObject(i) ?: continue
                            if (rel.optBoolean("draft", false)) continue
                            val tagName = rel.optString("tag_name", "").trim()
                            if (!isNativeAndroidReleaseTag(tagName)) continue

                            val htmlUrl = rel.optString("html_url", "").trim()
                            val assets = rel.optJSONArray("assets") ?: continue
                            for (j in 0 until assets.length()) {
                                val a = assets.optJSONObject(j) ?: continue
                                val name = a.optString("name", "").trim()
                                val dlUrl = a.optString("browser_download_url", "").trim()
                                if (!name.lowercase(Locale.ROOT).endsWith(".apk")) continue
                                if (!isAllowedGithubUrl(dlUrl)) continue
                                val mVer = Regex("""(\d+\.\d+\.\d+)""").find(name)?.groupValues?.getOrNull(1)
                                val effCandVer = mVer ?: canonicalRemoteVer
                                if (effCandVer.isNotBlank() && canonicalRemoteVer.isNotBlank() &&
                                    !isCompatibleNativeAndroidVersion(effCandVer, canonicalRemoteVer)
                                ) {
                                    continue
                                }
                                if (apkUrl.isEmpty() || (name.contains("_") && !assetName.contains("_"))) {
                                    apkUrl = dlUrl
                                    assetName = name
                                    sizeBytes = a.optLong("size", 0L)
                                    if (!mVer.isNullOrBlank()) {
                                        matchedAssetVer = mVer
                                    }
                                    if (htmlUrl.isNotEmpty() && isAllowedGithubUrl(htmlUrl)) {
                                        releaseUrl = htmlUrl
                                    }
                                }
                            }
                            if (apkUrl.isNotEmpty()) break
                        }
                    }
                }
            } catch (e: Exception) {
                Log.w("RecursosCockpit", "No se pudo consultar releases Android en GitHub: ${e.message}")
            }
        }

        val effectiveRemoteVer = matchedAssetVer.ifBlank { canonicalRemoteVer }
        if (effectiveRemoteVer.isBlank()) return@withContext null
        val finalApkUrl = apkUrl.ifBlank {
            "https://github.com/$repo/releases/tag/android-v$effectiveRemoteVer"
        }
        val finalAssetName = assetName.ifBlank { "recursos-cockpit_$effectiveRemoteVer.apk" }
        // Comparar exclusivamente la versión instalada del cliente Android frente a la release nativa disponible
        val updateAvailable = apkUrl.isNotBlank() && isRemoteVersionNewer(effectiveRemoteVer, installedVer)
        GithubAndroidReleaseInfo(
            latestVersion = effectiveRemoteVer,
            apkUrl = finalApkUrl,
            assetName = finalAssetName,
            sizeBytes = sizeBytes,
            releaseUrl = releaseUrl,
            updateAvailable = updateAvailable
        )
    }

    suspend fun downloadApkToCache(
        apkUrl: String,
        assetName: String,
        onProgress: (Int) -> Unit = {}
    ): File? = withContext(Dispatchers.IO) {
        if (!isAllowedGithubUrl(apkUrl)) return@withContext null
        val updatesDir = File(context.cacheDir, "updates").apply { mkdirs() }
        val safeName = assetName
            .substringAfterLast('/')
            .replace(Regex("[^A-Za-z0-9._-]"), "_")
            .let { if (it.lowercase(Locale.ROOT).endsWith(".apk")) it else "$it.apk" }
        val outFile = File(updatesDir, safeName)
        val tmpFile = File.createTempFile("apk_", ".part", updatesDir)
        try {
            val dlClient = client.newBuilder()
                .connectTimeout(15, TimeUnit.SECONDS)
                .readTimeout(60, TimeUnit.SECONDS)
                .followRedirects(true)
                .build()
            val req = Request.Builder()
                .url(apkUrl)
                .header("User-Agent", "RecursosCockpit-Android/${BuildConfig.VERSION_NAME}")
                .build()
            dlClient.newCall(req).execute().use { resp ->
                if (!resp.isSuccessful) {
                    tmpFile.delete()
                    return@withContext null
                }
                val finalHost = resp.request.url.host.lowercase(Locale.ROOT)
                if (!resp.request.url.isHttps || finalHost !in allowedGithubHosts) {
                    tmpFile.delete()
                    return@withContext null
                }
                val body = resp.body ?: run {
                    tmpFile.delete()
                    return@withContext null
                }
                val totalLen = body.contentLength()
                var downloaded = 0L
                var lastPct = -1
                val buf = ByteArray(16384)
                val magic = ByteArray(4)
                var magicLen = 0
                FileOutputStream(tmpFile).use { fos ->
                    body.byteStream().use { ins ->
                        while (true) {
                            ensureActive()
                            val read = ins.read(buf)
                            if (read <= 0) break
                            if (magicLen < 4) {
                                val take = minOf(4 - magicLen, read)
                                System.arraycopy(buf, 0, magic, magicLen, take)
                                magicLen += take
                            }
                            fos.write(buf, 0, read)
                            downloaded += read
                            if (totalLen > 0L) {
                                val pct = ((downloaded * 100L) / totalLen).toInt().coerceIn(0, 100)
                                if (pct != lastPct) {
                                    lastPct = pct
                                    onProgress(pct)
                                }
                            }
                        }
                    }
                }
                // Verificar cabecera mágica ZIP/APK (PK\x03\x04)
                val isZip = magicLen == 4 &&
                    magic[0] == 0x50.toByte() &&
                    magic[1] == 0x4B.toByte() &&
                    magic[2] == 0x03.toByte() &&
                    magic[3] == 0x04.toByte()
                if (!isZip || downloaded < 50_000L) {
                    tmpFile.delete()
                    return@withContext null
                }
                updatesDir.listFiles { f -> f.isFile && f.name.endsWith(".apk") && f.name != outFile.name }
                    ?.forEach { old -> try { old.delete() } catch (_: Exception) {} }
                if (outFile.exists()) outFile.delete()
                if (!tmpFile.renameTo(outFile)) {
                    tmpFile.copyTo(outFile, overwrite = true)
                    tmpFile.delete()
                }
                if (lastPct < 100) onProgress(100)
                outFile
            }
        } catch (ce: CancellationException) {
            tmpFile.delete()
            throw ce
        } catch (e: Exception) {
            Log.e("RecursosCockpit", "Error descargando APK en caché: ${e.message}")
            tmpFile.delete()
            null
        }
    }
}
