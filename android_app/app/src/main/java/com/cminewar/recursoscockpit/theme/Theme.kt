package com.cminewar.recursoscockpit.theme

import android.app.Activity
import android.os.Build
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.CutCornerShape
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
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.unit.dp
import androidx.core.view.WindowCompat
import com.cminewar.recursoscockpit.data.FALLBACK_DARK_PALETTE
import com.cminewar.recursoscockpit.data.FALLBACK_LIGHT_PALETTE
import com.cminewar.recursoscockpit.data.RemoteThemeItem

data class CockpitThemePalette(
    val chartPrimary: Color = AlethiaForest,
    val chartSecondary: Color = Color(0xFF0284C7),
    val chartTertiary: Color = Color(0xFF7C3AED),
    val ok: Color = StatusOkLight,
    val warn: Color = StatusWarnLight,
    val danger: Color = StatusDangerLight,
    val border: Color = CockpitBorderLight,
    val surfaceShape: String = "rounded",
    val radiusDp: Int = 16,
    val isDense: Boolean = false
)

val LocalCockpitPalette = staticCompositionLocalOf { CockpitThemePalette() }

fun parseThemeHexColor(raw: String?, fallback: Color): Color {
    val clean = (raw ?: "").trim()
    if (!clean.startsWith("#")) return fallback
    return try {
        val hex = clean.substring(1)
        when (hex.length) {
            3 -> {
                val r = hex[0].digitToInt(16) * 17
                val g = hex[1].digitToInt(16) * 17
                val b = hex[2].digitToInt(16) * 17
                Color(red = r, green = g, blue = b, alpha = 255)
            }
            4 -> {
                val r = hex[0].digitToInt(16) * 17
                val g = hex[1].digitToInt(16) * 17
                val b = hex[2].digitToInt(16) * 17
                val a = hex[3].digitToInt(16) * 17
                Color(red = r, green = g, blue = b, alpha = a)
            }
            6 -> Color((0xFF000000L or hex.toLong(16)).toInt())
            8 -> {
                // CSS hex #RRGGBBAA -> Android ARGB
                val rgba = hex.toLong(16)
                val rgb = (rgba ushr 8) and 0xFFFFFFL
                val alpha = rgba and 0xFFL
                Color(((alpha shl 24) or rgb).toInt())
            }
            else -> fallback
        }
    } catch (_: Exception) {
        fallback
    }
}

private val FallbackLightColorScheme = lightColorScheme(
    primary = AlethiaForest,
    secondary = StatusOkLight,
    tertiary = AlethiaLime,
    background = CockpitBgLight,
    surface = CockpitCardLight,
    surfaceVariant = CockpitCardElevatedLight,
    outline = CockpitBorderLight,
    onPrimary = Color.White,
    onSecondary = Color.White,
    onTertiary = AlethiaObsidian,
    onBackground = TextPrimaryLight,
    onSurface = TextPrimaryLight,
    onSurfaceVariant = TextSecondaryLight
)

private val FallbackDarkColorScheme = darkColorScheme(
    primary = AlethiaLime,
    secondary = StatusOkDark,
    tertiary = AlethiaForest,
    background = CockpitBgDark,
    surface = CockpitCardDark,
    surfaceVariant = CockpitCardElevatedDark,
    outline = CockpitBorderDark,
    onPrimary = AlethiaObsidian,
    onSecondary = AlethiaObsidian,
    onTertiary = TextPrimaryDark,
    onBackground = TextPrimaryDark,
    onSurface = TextPrimaryDark,
    onSurfaceVariant = TextSecondaryDark
)

