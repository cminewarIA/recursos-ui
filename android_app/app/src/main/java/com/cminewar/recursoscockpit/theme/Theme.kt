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
    secondary = StatusOkLight,
    onSecondary = Color.White,
    background = OneUiBgLight,
    onBackground = TextPrimaryLight,
    surface = OneUiSurfaceLight,
    onSurface = TextPrimaryLight,
    surfaceVariant = OneUiSurfaceAltLight,
    onSurfaceVariant = TextSecondaryLight,
    outline = OneUiBorderLight,
    error = StatusDangerLight,
    onError = Color.White
)

private val OneUiDarkScheme = darkColorScheme(
    primary = OneUiAccentDark,
    onPrimary = Color(0xFF001B3D),
    secondary = StatusOkDark,
    onSecondary = Color.Black,
    background = OneUiBgDark,
    onBackground = TextPrimaryDark,
    surface = OneUiSurfaceDark,
    onSurface = TextPrimaryDark,
    surfaceVariant = OneUiSurfaceAltDark,
    onSurfaceVariant = TextSecondaryDark,
    outline = OneUiBorderDark,
    error = StatusDangerDark,
    onError = Color.Black
)

private val M3LightScheme = lightColorScheme(
    primary = M3AccentLight,
    onPrimary = Color.White,
    secondary = StatusOkLight,
    onSecondary = Color.White,
    background = M3BgLight,
    onBackground = TextPrimaryLight,
    surface = M3SurfaceLight,
    onSurface = TextPrimaryLight,
    surfaceVariant = M3SurfaceAltLight,
    onSurfaceVariant = TextSecondaryLight,
    outline = M3BorderLight,
    error = StatusDangerLight,
    onError = Color.White
)

private val M3DarkScheme = darkColorScheme(
    primary = M3AccentDark,
    onPrimary = Color(0xFF0C0D10),
    secondary = StatusOkDark,
    onSecondary = Color(0xFF0C0D10),
    background = M3BgDark,
    onBackground = TextPrimaryDark,
    surface = M3SurfaceDark,
    onSurface = TextPrimaryDark,
    surfaceVariant = M3SurfaceAltDark,
    onSurfaceVariant = TextSecondaryDark,
    outline = M3BorderDark,
    error = StatusDangerDark,
    onError = Color(0xFF0C0D10)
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
    val designLanguage = remember(context) { DesignSystemDetector.detect(context) }
    val isDex = remember(context) { DesignSystemDetector.isSamsungDex(context) }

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
