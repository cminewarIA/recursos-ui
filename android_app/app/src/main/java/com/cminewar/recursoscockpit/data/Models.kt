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
    @SerializedName("mac_address") val macAddress: String = ""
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


