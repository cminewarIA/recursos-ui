package com.cminewar.recursoscockpit.theme

import android.app.Activity
import android.os.Build
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.dynamicDarkColorScheme
import androidx.compose.material3.dynamicLightColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.remember
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.unit.dp
import androidx.core.view.WindowCompat
import com.cminewar.recursoscockpit.data.RemoteThemeItem

data class CockpitThemePalette(
    val designLanguage: AndroidDesignLanguage = AndroidDesignLanguage.MATERIAL_3,
    val isSamsungDex: Boolean = false,
    val chartPrimary: Color = M3AccentLight,
    val chartSecondary: Color = Color(0xFF0284C7),
    val chartTertiary: Color = Color(0xFF6E7781),
    val ok: Color = StatusOkLight,
    val warn: Color = StatusWarnLight,
    val danger: Color = StatusDangerLight,
    val border: Color = M3BorderLight,
    val radiusDp: Int = 16,
    val surfaceShape: String = "rounded",
    val isDense: Boolean = false
)

val LocalCockpitPalette = staticCompositionLocalOf { CockpitThemePalette() }

/** Compatibilidad de firma para utilidades que aún leen colores hex. */
fun parseThemeHexColor(raw: String?, fallback: Color): Color {
    val clean = (raw ?: "").trim()
    if (!clean.startsWith("#")) return fallback
    return try {
        val hex = clean.substring(1)
        when (hex.length) {
            6 -> Color((0xFF000000L or hex.toLong(16)).toInt())
            else -> fallback
        }
    } catch (_: Exception) {
        fallback
    }
}

private val OneUiLightScheme = lightColorScheme(
    primary = OneUiAccent,
    onPrimary = Color.White,
    primaryContainer = Color(0xFFD6E8FF),
    onPrimaryContainer = Color(0xFF002B5C),
    secondary = StatusOkLight,
    onSecondary = Color.White,
    secondaryContainer = Color(0xFFD8F0DD),
    onSecondaryContainer = Color(0xFF0E3A18),
    tertiary = StatusWarnLight,
    onTertiary = Color.White,
    background = OneUiBgLight,
    onBackground = TextPrimaryLight,
    surface = OneUiSurfaceLight,
    onSurface = TextPrimaryLight,
    surfaceVariant = OneUiSurfaceAltLight,
    onSurfaceVariant = TextSecondaryLight,
    surfaceContainerLow = Color(0xFFF6F7F9),
    surfaceContainer = OneUiSurfaceAltLight,
    outline = OneUiBorderLight,
    outlineVariant = OneUiBorderLight,
    error = StatusDangerLight,
    onError = Color.White,
    errorContainer = Color(0xFFFCE3E3),
    onErrorContainer = Color(0xFF7A1215)
)

private val OneUiDarkScheme = darkColorScheme(
    primary = OneUiAccentDark,
    onPrimary = Color(0xFF001B3D),
    primaryContainer = Color(0xFF0B3566),
    onPrimaryContainer = Color(0xFFCDE4FF),
    secondary = StatusOkDark,
    onSecondary = Color.Black,
    secondaryContainer = Color(0xFF14351C),
    onSecondaryContainer = Color(0xFFB7F0C4),
    tertiary = StatusWarnDark,
    onTertiary = Color.Black,
    background = OneUiBgDark,
    onBackground = TextPrimaryDark,
    surface = OneUiSurfaceDark,
    onSurface = TextPrimaryDark,
    surfaceVariant = OneUiSurfaceAltDark,
    onSurfaceVariant = TextSecondaryDark,
    surfaceContainerLow = Color(0xFF141416),
    surfaceContainer = OneUiSurfaceAltDark,
    outline = OneUiBorderDark,
    outlineVariant = Color(0xFF2C2C30),
    error = StatusDangerDark,
    onError = Color.Black,
    errorContainer = Color(0xFF4A181A),
    onErrorContainer = Color(0xFFFFDAD9)
)

private val M3LightScheme = lightColorScheme(
    primary = M3AccentLight,
    onPrimary = Color.White,
    primaryContainer = Color(0xFFD8E8FF),
    onPrimaryContainer = Color(0xFF09316B),
    secondary = StatusOkLight,
    onSecondary = Color.White,
    secondaryContainer = Color(0xFFD8F0DD),
    onSecondaryContainer = Color(0xFF0E3A18),
    tertiary = StatusWarnLight,
    onTertiary = Color.White,
    background = M3BgLight,
    onBackground = TextPrimaryLight,
    surface = M3SurfaceLight,
    onSurface = TextPrimaryLight,
    surfaceVariant = M3SurfaceAltLight,
    onSurfaceVariant = TextSecondaryLight,
    surfaceContainerLow = Color(0xFFF3F4F6),
    surfaceContainer = M3SurfaceAltLight,
    outline = M3BorderLight,
    outlineVariant = M3BorderLight,
    error = StatusDangerLight,
    onError = Color.White,
    errorContainer = Color(0xFFFCE3E3),
    onErrorContainer = Color(0xFF7A1215)
)

