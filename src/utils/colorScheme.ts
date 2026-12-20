import { useCallback, useEffect, useState } from 'react';
import type { ThemeMode } from '../types/telemetry';

export type ColorSchemePreference = 'system' | 'light' | 'dark';

const STORAGE_KEY = 'recursos_color_scheme';

function readStoredPreference(): ColorSchemePreference {
  if (typeof window === 'undefined') return 'system';
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (raw === 'light' || raw === 'dark' || raw === 'system') return raw;
  } catch {
    // ignore storage errors
  }
  return 'system';
}

function resolveSystemDark(): boolean {
  if (typeof window === 'undefined' || !window.matchMedia) return false;
  return window.matchMedia('(prefers-color-scheme: dark)').matches;
}

function applySchemeToDocument(pref: ColorSchemePreference, resolved: ThemeMode): void {
  if (typeof document === 'undefined') return;
  const root = document.documentElement;
  root.setAttribute('data-theme', resolved);
  root.style.colorScheme = pref === 'system' ? 'light dark' : resolved;
  root.classList.toggle('dark', resolved === 'dark');
}

export function useColorScheme() {
  const [preference, setPreferenceState] = useState<ColorSchemePreference>(() => readStoredPreference());
  const [systemDark, setSystemDark] = useState<boolean>(() => resolveSystemDark());

  const resolved: ThemeMode =
    preference === 'system' ? (systemDark ? 'dark' : 'light') : preference;

  useEffect(() => {
    if (typeof window === 'undefined' || !window.matchMedia) return;
    const mq = window.matchMedia('(prefers-color-scheme: dark)');
    const onChange = (ev: MediaQueryListEvent) => setSystemDark(ev.matches);
    setSystemDark(mq.matches);
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);

  useEffect(() => {
    applySchemeToDocument(preference, resolved);
  }, [preference, resolved]);

  const setPreference = useCallback((next: ColorSchemePreference) => {
    setPreferenceState(next);
    try {
      window.localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // ignore storage errors
    }
  }, []);

  const toggleResolved = useCallback(() => {
    setPreference(resolved === 'dark' ? 'light' : 'dark');
  }, [resolved, setPreference]);

  return {
    preference,
    resolved,
    setPreference,
    toggleResolved,
  };
}