@Composable
fun RecursosCockpitTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    activeTheme: RemoteThemeItem? = null,
    interfaceId: String = "editorial-dock",
    dynamicColor: Boolean = false,
    content: @Composable () -> Unit
) {
    val context = LocalContext.current
    val effectiveDark = when (activeTheme?.colorModePolicy?.lowercase()) {
        "locked-dark" -> true
        "locked-light" -> false
        else -> darkTheme
    }

    val rawPal = when {
        activeTheme != null -> if (effectiveDark) activeTheme.darkPalette else activeTheme.lightPalette
        effectiveDark -> FALLBACK_DARK_PALETTE
        else -> FALLBACK_LIGHT_PALETTE
    }

    val canvasC = parseThemeHexColor(rawPal.canvas, if (effectiveDark) CockpitBgDark else CockpitBgLight)
    val surfaceC = parseThemeHexColor(rawPal.surface, if (effectiveDark) CockpitCardDark else CockpitCardLight)
    val subtleC = parseThemeHexColor(rawPal.surfaceSubtle, if (effectiveDark) CockpitCardElevatedDark else CockpitCardElevatedLight)
    val borderC = parseThemeHexColor(rawPal.border, if (effectiveDark) CockpitBorderDark else CockpitBorderLight)
    val textPrimaryC = parseThemeHexColor(rawPal.textPrimary, if (effectiveDark) TextPrimaryDark else TextPrimaryLight)
    val textSecondaryC = parseThemeHexColor(rawPal.textSecondary, if (effectiveDark) TextSecondaryDark else TextSecondaryLight)
    val accentC = parseThemeHexColor(rawPal.accent, if (effectiveDark) AlethiaLime else AlethiaForest)
    val accentInkC = parseThemeHexColor(rawPal.accentInk, if (effectiveDark) AlethiaObsidian else Color.White)
    val okC = parseThemeHexColor(rawPal.ok, if (effectiveDark) StatusOkDark else StatusOkLight)
    val warnC = parseThemeHexColor(rawPal.warn, if (effectiveDark) StatusWarnDark else StatusWarnLight)
    val dangerC = parseThemeHexColor(rawPal.danger, if (effectiveDark) StatusDangerDark else StatusDangerLight)
    val chartPrimaryC = parseThemeHexColor(rawPal.chartPrimary, accentC)
    val chartSecondaryC = parseThemeHexColor(rawPal.chartSecondary, if (effectiveDark) Color(0xFF38BDF8) else Color(0xFF0284C7))
    val chartTertiaryC = parseThemeHexColor(rawPal.chartTertiary, if (effectiveDark) Color(0xFFC084FC) else Color(0xFF7C3AED))

    val colorScheme = when {
        dynamicColor && activeTheme == null && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S -> {
            if (effectiveDark) dynamicDarkColorScheme(context) else dynamicLightColorScheme(context)
        }
        activeTheme != null && effectiveDark -> darkColorScheme(
            primary = accentC,
            onPrimary = accentInkC,
            primaryContainer = subtleC,
            onPrimaryContainer = textPrimaryC,
            secondary = chartSecondaryC,
            onSecondary = accentInkC,
            secondaryContainer = subtleC,
            onSecondaryContainer = textPrimaryC,
            tertiary = chartTertiaryC,
            onTertiary = accentInkC,
            background = canvasC,
            onBackground = textPrimaryC,
            surface = surfaceC,
            onSurface = textPrimaryC,
            surfaceVariant = subtleC,
            onSurfaceVariant = textSecondaryC,
            surfaceContainerLowest = canvasC,
            surfaceContainerLow = surfaceC,
            surfaceContainer = surfaceC,
            surfaceContainerHigh = subtleC,
            surfaceContainerHighest = subtleC,
            outline = borderC,
            outlineVariant = borderC,
            error = dangerC,
            onError = Color.White
        )
        activeTheme != null -> lightColorScheme(
            primary = accentC,
            onPrimary = accentInkC,
            primaryContainer = subtleC,
            onPrimaryContainer = textPrimaryC,
            secondary = chartSecondaryC,
            onSecondary = Color.White,
            secondaryContainer = subtleC,
            onSecondaryContainer = textPrimaryC,
            tertiary = chartTertiaryC,
            onTertiary = Color.White,
            background = canvasC,
            onBackground = textPrimaryC,
            surface = surfaceC,
            onSurface = textPrimaryC,
            surfaceVariant = subtleC,
            onSurfaceVariant = textSecondaryC,
            surfaceContainerLowest = surfaceC,
            surfaceContainerLow = surfaceC,
            surfaceContainer = subtleC,
            surfaceContainerHigh = subtleC,
            surfaceContainerHighest = subtleC,
            outline = borderC,
            outlineVariant = borderC,
            error = dangerC,
            onError = Color.White
        )
        effectiveDark -> FallbackDarkColorScheme
        else -> FallbackLightColorScheme
    }

    val radius = rawPal.radiusPx.coerceIn(2, 24)
    val shapeKind = rawPal.surfaceShape.lowercase()
    val shapes = when (shapeKind) {
        "sharp" -> Shapes(
            extraSmall = RoundedCornerShape(2.dp),
            small = RoundedCornerShape(2.dp),
            medium = RoundedCornerShape(3.dp),
            large = RoundedCornerShape(4.dp),
            extraLarge = RoundedCornerShape(6.dp)
        )
        "beveled" -> Shapes(
            extraSmall = CutCornerShape(3.dp),
            small = CutCornerShape(4.dp),
            medium = CutCornerShape(6.dp),
            large = CutCornerShape(8.dp),
            extraLarge = CutCornerShape(10.dp)
        )
        else -> Shapes(
            extraSmall = RoundedCornerShape((radius / 3).coerceAtLeast(4).dp),
            small = RoundedCornerShape((radius / 2).coerceAtLeast(6).dp),
            medium = RoundedCornerShape(radius.dp),
            large = RoundedCornerShape((radius + 4).coerceAtMost(28).dp),
            extraLarge = RoundedCornerShape((radius + 8).coerceAtMost(32).dp)
        )
    }

    val paletteState = CockpitThemePalette(
        chartPrimary = chartPrimaryC,
        chartSecondary = chartSecondaryC,
        chartTertiary = chartTertiaryC,
        ok = okC,
        warn = warnC,
        danger = dangerC,
        border = borderC,
        surfaceShape = shapeKind,
        radiusDp = radius,
        isDense = interfaceId == "kiosk-dense"
    )

    val view = LocalView.current
    if (!view.isInEditMode) {
        SideEffect {
            val window = (view.context as? Activity)?.window
            if (window != null) {
                @Suppress("DEPRECATION")
                window.statusBarColor = colorScheme.surface.toArgb()
                @Suppress("DEPRECATION")
                window.navigationBarColor = colorScheme.surface.toArgb()
                val controller = WindowCompat.getInsetsController(window, view)
                controller.isAppearanceLightStatusBars = !effectiveDark
                controller.isAppearanceLightNavigationBars = !effectiveDark
            }
        }
    }

    CompositionLocalProvider(LocalCockpitPalette provides paletteState) {
        MaterialTheme(
            colorScheme = colorScheme,
            shapes = shapes,
            content = content
        )
    }
}