private val M3DarkScheme = darkColorScheme(
    primary = M3AccentDark,
    onPrimary = Color(0xFF0C0D10),
    primaryContainer = Color(0xFF163253),
    onPrimaryContainer = Color(0xFFCDE4FF),
    secondary = StatusOkDark,
    onSecondary = Color(0xFF0C0D10),
    secondaryContainer = Color(0xFF14351C),
    onSecondaryContainer = Color(0xFFB7F0C4),
    tertiary = StatusWarnDark,
    onTertiary = Color.Black,
    background = M3BgDark,
    onBackground = TextPrimaryDark,
    surface = M3SurfaceDark,
    onSurface = TextPrimaryDark,
    surfaceVariant = M3SurfaceAltDark,
    onSurfaceVariant = TextSecondaryDark,
    surfaceContainerLow = Color(0xFF16181E),
    surfaceContainer = M3SurfaceAltDark,
    outline = M3BorderDark,
    outlineVariant = Color(0xFF282B33),
    error = StatusDangerDark,
    onError = Color(0xFF0C0D10),
    errorContainer = Color(0xFF4A181A),
    onErrorContainer = Color(0xFFFFDAD9)
)

@Composable
fun RecursosCockpitTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    @Suppress("UNUSED_PARAMETER") activeTheme: RemoteThemeItem? = null,
    @Suppress("UNUSED_PARAMETER") interfaceId: String = "native",
    @Suppress("UNUSED_PARAMETER") dynamicColor: Boolean = true,
    content: @Composable () -> Unit
) {
    val context = LocalContext.current
    val configuration = LocalConfiguration.current
    val designLanguage = remember(context, configuration) { DesignSystemDetector.detect(context) }
    val isDex = remember(context, configuration) { DesignSystemDetector.isSamsungDex(context) }

    val colorScheme = when {
        designLanguage == AndroidDesignLanguage.ONE_UI -> {
            if (darkTheme) OneUiDarkScheme else OneUiLightScheme
        }
        Build.VERSION.SDK_INT >= Build.VERSION_CODES.S -> {
            if (darkTheme) dynamicDarkColorScheme(context) else dynamicLightColorScheme(context)
        }
        else -> {
            if (darkTheme) M3DarkScheme else M3LightScheme
        }
    }

    val radiusDp = if (designLanguage == AndroidDesignLanguage.ONE_UI) 24 else 16
    val shapes = Shapes(
        extraSmall = RoundedCornerShape(if (designLanguage == AndroidDesignLanguage.ONE_UI) 10.dp else 6.dp),
        small = RoundedCornerShape(if (designLanguage == AndroidDesignLanguage.ONE_UI) 14.dp else 8.dp),
        medium = RoundedCornerShape(if (designLanguage == AndroidDesignLanguage.ONE_UI) 20.dp else 12.dp),
        large = RoundedCornerShape(radiusDp.dp),
        extraLarge = RoundedCornerShape((radiusDp + 4).dp)
    )

    val palette = CockpitThemePalette(
        designLanguage = designLanguage,
        isSamsungDex = isDex,
        chartPrimary = colorScheme.primary,
        chartSecondary = colorScheme.secondary,
        chartTertiary = colorScheme.onSurfaceVariant,
        ok = if (darkTheme) StatusOkDark else StatusOkLight,
        warn = if (darkTheme) StatusWarnDark else StatusWarnLight,
        danger = if (darkTheme) StatusDangerDark else StatusDangerLight,
        border = colorScheme.outline,
        radiusDp = radiusDp,
        surfaceShape = "rounded",
        isDense = isDex
    )

    val view = LocalView.current
    if (!view.isInEditMode) {
        SideEffect {
            val window = (view.context as? Activity)?.window ?: return@SideEffect
            window.statusBarColor = colorScheme.background.toArgb()
            window.navigationBarColor = colorScheme.surface.toArgb()
            val controller = WindowCompat.getInsetsController(window, view)
            controller.isAppearanceLightStatusBars = !darkTheme
            controller.isAppearanceLightNavigationBars = !darkTheme
        }
    }

    CompositionLocalProvider(LocalCockpitPalette provides palette) {
        MaterialTheme(
            colorScheme = colorScheme,
            shapes = shapes,
            content = content
        )
    }
}
