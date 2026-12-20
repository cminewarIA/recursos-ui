import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { AnimatePresence, LayoutGroup, motion } from 'motion/react';
import {
  AlertTriangle,
  Battery,
  BookOpen,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Copy,
  Cpu,
  Download,
  ExternalLink,
  GitCommit,
  Globe,
  HardDrive,
  KeyRound,
  Languages,
  Laptop,
  Lock,
  Maximize2,
  Minimize2,
  Minus,
  Moon,
  Palette,
  RefreshCw,
  RotateCcw,
  ScrollText,
  Search,
  Server,
  ShieldCheck,
  Smartphone,
  Sparkles,
  Square,
  Sun,
  Terminal,
  Trash2,
  Tv,
  Usb,
  Wifi,
  X,
} from 'lucide-react';
import { COCKPIT_SPRING, MorphPill, ViewStage } from './MotionPrimitives';
import { ServiceConsoleView } from './ServiceConsoleView';
import { NativeClientLogsView } from './NativeClientLogsView';
import {
  AiSimplifyFaultsResponse,
  AiSystemFaultInsight,
  DexStatusPayload,
  FailedSystemdUnit,
  GithubNativeReleasesPayload,
  MetricsPayload,
  SystemErrorLogEntry,
  SystemErrorsSummary,
  ThemeMode,
  TrustedDevice,
  UbuntuNativeControlPayload,
  VersionInfo,
} from '../types/telemetry';
import { apiFetchJson, detectNativeEnvironment, sendUbuntuWindowAction } from '../utils/api';
import { formatBytes, getDisplayVersionString } from '../utils/formatters';
import { getCanonicalDisplayVersion, getCanonicalVersion, resolveDecoupledNativeVersion } from '../utils/version';
import { useI18n } from '../i18n';
import { resolveThemeLocalizedText, useThemeCatalog } from '../themes';
import { ThemeNavPosition } from '../themes/types';

function getThemeLayoutLabelKey(pos?: ThemeNavPosition): string {
  switch (pos) {
    case 'left-hud':
      return 'themes.layout_left_hud';
    case 'left-sidebar':
      return 'themes.layout_left_sidebar';
    case 'right-rail':
      return 'themes.layout_right_rail';
    case 'top-bar':
      return 'themes.layout_top_bar';
    case 'top-tabs':
      return 'themes.layout_top_tabs';
    case 'corner-dock':
      return 'themes.layout_corner_dock';
    default:
      return 'themes.layout_bottom_dock';
  }
}

type MoreSubTab = 'updates' | 'themes' | 'console' | 'native-logs' | 'devices' | 'manual' | 'dex' | 'ubuntu';

function resolveMoreSubTab(hint?: string): MoreSubTab | undefined {
  if (!hint) return undefined;
  const h = hint.toLowerCase();
  if (['themes', 'temas', 'apariencia', 'appearance', 'matrix'].includes(h)) return 'themes';
  if (['console', 'consola', 'terminal', 'shell', 'stdout'].includes(h)) return 'console';
  if (['native-logs', 'logs-nativos', 'client-logs', 'app-logs', 'logs-apps'].includes(h)) return 'native-logs';
  if (['updates', 'actualizaciones', 'logs', 'sistema', 'version', 'settings', 'ajustes', 'health', 'salud'].includes(h)) return 'updates';
  if (['devices', 'dispositivos', 'nodos', 'security', 'seguridad'].includes(h)) return 'devices';
  if (['manual', 'manual.html', 'readme', 'ayuda', 'docs'].includes(h)) return 'manual';
  if (h === 'dex') return 'dex';
  if (['ubuntu', 'app', 'desktop', 'escritorio', 'nativo', 'native'].includes(h)) return 'ubuntu';
  return undefined;
}

interface MoreViewProps {
  metrics: MetricsPayload | null;
  theme: ThemeMode;
  onChangeTheme: (next: ThemeMode) => void;
  initialSubTab?: string;
  navTick?: number;
  onRefreshMetrics: () => void;
  onVersionChange?: (ver: VersionInfo) => void;
  onNotify: (msg: string, isError?: boolean) => void;
  onSubTabChange?: (sub: string) => void;
}

export const MoreView: React.FC<MoreViewProps> = ({
  metrics,
  theme,
  onChangeTheme,
  initialSubTab,
  navTick,
  onRefreshMetrics,
  onVersionChange,
  onNotify,
  onSubTabChange,
}) => {
  const { locale, supportedLocales, localeNames, otaSource, isSyncingLanguages, setLocale, syncFromGitHub, t } = useI18n();
  const {
    themes: themeCatalog,
    interfaces: interfaceCatalog,
    activeThemeId,
    activeInterfaceId,
    selectTheme,
    selectInterface,
    otaSource: themesOtaSource,
    syncedAt: themesSyncedAt,
    packVersion: themesPackVersion,
    packFile: themesPackFile,
    isModeLocked,
    getThemeBackdropUrl,
    isSyncingThemes,
    syncThemesFromGitHub,
  } = useThemeCatalog();
  const { isUbuntuNative, isAndroidNative } = detectNativeEnvironment();
  const installedAndroidVersion = useMemo(() => {
    if (!isAndroidNative || typeof window === 'undefined') return '';
    const tel = window.__RECURSOS_DEVICE_TELEMETRY__ as { app_version?: string; client_version?: string } | undefined;
    const raw = String(tel?.client_version || tel?.app_version || '').trim().replace(/^v/i, '');
    if (raw) return raw;
    const uaMatch = (navigator.userAgent || '').match(/RecursosCockpit-Android\/([0-9.]+)/i);
    return uaMatch ? uaMatch[1] : '';
  }, [isAndroidNative]);
  const [subTab, setSubTab] = useState<MoreSubTab>(() => resolveMoreSubTab(initialSubTab) || 'updates');

  const handleSelectSubTab = (id: MoreSubTab) => {
    setSubTab(id);
    onSubTabChange?.(id);
  };
  const manualIframeRef = useRef<HTMLIFrameElement | null>(null);
  const [langPickerOpen, setLangPickerOpen] = useState(false);
  const [langSearch, setLangSearch] = useState('');
  const langPickerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!langPickerOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setLangPickerOpen(false);
    };
    const onPointerDown = (e: MouseEvent) => {
      if (langPickerRef.current && !langPickerRef.current.contains(e.target as Node)) {
        setLangPickerOpen(false);
      }
    };
    document.addEventListener('keydown', onKeyDown);
    document.addEventListener('mousedown', onPointerDown);
    return () => {
      document.removeEventListener('keydown', onKeyDown);
      document.removeEventListener('mousedown', onPointerDown);
    };
  }, [langPickerOpen]);

  const filteredLocales = useMemo(() => {
    const q = langSearch.trim().toLowerCase();
    if (!q) return supportedLocales;
    return supportedLocales.filter((loc) => {
      const displayName = (localeNames[loc] || loc).toLowerCase();
      return loc.toLowerCase().includes(q) || displayName.includes(q);
    });
  }, [langSearch, supportedLocales, localeNames]);

  useEffect(() => {
    try {
      manualIframeRef.current?.contentWindow?.postMessage(
        { type: 'RECURSOS_THEME', theme, locale },
        window.location.origin
      );
    } catch {
      // ignore cross-origin frame message errors
    }
  }, [theme, locale]);

  // Updates state
  const [versionInfo, setVersionInfo] = useState<VersionInfo | null>(metrics?.version_info ?? null);
  const [checkingUpdate, setCheckingUpdate] = useState(false);
  const [installingUpdate, setInstallingUpdate] = useState(false);
  const [updateOutput, setUpdateOutput] = useState('');
  const [showTechUpdate, setShowTechUpdate] = useState(() => initialSubTab?.toLowerCase() === 'logs');
  const [sysLogs, setSysLogs] = useState<SystemErrorLogEntry[]>([]);
  const [logsMeta, setLogsMeta] = useState<SystemErrorsSummary | null>(metrics?.system_errors_summary ?? null);
  const [acknowledgingLogs, setAcknowledgingLogs] = useState(false);
  const [simplifyingFaults, setSimplifyingFaults] = useState(false);
  const [aiFaultInsights, setAiFaultInsights] = useState<Record<string, AiSystemFaultInsight>>(
    () => metrics?.system_errors_summary?.ai_fault_insights ?? {}
  );
  const [aiFaultHistory, setAiFaultHistory] = useState<AiSystemFaultInsight[]>(
    () => metrics?.system_errors_summary?.ai_fault_history ?? []
  );
  const [revokingId, setRevokingId] = useState<string | null>(null);
  const [revokingAll, setRevokingAll] = useState(false);
  const pendingTimersRef = useRef<number[]>([]);

  useEffect(() => {
    return () => {
      pendingTimersRef.current.forEach((tid) => window.clearTimeout(tid));
      pendingTimersRef.current = [];
    };
  }, []);

  useEffect(() => {
    const incomingInsights = metrics?.system_errors_summary?.ai_fault_insights;
    if (incomingInsights && Object.keys(incomingInsights).length > 0) {
      setAiFaultInsights((prev) => ({ ...prev, ...incomingInsights }));
    }
    const incomingHist = metrics?.system_errors_summary?.ai_fault_history;
    if (Array.isArray(incomingHist) && incomingHist.length > 0) {
      setAiFaultHistory(incomingHist);
    }
  }, [metrics?.system_errors_summary?.ai_fault_insights, metrics?.system_errors_summary?.ai_fault_history]);

  useEffect(() => {
    const mapped = resolveMoreSubTab(initialSubTab);
    if (mapped) {
      setSubTab(mapped);
      if (initialSubTab?.toLowerCase() === 'logs') {
        setShowTechUpdate(true);
      }
    }
  }, [initialSubTab, navTick]);

  // Devices state
  const [devices, setDevices] = useState<TrustedDevice[]>([]);
  const [deviceFilter, setDeviceFilter] = useState<'all' | 'native' | 'web' | 'lan'>('all');
  const [editingId, setEditingId] = useState<string | null>(null);
  const [aliasDraft, setAliasDraft] = useState('');
  const [issuingMtlsId, setIssuingMtlsId] = useState<string | null>(null);
  const [revokingMtlsId, setRevokingMtlsId] = useState<string | null>(null);
  const [mtlsModal, setMtlsModal] = useState<{
    deviceName: string;
    filename: string;
    importPassword: string;
    fingerprint: string;
    serial: string;
    expiresAt: string;
    p12Base64: string;
  } | null>(null);

  // Ubuntu Native Desktop state (Ubuntu Native only)
  const [ubuntuControl, setUbuntuControl] = useState<UbuntuNativeControlPayload | null>(null);
  const [loadingUbuntuControl, setLoadingUbuntuControl] = useState(false);
  const [ubuntuBusyAction, setUbuntuBusyAction] = useState<string | null>(null);
  const [manualHostInput, setManualHostInput] = useState('');

  const loadUbuntuControl = useCallback(async () => {
    if (!isUbuntuNative) return;
    setLoadingUbuntuControl(true);
    const res = await apiFetchJson<UbuntuNativeControlPayload>('/api/native/ubuntu-control');
    setLoadingUbuntuControl(false);
    if (res.ok && res.data) {
      setUbuntuControl(res.data);
    }
  }, [isUbuntuNative]);

  // DeX USB state (Ubuntu Native only)
  const [dexStatus, setDexStatus] = useState<DexStatusPayload | null>(null);
  const [dexResolution, setDexResolution] = useState('1920x1080');
  const [dexFps, setDexFps] = useState(60);
  const [dexFullscreen, setDexFullscreen] = useState(false);

  // GitHub Native Releases state (Ubuntu .deb & Android .apk decoupled from server version)
  const [githubReleases, setGithubReleases] = useState<GithubNativeReleasesPayload | null>(null);
  const [loadingGithubReleases, setLoadingGithubReleases] = useState(false);
  const [downloadingDeb, setDownloadingDeb] = useState(false);
  const [downloadingApk, setDownloadingApk] = useState(false);
  const [apkSavedPath, setApkSavedPath] = useState('');

  const loadGithubReleases = useCallback(async (force = false) => {
    setLoadingGithubReleases(true);
    const res = await apiFetchJson<GithubNativeReleasesPayload>(
      `/api/native/github-releases${force ? '?refresh=1' : ''}`
    );
    setLoadingGithubReleases(false);
    if (res.ok && res.data) {
      setGithubReleases(res.data);
    }
  }, []);

  const loadVersion = useCallback(async (force = false) => {
    setCheckingUpdate(true);
    const res = await apiFetchJson<VersionInfo>(`/api/version${force ? '?refresh=1' : ''}`);
    setCheckingUpdate(false);
    if (res.ok && res.data) {
      setVersionInfo(res.data);
      onVersionChange?.(res.data);
    }
  }, [onVersionChange]);

  const loadDevices = useCallback(async () => {
    const res = await apiFetchJson<TrustedDevice[]>('/api/auth/devices');
    if (res.ok && Array.isArray(res.data)) setDevices(res.data);
  }, []);

  const loadDex = useCallback(async () => {
    if (!isUbuntuNative) return;
    const res = await apiFetchJson<DexStatusPayload>('/api/dex/status');
    if (res.ok && res.data) setDexStatus(res.data);
  }, [isUbuntuNative]);

  const loadLogs = useCallback(async () => {
    const res = await apiFetchJson<{
      logs?: SystemErrorLogEntry[];
      total_errors?: number;
      log_errors_count?: number;
      failed_units_count?: number;
      failed_units?: Array<FailedSystemdUnit | string>;
      ack_ts?: number | null;
      ack_time_str?: string | null;
      ai_fault_insights?: Record<string, AiSystemFaultInsight>;
      ai_fault_history?: AiSystemFaultInsight[];
    }>('/api/system/logs?limit=30&refresh=1');
    if (res.ok && res.data) {
      if (Array.isArray(res.data.logs)) setSysLogs(res.data.logs);
      if (res.data.ai_fault_insights) {
        setAiFaultInsights((prev) => ({ ...prev, ...res.data!.ai_fault_insights }));
      }
      if (Array.isArray(res.data.ai_fault_history)) {
        setAiFaultHistory(res.data.ai_fault_history);
      }
      setLogsMeta({
        total: res.data.total_errors,
        total_errors: res.data.total_errors,
        log_errors_count: res.data.log_errors_count,
        failed_units_count: res.data.failed_units_count,
        failed_units: res.data.failed_units,
        ack_ts: res.data.ack_ts,
        ack_time_str: res.data.ack_time_str,
        ai_fault_insights: res.data.ai_fault_insights,
        ai_fault_history: res.data.ai_fault_history,
      });
    }
  }, []);

  const handleSimplifyFaultsWithAi = async () => {
    setSimplifyingFaults(true);
    const effSummary = logsMeta || metrics?.system_errors_summary;
    const faults = [
      ...(effSummary?.failed_units ?? []).map((u) =>
        typeof u === 'string'
          ? { unit: u || 'systemd', category: 'service', level: 'CRIT', message: `systemd unit failed: ${u} (failed)` }
          : {
              unit: u.unit || 'systemd',
              category: 'service',
              level: 'CRIT',
              message: `systemd unit failed: ${u.description || u.unit || 'systemd'} (${u.sub || 'failed'})`,
              signature: u.signature,
            }
      ),
      ...sysLogs.map((lg) => ({
        unit: lg.unit || lg.source || 'system',
        category: lg.category || 'system',
        level: lg.level || 'ERR',
        message: lg.message || '',
        signature: lg.signature,
      })),
    ].filter((it) => Boolean(it.message && String(it.message).trim()));
    const res = await apiFetchJson<AiSimplifyFaultsResponse>('/api/system/logs/ai-simplify', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        faults,
        lang: locale,
      }),
    });
    setSimplifyingFaults(false);
    if (res.ok && (res.data?.ok === true || res.data?.status === 'ok')) {
      const insightsObj = res.data.insights ?? res.data.ai_fault_insights;
      if (insightsObj) {
        setAiFaultInsights((prev) => ({ ...prev, ...insightsObj }));
      }
      const histArr = res.data.history ?? res.data.ai_fault_history;
      if (Array.isArray(histArr)) {
        setAiFaultHistory(histArr);
      }
      const itemsList = Object.values(insightsObj || {});
      const cachedCount =
        res.data.cached_count ?? itemsList.filter((it) => Boolean(it?.cached_from_db)).length;
      const freshCount =
        res.data.newly_analyzed_count ?? Math.max(0, itemsList.length - cachedCount);
      onNotify(
        t('more.ai_fault_done_toast', {
          cached: cachedCount,
          fresh: freshCount,
        })
      );
      await loadLogs();
      onRefreshMetrics();
    } else {
      const errMsg =
        res.data?.code === 'MISSING_API_KEY' ||
        res.data?.error_key === 'network.ai_error_missing_key'
          ? t('network.ai_error_missing_key')
          : res.data?.error || res.error || t('more.ack_logs_err');
      onNotify(errMsg, true);
    }
  };

  const handleAckSystemLogs = async () => {
    setAcknowledgingLogs(true);
    const res = await apiFetchJson<{
      success?: boolean;
      message?: string;
      system_errors_summary?: SystemErrorsSummary;
    }>('/api/system/logs/ack', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    setAcknowledgingLogs(false);
    if (res.ok && res.data?.success !== false) {
      if (res.data?.system_errors_summary) {
        setLogsMeta(res.data.system_errors_summary);
      }
      setSysLogs([]);
      onNotify(res.data?.message || t('more.ack_logs_ok'));
      await loadLogs();
      onRefreshMetrics();
    } else {
      onNotify(res.error || t('more.ack_logs_err'), true);
    }
  };

  useEffect(() => {
    const incoming = metrics?.version_info;
    if (!incoming) return;
    setVersionInfo((prev) => {
      if (!prev) return incoming;
      if (prev.ubuntu_native_bridge && !incoming.ubuntu_native_bridge) {
        const nextServerVer = incoming.current_version || prev.server_version;
        if (nextServerVer && nextServerVer !== prev.server_version) {
          return {
            ...prev,
            server_version: nextServerVer,
            server_display_version: incoming.display_version || prev.server_display_version,
          };
        }
        return prev;
      }
      const nextCommits =
        Array.isArray(incoming.recent_commits) && incoming.recent_commits.length > 0
          ? incoming.recent_commits
          : prev.recent_commits;
      return {
        ...prev,
        ...incoming,
        recent_commits: nextCommits,
      };
    });
  }, [metrics?.version_info]);

  useEffect(() => {
    if (subTab === 'updates') {
      void loadVersion(false);
      void loadGithubReleases(false);
      void loadLogs();
    } else if (subTab === 'devices') {
      void loadDevices();
    } else if (subTab === 'dex') {
      void loadDex();
    } else if (subTab === 'ubuntu') {
      void loadUbuntuControl();
    }
  }, [subTab, loadVersion, loadGithubReleases, loadLogs, loadDevices, loadDex, loadUbuntuControl]);

  useEffect(() => {
    if (!isUbuntuNative || subTab !== 'ubuntu') return;
    const onWinState = (ev: Event) => {
      const detail = (ev as CustomEvent<{ is_fullscreen?: boolean; is_maximized?: boolean }>).detail;
      if (detail) {
        setUbuntuControl((prev) => (prev ? { ...prev, window: detail } : prev));
      }
    };
    const onConnChanged = () => {
      void loadUbuntuControl();
    };
    window.addEventListener('recursos-ubuntu-window-state', onWinState);
    window.addEventListener('recursos-ubuntu-state-changed', onConnChanged);
    return () => {
      window.removeEventListener('recursos-ubuntu-window-state', onWinState);
      window.removeEventListener('recursos-ubuntu-state-changed', onConnChanged);
    };
  }, [isUbuntuNative, subTab, loadUbuntuControl]);

  const activeVer = versionInfo || metrics?.version_info;
  const displayVer = getCanonicalDisplayVersion(activeVer);
  const remoteDisplayVer = activeVer?.remote_display_version || getDisplayVersionString(activeVer?.remote_version);
  const ubuntuLocalVer = resolveDecoupledNativeVersion(
    'ubuntu',
    githubReleases?.deb?.local_version,
    githubReleases?.local_ubuntu_version,
    activeVer?.ubuntu_version,
    isUbuntuNative ? activeVer?.app_version : undefined
  );
  const ubuntuGithubVer = resolveDecoupledNativeVersion(
    'ubuntu',
    githubReleases?.deb?.version,
    ubuntuLocalVer
  );
  const androidLocalVer = resolveDecoupledNativeVersion(
    'android',
    installedAndroidVersion,
    githubReleases?.apk?.local_version,
    githubReleases?.local_android_version,
    activeVer?.android_version
  );
  const androidGithubVer = resolveDecoupledNativeVersion(
    'android',
    githubReleases?.apk?.version,
    androidLocalVer
  );
  const prevAutoRunningRef = useRef(false);

  useEffect(() => {
    const running = Boolean(activeVer?.auto_install_in_progress);
    if (prevAutoRunningRef.current && !running) {
      onRefreshMetrics();
      void loadVersion(false);
    }
    prevAutoRunningRef.current = running;

    if (subTab !== 'updates' || !running) return;
    const pollId = window.setInterval(() => {
      if (typeof document !== 'undefined' && document.hidden) return;
      void loadVersion(false);
    }, 2500);
    return () => window.clearInterval(pollId);
  }, [subTab, activeVer?.auto_install_in_progress, loadVersion, onRefreshMetrics]);

  const handleApplyUpdate = async () => {
    setInstallingUpdate(true);
    const res = await apiFetchJson<{
      success?: boolean;
      already_running?: boolean;
      deb_installed?: boolean;
      web_synced?: boolean;
      code_updated?: boolean;
      restarting?: boolean;
      relaunching?: boolean;
      message?: string;
      output?: string;
      version_info?: VersionInfo;
    }>('/api/system/update', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ force: true }),
    });
    // Sincronizar también el diccionario de idiomas y el catálogo de temas directamente desde GitHub
    void syncFromGitHub();
    void syncThemesFromGitHub();
    setInstallingUpdate(false);
    if (res.data?.output) setUpdateOutput(res.data.output);
    if (res.data?.version_info) {
      setVersionInfo(res.data.version_info);
      onVersionChange?.(res.data.version_info);
    }
    if (res.data?.already_running) {
      onNotify(res.data?.message || t('more.auto_in_progress'));
      void loadVersion(false);
      return;
    }
    if (!res.ok || res.data?.success === false || res.data?.deb_installed === false) {
      if (res.data?.output) setShowTechUpdate(true);
    }
    if (res.ok && res.data?.success !== false) {
      onNotify(res.data?.message || t('more.update_checked_ok'));
      onRefreshMetrics();
      if (res.data?.relaunching) {
        onNotify(res.data?.message || t('more.update_restarting'));
      } else if (res.data?.restarting || res.data?.web_synced || res.data?.code_updated) {
        const delayMs = res.data?.restarting ? 2500 : 900;
        const tid = window.setTimeout(() => {
          window.location.reload();
        }, delayMs);
        pendingTimersRef.current.push(tid);
      } else {
        void loadVersion(true);
      }
    } else {
      onNotify(res.error || res.data?.message || t('more.update_failed'), true);
    }
  };

  const handleToggleAutoUpdate = async () => {
    const next = !(activeVer?.auto_install_enabled ?? true);
    const res = await apiFetchJson<{
      auto_install_enabled?: boolean;
      auto_install_in_progress?: boolean;
      status?: string;
      version_info?: VersionInfo;
    }>('/api/system/auto-update', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ enabled: next }),
    });
    if (res.ok) {
      if (res.data?.version_info) {
        setVersionInfo(res.data.version_info);
        onVersionChange?.(res.data.version_info);
      } else {
        const baseVer = versionInfo || activeVer;
        if (baseVer) {
          const updated: VersionInfo = {
            ...baseVer,
            auto_install_enabled: res.data?.auto_install_enabled ?? next,
            auto_install_in_progress: res.data?.auto_install_in_progress ?? baseVer.auto_install_in_progress,
            auto_install_status:
              res.data?.status ||
              (next ? t('more.auto_enabled_status') : t('more.auto_paused_status')),
          };
          setVersionInfo(updated);
          onVersionChange?.(updated);
        }
      }
      onNotify(next ? t('more.auto_on_toast') : t('more.auto_off_toast'));
      if (next) {
        const tid = window.setTimeout(() => {
          void loadVersion(false);
          onRefreshMetrics();
        }, 1200);
        pendingTimersRef.current.push(tid);
      }
    } else {
      onNotify(res.error || t('more.update_failed'), true);
    }
  };

  const handleSaveAlias = async (devId: string) => {
    const res = await apiFetchJson('/api/auth/rename-device', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id: devId, alias: aliasDraft.trim() }),
    });
    if (res.ok) {
      setEditingId(null);
      onNotify(t('more.name_saved'));
      void loadDevices();
    } else {
      onNotify(res.error || t('more.name_err'), true);
    }
  };

  const handleRevokeDevice = async (devId: string) => {
    if (revokingId || revokingAll) return;
    if (typeof window !== 'undefined' && !window.confirm(t('more.disconnect_btn') + '?')) return;
    setRevokingId(devId);
    try {
      const res = await apiFetchJson('/api/auth/revoke', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: devId }),
      });
      if (res.ok) {
        onNotify(t('more.device_revoked'));
        void loadDevices();
      } else {
        onNotify(res.error || t('status.signal_error'), true);
      }
    } finally {
      setRevokingId(null);
    }
  };

  const handleRevokeAllOthers = async () => {
    if (revokingId || revokingAll) return;
    if (typeof window !== 'undefined' && !window.confirm(t('more.revoke_others') + '?')) return;
    setRevokingAll(true);
    try {
      const res = await apiFetchJson<{ revoked_count?: number }>('/api/auth/revoke_all_others', { method: 'POST' });
      if (res.ok) {
        onNotify(t('more.devices_revoked_count', { count: res.data?.revoked_count ?? 0 }));
        void loadDevices();
      } else {
        onNotify(res.error || t('status.signal_error'), true);
      }
    } finally {
      setRevokingAll(false);
    }
  };

  const triggerP12Download = (b64: string, filename: string) => {
    try {
      const binStr = window.atob(b64);
      const bytes = new Uint8Array(binStr.length);
      for (let i = 0; i < binStr.length; i += 1) {
        bytes[i] = binStr.charCodeAt(i);
      }
      const blob = new Blob([bytes], { type: 'application/x-pkcs12' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename || 'recursos-cockpit-client.p12';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      window.setTimeout(() => URL.revokeObjectURL(url), 1500);
    } catch {
      onNotify(t('status.signal_error'), true);
    }
  };

  const handleIssueMtls = async (dev: TrustedDevice) => {
    if (issuingMtlsId) return;
    setIssuingMtlsId(dev.id);
    try {
      const res = await apiFetchJson<{
        ok?: boolean;
        filename?: string;
        import_password?: string;
        fingerprint?: string;
        serial?: string;
        expires_at?: string;
        p12_base64?: string;
        error?: string;
      }>('/api/auth/mtls/issue', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: dev.id }),
      });
      if (res.ok && res.data?.ok && res.data.p12_base64) {
        const fn = res.data.filename || `recursos-cockpit-${dev.id}.p12`;
        const b64 = res.data.p12_base64;
        triggerP12Download(b64, fn);
        setMtlsModal({
          deviceName: dev.name,
          filename: fn,
          importPassword: res.data.import_password || '',
          fingerprint: res.data.fingerprint || '',
          serial: res.data.serial || '',
          expiresAt: res.data.expires_at || '',
          p12Base64: b64,
        });
        onNotify(t('devices.mtls_issued_ok'));
        void loadDevices();
      } else {
        onNotify(res.data?.error || res.error || t('status.signal_error'), true);
      }
    } finally {
      setIssuingMtlsId(null);
    }
  };

  const handleRevokeMtls = async (devId: string) => {
    if (revokingMtlsId) return;
    if (typeof window !== 'undefined' && !window.confirm(t('devices.mtls_revoke_confirm'))) return;
    setRevokingMtlsId(devId);
    try {
      const res = await apiFetchJson('/api/auth/mtls/revoke', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: devId }),
      });
      if (res.ok) {
        onNotify(t('devices.mtls_revoked_ok'));
        void loadDevices();
      } else {
        onNotify(res.error || t('status.signal_error'), true);
      }
    } finally {
      setRevokingMtlsId(null);
    }
  };

  const handleDexAction = async (start: boolean, serial?: string) => {
    const res = await apiFetchJson<{ success?: boolean; session_running?: boolean; error?: string }>(
      start ? '/api/dex/start' : '/api/dex/stop',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ serial: serial || '', resolution: dexResolution, max_fps: dexFps, fullscreen: dexFullscreen }),
      }
    );
    if (res.ok && res.data?.success) {
      onNotify(start ? t('more.dex_started') : t('more.dex_stopped'));
      void loadDex();
    } else {
      onNotify(res.data?.error || res.error || t('more.dex_err'), true);
    }
  };

  const handleUbuntuConnectionAction = async (
    action: 'reconnect' | 'forget' | 'connect_local' | 'set_host'
  ) => {
    const hostClean = manualHostInput.trim();
    if (action === 'set_host' && !hostClean) {
      onNotify(t('more.ubuntu_host_invalid'), true);
      return;
    }
    setUbuntuBusyAction(action);
    const res = await apiFetchJson<{
      ok?: boolean;
      message?: string;
      error?: string;
      control?: UbuntuNativeControlPayload;
    }>('/api/native/connection', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(action === 'set_host' ? { action, host: hostClean } : { action }),
    });
    setUbuntuBusyAction(null);
    if (res.data?.control) {
      setUbuntuControl(res.data.control);
    } else {
      void loadUbuntuControl();
    }
    if (res.ok && res.data?.ok !== false) {
      if (action === 'set_host') setManualHostInput('');
      onNotify(res.data?.message || t('more.ubuntu_reconnected'));
      onRefreshMetrics();
    } else {
      onNotify(res.data?.message || res.data?.error || res.error || t('status.signal_error'), true);
    }
  };

  const handleUbuntuLocalNodeAction = async () => {
    setUbuntuBusyAction('local_node');
    const res = await apiFetchJson<{
      ok?: boolean;
      message?: string;
      error?: string;
      control?: UbuntuNativeControlPayload;
    }>('/api/native/local-node', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action: 'install_or_start' }),
    });
    setUbuntuBusyAction(null);
    if (res.data?.control) {
      setUbuntuControl(res.data.control);
    } else {
      void loadUbuntuControl();
    }
    if (res.ok && res.data?.ok !== false) {
      onNotify(res.data?.message || t('more.ubuntu_local_active_badge'));
      onRefreshMetrics();
    } else {
      onNotify(res.data?.message || res.data?.error || res.error || t('status.action_error'), true);
    }
  };

  const triggerDirectDownload = (url: string, fallbackHref: string) => {
    const clean = String(url || '').trim();
    const safeUrl = clean.startsWith('https://') ? clean : fallbackHref;
    const anchor = document.createElement('a');
    anchor.href = safeUrl;
    anchor.rel = 'noopener noreferrer';
    anchor.setAttribute('download', '');
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
  };

  const handleDownloadGithubDeb = async () => {
    const ubuntuNativeBridge = isUbuntuNative || Boolean(githubReleases?.is_ubuntu_native);
    if (ubuntuNativeBridge) {
      setDownloadingDeb(true);
      const res = await apiFetchJson<{ ok?: boolean; message?: string; error?: string; relaunching?: boolean }>(
        '/api/native/download-deb',
        { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' }
      );
      setDownloadingDeb(false);
      if (res.ok && res.data?.ok !== false) {
        onNotify(res.data?.message || t('updates.native_deb_installed_toast'));
        void loadGithubReleases(true);
      } else {
        onNotify(res.data?.error || res.data?.message || res.error || t('updates.native_deb_error_toast'), true);
      }
      return;
    }
    triggerDirectDownload(githubReleases?.deb?.download_url || '', '/download/recursos-cockpit.deb');
  };

  const handleDownloadGithubApk = async () => {
    const ubuntuNativeBridge = isUbuntuNative || Boolean(githubReleases?.is_ubuntu_native);
    if (ubuntuNativeBridge) {
      setDownloadingApk(true);
      setApkSavedPath('');
      const res = await apiFetchJson<{
        ok?: boolean;
        message?: string;
        saved_path?: string;
        downloads_dir?: string;
        error?: string;
      }>('/api/native/download-apk', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: '{}',
      });
      setDownloadingApk(false);
      if (res.ok && res.data?.ok !== false) {
        const saved = res.data?.saved_path || res.data?.downloads_dir || '';
        setApkSavedPath(saved);
        onNotify(res.data?.message || t('updates.native_apk_saved_toast', { path: saved }));
      } else {
        onNotify(res.data?.error || res.data?.message || res.error || t('updates.native_apk_error_toast'), true);
      }
      return;
    }
    triggerDirectDownload(githubReleases?.apk?.download_url || '', '/download/recursos-cockpit.apk');
  };

  return (
    <div className="space-y-[clamp(0.85rem,1.8dvh,1.25rem)]">
      {/* Sub-navigation auto-wrapping fluid bar (zero clipped tabs) */}
      <LayoutGroup id="more-subtabs">
        <div className="cockpit-segmented cockpit-subtabs-bar">
          {[
            { id: 'updates' as const, label: t('more.subtabs.updates'), icon: <GitCommit className="h-4 w-4" /> },
            { id: 'themes' as const, label: t('more.subtabs.themes'), icon: <Palette className="h-4 w-4" /> },
            { id: 'console' as const, label: t('more.subtabs.console'), icon: <Terminal className="h-4 w-4" /> },
            { id: 'native-logs' as const, label: t('more.subtabs.native_logs'), icon: <ScrollText className="h-4 w-4" /> },
            { id: 'devices' as const, label: t('more.subtabs.devices'), icon: <ShieldCheck className="h-4 w-4" /> },
            { id: 'manual' as const, label: t('more.subtabs.manual'), icon: <BookOpen className="h-4 w-4" /> },
            ...(isUbuntuNative
              ? [
                  { id: 'ubuntu' as const, label: t('more.subtabs.ubuntu'), icon: <Laptop className="h-4 w-4" /> },
                  { id: 'dex' as const, label: t('more.subtabs.dex'), icon: <Usb className="h-4 w-4" /> },
                ]
              : []),
          ].map((tab) => {
            const active = subTab === tab.id;
            return (
              <motion.button
                key={tab.id}
                type="button"
                onClick={() => handleSelectSubTab(tab.id)}
                className={`cockpit-subtab-btn relative inline-flex items-center justify-center rounded-xl font-semibold transition-colors ${
                  active
                    ? 'text-sky-700 dark:text-sky-300'
                    : 'text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white'
                }`}
              >
                {active && <MorphPill layoutId="more-subtab-pill" className="rounded-xl" />}
                <span className="relative z-10 inline-flex items-center gap-[clamp(0.3rem,0.5vw,0.5rem)]">
                  {tab.icon}
                  <span>{tab.label}</span>
                </span>
              </motion.button>
            );
          })}
        </div>
      </LayoutGroup>

      <ViewStage tabKey={subTab}>
      {/* 1. Actualizaciones y aspecto (Selector de Tema Claro/Oscuro e Idioma integrado aquí) */}
      {subTab === 'updates' && (
        <div className="space-y-4">
          {/* Theme & Spreadsheet Dictionary Switcher */}
          <section className="cockpit-bento p-5">
            <div className="flex flex-col gap-4 pb-4 border-b border-slate-200/70 dark:border-slate-800 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h2 className="font-display text-base font-semibold text-slate-900 dark:text-white">
                  {t('more.appearance_title')}
                </h2>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  {t('more.appearance_desc')}
                </p>
              </div>
              <LayoutGroup id="theme-switcher">
                <div
                  className={`cockpit-subtile inline-flex items-center gap-1 p-1 shrink-0 ${
                    isModeLocked ? 'opacity-65' : ''
                  }`}
                  title={isModeLocked ? t('themes.locked_atmosphere_hint') : undefined}
                >
                  {(['light', 'dark'] as const).map((mode) => {
                    const active = theme === mode;
                    return (
                      <button
                        key={mode}
                        type="button"
                        disabled={isModeLocked}
                        onClick={() => onChangeTheme(mode)}
                        className={`relative inline-flex min-h-[40px] items-center gap-2 rounded-lg px-4 text-xs font-semibold transition-colors ${
                          isModeLocked ? 'cursor-not-allowed' : 'cursor-pointer'
                        } ${
                          active
                            ? 'text-sky-700 dark:text-sky-300'
                            : 'text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white'
                        }`}
                      >
                        {active && <MorphPill layoutId="theme-switcher-pill" className="rounded-lg" />}
                        <span className="relative z-10 inline-flex items-center gap-2">
                          {isModeLocked && active ? (
                            <Lock className="h-3.5 w-3.5 opacity-80" />
                          ) : mode === 'light' ? (
                            <Sun className="h-4 w-4" />
                          ) : (
                            <Moon className="h-4 w-4" />
                          )}
                          <span>{mode === 'light' ? t('more.theme_light') : t('more.theme_dark')}</span>
                        </span>
                      </button>
                    );
                  })}
                </div>
              </LayoutGroup>
            </div>

            <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <h3 className="inline-flex items-center gap-1.5 font-display text-sm font-semibold text-slate-900 dark:text-white">
                    <Languages className="h-4 w-4 text-sky-600 dark:text-sky-400" />
                    <span>{t('more.language_label')}</span>
                  </h3>
                  <span className="cockpit-pill-cyan rounded-full px-2.5 py-0.5 font-mono text-[11px] font-semibold">
                    {t('more.language_columns_count', { count: supportedLocales.length })}
                  </span>
                  <span className="cockpit-pill-emerald rounded-full px-2 py-0.5 font-mono text-[10px] font-semibold">
                    {otaSource === 'github' ? t('more.language_ota_github') : t('more.language_ota_local')}
                  </span>
                </div>
                <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                  {t('more.language_desc')}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2 shrink-0">
                <button
                  type="button"
                  data-testid="sync-languages-btn"
                  disabled={isSyncingLanguages}
                  onClick={async () => {
                    const res = await syncFromGitHub();
                    if (res.ok) {
                      onNotify(t('more.language_synced', { count: res.localesCount }));
                    } else {
                      onNotify(t('more.language_sync_error'), true);
                    }
                  }}
                  className="cockpit-subtile inline-flex min-h-[38px] items-center gap-1.5 px-3 text-xs font-semibold text-slate-700 hover:text-sky-700 disabled:opacity-60 dark:text-slate-200 dark:hover:text-sky-300 transition-colors"
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${isSyncingLanguages ? 'animate-spin' : ''}`} />
                  <span>{isSyncingLanguages ? t('more.language_syncing') : t('more.language_sync_btn')}</span>
                </button>
                <div ref={langPickerRef} className="relative w-full sm:w-auto">
                  <button
                    type="button"
                    data-testid="language-picker-btn"
                    aria-haspopup="listbox"
                    aria-expanded={langPickerOpen}
                    aria-label={t('more.language_select_aria')}
                    onClick={() => {
                      setLangPickerOpen((o) => !o);
                      setLangSearch('');
                    }}
                    className="cockpit-subtile inline-flex min-h-[40px] w-full sm:w-auto sm:min-w-[200px] items-center justify-between gap-2.5 px-3.5 py-2 text-xs font-semibold text-slate-800 transition-colors hover:border-sky-400/70 dark:text-slate-100"
                  >
                    <span className="inline-flex items-center gap-2 min-w-0">
                      <span className="cockpit-pill-cyan rounded-md px-1.5 py-0.5 font-mono text-[10px] font-bold uppercase">
                        {locale}
                      </span>
                      <span className="truncate">{localeNames[locale] || locale.toUpperCase()}</span>
                    </span>
                    <ChevronDown className={`h-4 w-4 shrink-0 text-slate-400 transition-transform ${langPickerOpen ? 'rotate-180' : ''}`} />
                  </button>

                  <AnimatePresence>
                    {langPickerOpen && (
                      <motion.div
                        data-cockpit-scroll-contain="true"
                        initial={{ opacity: 0, y: 6, scale: 0.98 }}
                        animate={{ opacity: 1, y: 0, scale: 1 }}
                        exit={{ opacity: 0, y: 4, scale: 0.98 }}
                        transition={COCKPIT_SPRING}
                        className="cockpit-bento absolute left-0 right-0 sm:left-auto sm:right-0 z-40 mt-2 sm:w-[clamp(240px,26vw,340px)] overflow-hidden p-2.5 shadow-2xl"
                      >
                        <div className="relative">
                          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                          <input
                            type="search"
                            data-testid="language-search-input"
                            value={langSearch}
                            onChange={(e) => setLangSearch(e.target.value)}
                            placeholder={t('more.language_search_placeholder')}
                            autoFocus
                            className="cockpit-subtile min-h-[36px] w-full pl-8 pr-3 text-xs text-slate-900 outline-none focus:border-sky-500 dark:text-white"
                          />
                        </div>
                        <div
                          role="listbox"
                          aria-label={t('more.language_label')}
                          data-cockpit-scroll-contain="true"
                          className="cockpit-scroll-panel mt-2 space-y-1 overflow-y-auto overscroll-contain pr-0.5"
                        >
                          {filteredLocales.length === 0 ? (
                            <p className="py-5 text-center text-xs text-slate-500 dark:text-slate-400">
                              {t('more.language_no_results', { query: langSearch })}
                            </p>
                          ) : (
                            filteredLocales.map((loc) => {
                              const active = locale === loc;
                              return (
                                <button
                                  key={loc}
                                  type="button"
                                  role="option"
                                  aria-selected={active}
                                  data-lang-option={loc}
                                  onClick={() => {
                                    setLocale(loc);
                                    setLangPickerOpen(false);
                                    setLangSearch('');
                                  }}
                                  className={`flex min-h-[38px] w-full items-center justify-between gap-2 rounded-xl px-2.5 py-1.5 text-left text-xs transition-colors ${
                                    active
                                      ? 'cockpit-pill-cyan font-semibold'
                                      : 'text-slate-700 hover:bg-slate-100/80 dark:text-slate-200 dark:hover:bg-slate-800/70'
                                  }`}
                                >
                                  <span className="flex items-center gap-2 min-w-0">
                                    <span className="cockpit-subtile inline-flex w-8 shrink-0 items-center justify-center rounded-md py-0.5 font-mono text-[10px] font-bold uppercase text-slate-600 dark:text-slate-300">
                                      {loc}
                                    </span>
                                    <span className="truncate">{localeNames[loc] || loc.toUpperCase()}</span>
                                  </span>
                                  {active && <Check className="h-3.5 w-3.5 shrink-0 text-sky-600 dark:text-sky-400" />}
                                </button>
                              );
                            })
                          )}
                        </div>
                      </motion.div>
                    )}
                  </AnimatePresence>
                </div>
              </div>
            </div>
          </section>

          {/* Unified App / Server / GitHub Updater */}
          <section className="cockpit-bento p-5">
            <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="font-display text-lg font-semibold text-slate-900 dark:text-white">
                    {isUbuntuNative ? t('more.updates_native') : t('more.updates_github')}
                  </h2>
                  <span className="cockpit-pill-cyan rounded-full px-2.5 py-0.5 font-mono text-xs font-semibold">
                    v{displayVer}
                  </span>
                  {activeVer?.auto_install_in_progress && (
                    <span className="cockpit-pill-emerald inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-semibold">
                      <RefreshCw className="h-3 w-3 animate-spin" />
                      <span>{t('more.auto_in_progress')}</span>
                    </span>
                  )}
                </div>
                <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                  {activeVer?.update_summary
                    ? activeVer.update_summary
                    : activeVer?.update_available
                      ? t('more.new_version_available', { ver: remoteDisplayVer })
                      : activeVer?.ahead_of_remote
                        ? t('more.ahead_of_repo')
                        : t('more.up_to_date')}
                </p>
                <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                  {activeVer?.auto_install_status ||
                    (activeVer?.auto_install_enabled === false
                      ? t('more.auto_paused_status')
                      : t('more.auto_enabled_status'))}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2 lg:shrink-0">
                <button
                  type="button"
                  onClick={handleToggleAutoUpdate}
                  className={`min-h-[44px] rounded-xl px-3.5 py-2 text-xs font-semibold transition-colors ${
                    activeVer?.auto_install_enabled
                      ? 'cockpit-pill-emerald'
                      : 'cockpit-subtile text-slate-700 dark:text-slate-300'
                  }`}
                >
                  {activeVer?.auto_install_enabled ? t('more.auto_on') : t('more.auto_off')}
                </button>
                <button
                  type="button"
                  disabled={checkingUpdate}
                  onClick={() => loadVersion(true)}
                  className="cockpit-subtile inline-flex min-h-[44px] items-center gap-1.5 px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800"
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${checkingUpdate ? 'animate-spin' : ''}`} />
                  <span>{t('more.check_btn')}</span>
                </button>
                <button
                  type="button"
                  disabled={installingUpdate || Boolean(activeVer?.auto_install_in_progress)}
                  onClick={handleApplyUpdate}
                  className={`inline-flex min-h-[44px] items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-semibold transition-all disabled:opacity-50 ${
                    activeVer?.effective_update_available || activeVer?.update_available
                      ? 'cockpit-btn-accent'
                      : 'cockpit-subtile text-slate-800 hover:bg-slate-100 dark:text-white dark:hover:bg-slate-800'
                  }`}
                >
                  <Download className="h-3.5 w-3.5" />
                  <span>
                    {installingUpdate || activeVer?.auto_install_in_progress
                      ? t('more.updating_btn')
                      : activeVer?.update_action_label || t('more.update_now_btn')}
                  </span>
                </button>
              </div>
            </div>

            {(activeVer || githubReleases) && (
              <div className="mt-4 grid grid-cols-[repeat(auto-fit,minmax(min(100%,155px),1fr))] gap-2.5">
                <div
                  className={`min-w-0 rounded-xl px-3 py-2.5 ${
                    activeVer?.server_needs_update
                      ? 'cockpit-pill-cyan'
                      : 'cockpit-subtile'
                  }`}
                >
                  <p className="truncate text-[10px] font-medium uppercase tracking-wider opacity-75">
                    {t('more.local_web_card')}
                  </p>
                  <p className="mt-0.5 truncate font-mono text-xs font-semibold tabular-nums">
                    {activeVer?.server_reachable === false
                      ? t('more.no_connection')
                      : `v${getDisplayVersionString(
                          activeVer?.server_version || activeVer?.current_version || displayVer,
                          activeVer?.server_display_version
                        )}`}
                    {activeVer?.server_needs_update && (
                      <span className="ml-1.5 text-[10px] font-medium text-sky-600 dark:text-sky-300">
                        {t('more.updatable')}
                      </span>
                    )}
                  </p>
                </div>
                <div
                  className={`min-w-0 rounded-xl px-3 py-2.5 ${
                    activeVer?.github_above_app || activeVer?.github_above_server
                      ? 'cockpit-pill-emerald'
                      : 'cockpit-subtile'
                  }`}
                >
                  <p className="truncate text-[10px] font-medium uppercase tracking-wider opacity-75">
                    {t('more.github_official_card')}
                  </p>
                  <p className="mt-0.5 truncate font-mono text-xs font-semibold tabular-nums">
                    {remoteDisplayVer && remoteDisplayVer !== '0.0.0' ? `v${remoteDisplayVer}` : t('more.no_access')}
                  </p>
                </div>
                <div
                  className={`min-w-0 rounded-xl px-3 py-2.5 ${
                    githubReleases?.deb?.update_available
                      ? 'cockpit-pill-cyan'
                      : 'cockpit-subtile'
                  }`}
                >
                  <p className="truncate text-[10px] font-medium uppercase tracking-wider opacity-75">
                    {t('more.app_ubuntu_card')}
                  </p>
                  <p className="mt-0.5 truncate font-mono text-xs font-semibold tabular-nums">
                    v{ubuntuLocalVer}
                    {githubReleases?.deb?.update_available ? (
                      <span className="ml-1.5 text-[10px] font-medium text-sky-600 dark:text-sky-300">
                        → v{ubuntuGithubVer}
                      </span>
                    ) : activeVer?.app_above_github ? (
                      <span className="ml-1.5 text-[10px] font-medium text-emerald-600 dark:text-emerald-400">
                        {t('more.above_github')}
                      </span>
                    ) : null}
                  </p>
                </div>
                <div
                  className={`min-w-0 rounded-xl px-3 py-2.5 ${
                    githubReleases?.apk?.update_available
                      ? 'cockpit-pill-emerald'
                      : 'cockpit-subtile'
                  }`}
                >
                  <p className="truncate text-[10px] font-medium uppercase tracking-wider opacity-75">
                    {t('more.app_android_card')}
                  </p>
                  <p className="mt-0.5 truncate font-mono text-xs font-semibold tabular-nums">
                    v{androidLocalVer}
                    {githubReleases?.apk?.update_available && (
                      <span className="ml-1.5 text-[10px] font-medium text-emerald-600 dark:text-emerald-400">
                        → v{androidGithubVer}
                      </span>
                    )}
                  </p>
                </div>
              </div>
            )}

            {activeVer?.recent_commits && activeVer.recent_commits.length > 0 && (
              <div className="mt-5 border-t border-slate-200/70 pt-4 dark:border-slate-800">
                <p className="mb-2.5 text-xs font-semibold text-slate-700 dark:text-slate-300">
                  {t('more.latest_changes')}
                </p>
                <div className="space-y-2">
                  {activeVer.recent_commits.slice(0, 5).map((c, idx) => (
                    <div
                      key={`${c.sha || idx}`}
                      className="flex flex-wrap items-baseline justify-between gap-2 text-xs"
                    >
                      <span className="text-slate-800 dark:text-slate-200">{c.message || t('more.update_fallback')}</span>
                      <span className="font-mono text-[11px] text-slate-400">
                        {c.short_sha || c.sha?.slice(0, 7) || ''} {c.date ? `· ${c.date}` : ''}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <button
              type="button"
              onClick={() => setShowTechUpdate((v) => !v)}
              className="mt-4 inline-flex min-h-[40px] items-center gap-1.5 text-xs font-semibold text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
            >
              {showTechUpdate ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
              <span>{t('equipment.technical_details')}</span>
            </button>

            {showTechUpdate && (
              <div className="mt-3 space-y-3 border-t border-slate-200/70 pt-3 text-xs font-mono text-slate-600 dark:border-slate-800 dark:text-slate-300">
                <div>
                  {t('more.internal_version_row', {
                    version: activeVer?.current_version || activeVer?.version || getCanonicalVersion(),
                    local: activeVer?.local_commit || activeVer?.local_hash || 'local',
                    remote: activeVer?.remote_commit || activeVer?.remote_hash || '--',
                  })}
                </div>
                {updateOutput && (
                  <pre
                    data-cockpit-scroll-contain="true"
                    className="cockpit-subtile cockpit-scroll-panel overflow-y-auto overscroll-contain whitespace-pre-wrap p-3 text-[11px]"
                  >
                    {updateOutput}
                  </pre>
                )}
                {sysLogs.length > 0 && (
                  <div
                    data-cockpit-scroll-contain="true"
                    className="cockpit-subtile cockpit-scroll-panel overflow-y-auto overscroll-contain p-3 text-[11px]"
                  >
                    <p className="mb-1 font-semibold">{t('more.system_warnings_title')}</p>
                    {sysLogs.slice(0, 12).map((log, idx) => (
                      <div key={idx} className="truncate">
                        [{log.timestamp || log.time_str || '--'}] {log.unit || log.source || log.category}: {log.message}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </section>

          {/* Panel dedicado de Salud y Avisos del Sistema + Simplificador IA con persistencia en recursos_history.db */}
          {(() => {
            const effSummary = logsMeta || metrics?.system_errors_summary;
            const failedUnitsList = effSummary?.failed_units ?? [];
            const failedCount = Number(effSummary?.failed_units_count ?? failedUnitsList.length ?? 0);
            const activeTotal = Number(effSummary?.total_errors ?? effSummary?.total ?? (sysLogs.length + failedCount));
            const ackTimeStr = effSummary?.ack_time_str;
            const isHealthy = activeTotal === 0 && failedCount === 0 && sysLogs.length === 0;
            const mergedInsights: Record<string, AiSystemFaultInsight> = {
              ...(effSummary?.ai_fault_insights ?? {}),
              ...aiFaultInsights,
            };
            const mergedHistory: AiSystemFaultInsight[] =
              aiFaultHistory.length > 0
                ? aiFaultHistory
                : effSummary?.ai_fault_history ?? Object.values(mergedInsights);

            const renderDangerBadge = (level?: string) => {
              const norm = String(level || 'medium').toLowerCase();
              if (norm === 'critical') {
                return (
                  <span className="cockpit-pill-rose rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide">
                    {t('more.ai_fault_danger_critical')}
                  </span>
                );
              }
              if (norm === 'high') {
                return (
                  <span className="cockpit-pill-amber rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide">
                    {t('more.ai_fault_danger_high')}
                  </span>
                );
              }
              if (norm === 'low') {
                return (
                  <span className="cockpit-pill-emerald rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide">
                    {t('more.ai_fault_danger_low')}
                  </span>
                );
              }
              return (
                <span className="cockpit-pill-cyan rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide">
                  {t('more.ai_fault_danger_medium')}
                </span>
              );
            };

            return (
              <section className="cockpit-bento overflow-hidden p-5" data-testid="system-health-panel">
                <div className="flex flex-col gap-3 xl:flex-row xl:items-center xl:justify-between">
                  <div className="flex min-w-0 items-start gap-3">
                    <span
                      className={`inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${
                        isHealthy ? 'cockpit-pill-emerald' : 'cockpit-pill-amber'
                      }`}
                    >
                      {isHealthy ? <CheckCircle2 className="h-5 w-5" /> : <AlertTriangle className="h-5 w-5" />}
                    </span>
                    <div className="min-w-0">
                      <h2 className="font-display text-base font-semibold text-slate-900 dark:text-white">
                        {t('more.system_health_title')}
                      </h2>
                      <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                        {isHealthy
                          ? t('more.system_health_clean')
                          : t('more.system_health_issues', { count: Math.max(activeTotal, sysLogs.length + failedCount) })}
                        {ackTimeStr ? ` · ${t('more.ack_logs_since', { time: ackTimeStr })}` : ''}
                      </p>
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-2 min-w-0">
                    {(sysLogs.length > 0 || failedUnitsList.length > 0) && (
                      <button
                        type="button"
                        data-testid="ai-simplify-faults-btn"
                        disabled={simplifyingFaults}
                        onClick={() => void handleSimplifyFaultsWithAi()}
                        className="cockpit-pill-violet inline-flex min-h-[40px] items-center gap-1.5 rounded-xl px-3.5 py-1.5 text-xs font-semibold transition-opacity hover:opacity-90 disabled:opacity-50"
                      >
                        <Sparkles className={`h-3.5 w-3.5 ${simplifyingFaults ? 'animate-spin' : ''}`} />
                        <span>
                          {simplifyingFaults ? t('more.ai_fault_simplifying') : t('more.ai_fault_simplify_btn')}
                        </span>
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => void loadLogs()}
                      className="cockpit-subtile inline-flex min-h-[40px] items-center gap-1.5 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800"
                    >
                      <RefreshCw className="h-3.5 w-3.5" />
                      <span>{t('network.refresh')}</span>
                    </button>
                    {(sysLogs.length > 0 || activeTotal > failedCount) && (
                      <button
                        type="button"
                        disabled={acknowledgingLogs}
                        onClick={() => void handleAckSystemLogs()}
                        className="cockpit-btn-accent inline-flex min-h-[40px] items-center gap-1.5 rounded-xl px-3.5 py-1.5 text-xs font-semibold disabled:opacity-50"
                      >
                        <Check className="h-3.5 w-3.5" />
                        <span>{acknowledgingLogs ? t('more.acking_logs_btn') : t('more.ack_logs_btn')}</span>
                      </button>
                    )}
                  </div>
                </div>

                {failedUnitsList.length > 0 && (
                  <div className="cockpit-pill-amber mt-4 rounded-xl p-3 space-y-2">
                    <p className="text-xs font-semibold">
                      {t('more.failed_units_label', { count: failedUnitsList.length })}
                    </p>
                    <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                      {failedUnitsList.map((u, idx) => {
                        const unitObj = typeof u === 'string' ? { unit: u } : u;
                        const label = unitObj.unit;
                        const sig = unitObj.signature || '';
                        const insight = unitObj.ai_insight || (sig ? mergedInsights[sig] : undefined);
                        return (
                          <div
                            key={`${label}-${idx}`}
                            className="cockpit-subtile rounded-xl p-3 text-xs text-slate-800 dark:text-slate-100"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-mono text-[11px] font-bold text-amber-900 dark:text-amber-200">
                                {label}
                              </span>
                              {insight && renderDangerBadge(insight.danger_level)}
                            </div>
                            {insight ? (
                              <div className="mt-1.5 space-y-1.5">
                                <p className="font-semibold text-slate-900 dark:text-white">{insight.title}</p>
                                <p className="text-[11px] text-slate-600 dark:text-slate-300">{insight.summary}</p>
                                {insight.solution && (
                                  <div className="rounded-lg border border-emerald-500/25 bg-emerald-500/[0.07] px-2.5 py-1.5 text-[11px] text-emerald-950 dark:text-emerald-200">
                                    <span className="font-semibold">{t('more.ai_fault_solution_label')}: </span>
                                    <span>{insight.solution}</span>
                                  </div>
                                )}
                              </div>
                            ) : (
                              unitObj.description && (
                                <p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">
                                  {unitObj.description}
                                </p>
                              )
                            )}
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}

                {sysLogs.length > 0 ? (
                  <div
                    data-cockpit-scroll-contain="true"
                    className="cockpit-scroll-panel mt-4 space-y-2 overflow-y-auto overscroll-contain pr-1 text-xs"
                  >
                    {sysLogs.slice(0, 20).map((log, idx) => {
                      const sig = log.signature || '';
                      const insight = log.ai_insight || (sig ? mergedInsights[sig] : undefined);
                      return (
                        <div key={log.id || `${log.ts || idx}`} className="cockpit-subtile overflow-hidden p-3 space-y-1.5">
                          {insight ? (
                            <>
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <div className="flex flex-wrap items-center gap-2 min-w-0">
                                  <Sparkles className="h-3.5 w-3.5 shrink-0 text-violet-500" />
                                  <span className="font-semibold text-slate-900 dark:text-white">
                                    {insight.title}
                                  </span>
                                  {renderDangerBadge(insight.danger_level)}
                                  <span className="cockpit-pill-cyan rounded-full px-2 py-0.5 font-mono text-[10px] font-semibold">
                                    {t('more.ai_fault_cached_badge')}
                                  </span>
                                  {(insight.occurrence_count ?? 1) > 1 && (
                                    <span className="font-mono text-[10px] text-slate-500 dark:text-slate-400 tabular-nums">
                                      {t('more.ai_fault_occurrences', { count: insight.occurrence_count ?? 1 })}
                                    </span>
                                  )}
                                </div>
                                <span className="font-mono text-[10.5px] text-slate-400 dark:text-slate-500 tabular-nums">
                                  [{log.time_str || '--'}] · {log.unit || log.source || 'sys'}
                                </span>
                              </div>
                              <p className="text-[11.5px] leading-relaxed text-slate-700 dark:text-slate-200">
                                {insight.summary}
                              </p>
                              {insight.solution && (
                                <div className="rounded-lg border border-emerald-500/25 bg-emerald-500/[0.07] px-3 py-2 text-[11px] leading-relaxed text-emerald-950 dark:text-emerald-200">
                                  <span className="font-semibold">{t('more.ai_fault_solution_label')}: </span>
                                  <span>{insight.solution}</span>
                                </div>
                              )}
                              <p className="font-mono text-[10.5px] text-slate-400 dark:text-slate-500 break-all">
                                {log.message}
                              </p>
                            </>
                          ) : (
                            <div className="font-mono text-[11px] text-slate-600 dark:text-slate-300 break-all">
                              <span className="text-slate-400 dark:text-slate-500">[{log.time_str || '--'}]</span>{' '}
                              <span className="font-semibold text-slate-800 dark:text-slate-100">
                                {log.unit || log.source || 'sys'}:
                              </span>{' '}
                              <span>{log.message}</span>
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                ) : (
                  <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">
                    {t('more.no_logs_clean')}
                  </p>
                )}

                {mergedHistory.length > 0 && (
                  <div
                    className="mt-5 border-t border-slate-200/70 pt-4 dark:border-slate-800"
                    data-testid="ai-fault-history-list"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                      <div>
                        <h3 className="inline-flex items-center gap-1.5 font-display text-xs font-semibold text-slate-900 dark:text-white">
                          <Sparkles className="h-3.5 w-3.5 text-violet-500" />
                          <span>{t('more.ai_fault_history_title')}</span>
                        </h3>
                        <p className="text-[11px] text-slate-500 dark:text-slate-400">
                          {t('more.ai_fault_sub')}
                        </p>
                      </div>
                      <span className="cockpit-pill-violet rounded-full px-2.5 py-0.5 font-mono text-[10.5px] font-semibold tabular-nums">
                        {mergedHistory.length}
                      </span>
                    </div>
                    <div
                      data-cockpit-scroll-contain="true"
                      className="cockpit-scroll-panel cockpit-auto-grid-cards max-h-[320px] overflow-y-auto overscroll-contain pr-1"
                    >
                      {mergedHistory.slice(0, 12).map((item) => (
                        <div key={item.signature} className="cockpit-subtile flex flex-col justify-between gap-2 p-3 text-xs">
                          <div className="space-y-1">
                            <div className="flex flex-wrap items-center justify-between gap-1.5">
                              <span className="font-semibold text-slate-900 dark:text-white">
                                {item.title}
                              </span>
                              {renderDangerBadge(item.danger_level)}
                            </div>
                            <div className="flex flex-wrap items-center gap-1.5 font-mono text-[10px] text-slate-500 dark:text-slate-400">
                              <span>{item.unit || item.category || 'system'}</span>
                              <span>·</span>
                              <span>{t('more.ai_fault_occurrences', { count: item.occurrence_count ?? 1 })}</span>
                              <span>·</span>
                              <span className="text-sky-600 dark:text-sky-400">{t('more.ai_fault_cached_badge')}</span>
                            </div>
                            <p className="text-[11px] text-slate-600 dark:text-slate-300">
                              {item.summary}
                            </p>
                          </div>
                          {item.solution && (
                            <div className="rounded-lg border border-emerald-500/25 bg-emerald-500/[0.07] px-2.5 py-1.5 text-[10.5px] text-emerald-950 dark:text-emerald-200">
                              <span className="font-semibold">{t('more.ai_fault_solution_label')}: </span>
                              <span>{item.solution}</span>
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </section>
            );
          })()}

          {/* Dynamic GitHub Native Builds (Ubuntu .deb & Android .apk — decoupled 1.1.1 lifecycle) */}
          <section className="cockpit-bento p-5" data-testid="github-native-releases-panel">
            <div className="flex flex-col gap-3 border-b border-slate-200/70 pb-4 dark:border-slate-800 sm:flex-row sm:items-center sm:justify-between">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="font-display text-base font-semibold text-slate-900 dark:text-white">
                    {t('updates.native_releases_title')}
                  </h2>
                  {githubReleases?.tag_name && (
                    <span className="cockpit-pill-emerald rounded-full px-2.5 py-0.5 font-mono text-[11px] font-semibold">
                      GitHub {githubReleases.tag_name}
                    </span>
                  )}
                </div>
                <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                  {t('updates.native_releases_desc')}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2 shrink-0">
                {githubReleases?.release_url && (
                  <a
                    href={githubReleases.release_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="cockpit-subtile inline-flex min-h-[36px] items-center gap-1.5 px-3 text-xs font-semibold text-slate-700 hover:text-sky-700 dark:text-slate-200 dark:hover:text-sky-300"
                  >
                    <ExternalLink className="h-3.5 w-3.5" />
                    <span>GitHub</span>
                  </a>
                )}
                <button
                  type="button"
                  disabled={loadingGithubReleases}
                  onClick={() => void loadGithubReleases(true)}
                  className="cockpit-subtile inline-flex min-h-[36px] items-center gap-1.5 px-3 text-xs font-semibold text-slate-700 hover:text-sky-700 disabled:opacity-50 dark:text-slate-200 dark:hover:text-sky-300 cursor-pointer"
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${loadingGithubReleases ? 'animate-spin' : ''}`} />
                  <span>{t('more.check_btn')}</span>
                </button>
              </div>
            </div>

            <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2">
              {/* Ubuntu .deb Card */}
              <div className="cockpit-subtile flex flex-col justify-between gap-3 p-4">
                <div className="flex items-start justify-between gap-3">
                  <div className="flex min-w-0 items-center gap-3">
                    <span className="cockpit-pill-cyan inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl">
                      <Laptop className="h-5 w-5" />
                    </span>
                    <div className="min-w-0">
                      <p className="truncate text-sm font-semibold text-slate-900 dark:text-white">
                        {t('more.ubuntu_app')}
                      </p>
                      <p className="truncate font-mono text-[11px] text-slate-500 dark:text-slate-400">
                        {githubReleases?.deb?.asset_name || 'recursos-cockpit.deb'}
                        {githubReleases?.deb?.size_bytes
                          ? ` · ${formatBytes(githubReleases.deb.size_bytes)}`
                          : ''}
                      </p>
                    </div>
                  </div>
                  <div className="flex flex-col items-end gap-1 shrink-0 font-mono text-[10.5px] tabular-nums">
                    <span className="cockpit-pill-cyan rounded-md px-2 py-0.5 font-semibold">
                      GitHub v{ubuntuGithubVer}
                    </span>
                    <span className="text-slate-500 dark:text-slate-400">
                      {t('updates.native_local_ver', {
                        ver: ubuntuLocalVer,
                      })}
                    </span>
                  </div>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200/70 pt-3 dark:border-slate-800">
                  <span className="text-[11px] text-slate-500 dark:text-slate-400">
                    {isUbuntuNative || githubReleases?.is_ubuntu_native
                      ? t('updates.native_deb_ubuntu_hint')
                      : t('more.ubuntu_app_sub')}
                  </span>
                  <button
                    type="button"
                    data-testid="download-github-deb-btn"
                    disabled={downloadingDeb}
                    onClick={handleDownloadGithubDeb}
                    className="cockpit-btn-accent inline-flex min-h-[38px] items-center gap-1.5 rounded-xl px-3.5 text-xs font-semibold disabled:opacity-55 cursor-pointer"
                  >
                    {downloadingDeb ? (
                      <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <Download className="h-3.5 w-3.5" />
                    )}
                    <span>
                      {downloadingDeb
                        ? t('updates.native_deb_installing')
                        : isUbuntuNative || githubReleases?.is_ubuntu_native
                          ? t('updates.native_deb_install_btn')
                          : t('updates.native_deb_download_btn')}
                    </span>
                  </button>
                </div>
              </div>

              {/* Android .apk Card */}
              <div className="cockpit-subtile flex flex-col justify-between gap-3 p-4">
                <div className="flex items-start justify-between gap-3">
                  <div className="flex min-w-0 items-center gap-3">
                    <span className="cockpit-pill-emerald inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl">
                      <Smartphone className="h-5 w-5" />
                    </span>
                    <div className="min-w-0">
                      <p className="truncate text-sm font-semibold text-slate-900 dark:text-white">
                        {t('more.android_app')}
                      </p>
                      <p className="truncate font-mono text-[11px] text-slate-500 dark:text-slate-400">
                        {githubReleases?.apk?.asset_name || 'recursos-cockpit.apk'}
                        {githubReleases?.apk?.size_bytes
                          ? ` · ${formatBytes(githubReleases.apk.size_bytes)}`
                          : ''}
                      </p>
                    </div>
                  </div>
                  <div className="flex flex-col items-end gap-1 shrink-0 font-mono text-[10.5px] tabular-nums">
                    <span className="cockpit-pill-emerald rounded-md px-2 py-0.5 font-semibold">
                      GitHub v{androidGithubVer}
                    </span>
                    <span className="text-slate-500 dark:text-slate-400">
                      {t('updates.native_local_ver', {
                        ver: androidLocalVer,
                      })}
                    </span>
                  </div>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200/70 pt-3 dark:border-slate-800">
                  <span className="text-[11px] text-slate-500 dark:text-slate-400">
                    {isUbuntuNative || githubReleases?.is_ubuntu_native
                      ? t('updates.native_apk_ubuntu_hint')
                      : t('more.android_app_sub')}
                  </span>
                  <button
                    type="button"
                    data-testid="download-github-apk-btn"
                    disabled={downloadingApk}
                    onClick={handleDownloadGithubApk}
                    className="cockpit-btn-accent inline-flex min-h-[38px] items-center gap-1.5 rounded-xl px-3.5 text-xs font-semibold disabled:opacity-55 cursor-pointer"
                  >
                    {downloadingApk ? (
                      <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <Download className="h-3.5 w-3.5" />
                    )}
                    <span>
                      {downloadingApk
                        ? t('updates.native_apk_downloading')
                        : isUbuntuNative || githubReleases?.is_ubuntu_native
                          ? t('updates.native_apk_downloads_btn')
                          : t('updates.native_apk_download_btn')}
                    </span>
                  </button>
                </div>
                {apkSavedPath && (
                  <p className="truncate rounded-lg border border-emerald-500/25 bg-emerald-500/10 px-2.5 py-1.5 font-mono text-[10.5px] text-emerald-800 dark:text-emerald-300">
                    {apkSavedPath}
                  </p>
                )}
              </div>
            </div>
          </section>
        </div>
      )}

      {/* 1b. Selector de Interfaces + Catálogo de Temas Visuales (100 % combinables y sincronizados) */}
      {subTab === 'themes' && (
        <div className="space-y-4">
          {/* Bloque A: Selector de Interfaces (6 disposiciones compatibles con todos los temas) */}
          <section className="cockpit-bento p-5" data-testid="interface-selector-section">
            <div className="flex flex-col gap-2 pb-4 border-b border-slate-200/70 dark:border-slate-800 sm:flex-row sm:items-center sm:justify-between">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="font-display text-base font-semibold text-slate-900 dark:text-white">
                    {t('more.interfaces.title')}
                  </h2>
                  <span className="text-xs font-mono text-slate-500 dark:text-slate-400">
                    {interfaceCatalog.length} · {t('more.interfaces.synced_server')}
                  </span>
                </div>
                <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                  {t('more.interfaces.subtitle')}
                </p>
              </div>
            </div>

            <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {interfaceCatalog.map((iface) => {
                const isIfaceActive = iface.id === activeInterfaceId;
                const ifaceName = t(iface.nameKey);
                const ifaceDesc = t(iface.descKey);
                const isDensePreview = iface.density === 'dense';
                return (
                  <button
                    key={iface.id}
                    type="button"
                    data-testid={`interface-card-${iface.id}`}
                    onClick={() => {
                      selectInterface(iface.id);
                      onNotify(`${t('more.interfaces.active_badge')}: ${ifaceName}`);
                    }}
                    className={`cockpit-subtile group flex flex-col justify-between gap-3 p-3.5 text-left transition-all cursor-pointer ${
                      isIfaceActive
                        ? 'ring-2 ring-[var(--accent)] border-[var(--accent)]'
                        : 'hover:border-[var(--accent)]/50'
                    }`}
                  >
                    <div className="space-y-2.5 w-full">
                      {/* Mini-esquema estructural coloreado en vivo con el tema activo */}
                      <div
                        className="relative h-24 w-full overflow-hidden rounded-xl border p-2"
                        style={{
                          backgroundColor: 'var(--bg-canvas)',
                          borderColor: isIfaceActive ? 'var(--accent)' : 'var(--border-hairline)',
                        }}
                      >
                        {/* Cabecera superior */}
                        <div
                          className={`mx-auto mb-1.5 flex items-center justify-between rounded px-1.5 ${
                            isDensePreview ? 'h-2.5' : 'h-3.5'
                          }`}
                          style={{
                            backgroundColor: 'var(--bg-surface-solid, var(--bg-surface))',
                            border: '1px solid var(--border-hairline)',
                            borderBottom:
                              iface.id === 'tactical-corner'
                                ? '2px solid var(--accent)'
                                : '1px solid var(--border-hairline)',
                          }}
                        >
                          <span className="h-1 w-8 rounded-full" style={{ backgroundColor: 'var(--text-primary)', opacity: 0.7 }} />
                          <span className="h-1.5 w-3 rounded-full" style={{ backgroundColor: 'var(--accent)' }} />
                        </div>

                        {/* Navegación superior (top-command / kiosk-dense) */}
                        {(iface.navPosition === 'top-tabs' || iface.navPosition === 'top-bar') && (
                          <div
                            className={`mb-1.5 grid grid-cols-5 gap-1 rounded px-1 py-0.5 ${
                              isDensePreview ? 'h-2.5' : 'h-3.5'
                            }`}
                            style={{
                              backgroundColor: 'var(--bg-surface-solid, var(--bg-surface))',
                              border: '1px solid var(--border-hairline)',
                            }}
                          >
                            <span className="rounded-sm" style={{ backgroundColor: 'var(--accent)' }} />
                            <span className="rounded-sm opacity-30" style={{ backgroundColor: 'var(--text-secondary)' }} />
                            <span className="rounded-sm opacity-30" style={{ backgroundColor: 'var(--text-secondary)' }} />
                            <span className="rounded-sm opacity-30" style={{ backgroundColor: 'var(--text-secondary)' }} />
                            <span className="rounded-sm opacity-30" style={{ backgroundColor: 'var(--text-secondary)' }} />
                          </div>
                        )}

                        {/* Cuerpo principal con posible barra izquierda o derecha */}
                        <div className="flex h-[calc(100%-22px)] gap-1.5">
                          {iface.navPosition === 'left-sidebar' && (
                            <div
                              className="flex w-7 shrink-0 flex-col gap-1 rounded p-1"
                              style={{
                                backgroundColor: 'var(--bg-surface-solid, var(--bg-surface))',
                                border: '1px solid var(--border-hairline)',
                              }}
                            >
                              <span className="h-2 w-full rounded-sm" style={{ backgroundColor: 'var(--accent)' }} />
                              <span className="h-1.5 w-full rounded-sm opacity-30" style={{ backgroundColor: 'var(--text-secondary)' }} />
                              <span className="h-1.5 w-full rounded-sm opacity-30" style={{ backgroundColor: 'var(--text-secondary)' }} />
                            </div>
                          )}

                          <div
                            className={`grid flex-1 ${
                              isDensePreview ? 'grid-cols-3 gap-1' : 'grid-cols-2 gap-1.5'
                            }`}
                          >
                            <div
                              className="rounded border"
                              style={{
                                backgroundColor: 'var(--bg-surface-solid, var(--bg-surface))',
                                borderColor: 'var(--border-hairline)',
                              }}
                            />
                            <div
                              className="rounded border"
                              style={{
                                backgroundColor: 'var(--bg-surface-solid, var(--bg-surface))',
                                borderColor: 'var(--border-hairline)',
                              }}
                            />
                            {isDensePreview && (
                              <div
                                className="rounded border"
                                style={{
                                  backgroundColor: 'var(--bg-surface-solid, var(--bg-surface))',
                                  borderColor: 'var(--border-hairline)',
                                }}
                              />
                            )}
                          </div>

                          {iface.navPosition === 'right-rail' && (
                            <div
                              className="flex w-6 shrink-0 flex-col gap-1 rounded p-1"
                              style={{
                                backgroundColor: 'var(--bg-surface-solid, var(--bg-surface))',
                                border: '1px solid var(--border-hairline)',
                                borderLeft: '2px solid var(--accent)',
                              }}
                            >
                              <span className="h-2 w-full rounded-sm" style={{ backgroundColor: 'var(--accent)' }} />
                              <span className="h-1.5 w-full rounded-sm opacity-30" style={{ backgroundColor: 'var(--text-secondary)' }} />
                              <span className="h-1.5 w-full rounded-sm opacity-30" style={{ backgroundColor: 'var(--text-secondary)' }} />
                            </div>
                          )}
                        </div>

                        {/* Dock inferior centrado (editorial-dock) */}
                        {iface.navPosition === 'bottom-dock' && (
                          <div
                            className="absolute bottom-1.5 left-1/2 flex h-3.5 w-24 -translate-x-1/2 items-center justify-around rounded-full px-1.5"
                            style={{
                              backgroundColor: 'var(--bg-surface-solid, var(--bg-surface))',
                              border: '1px solid var(--border-strong)',
                            }}
                          >
                            <span className="h-1.5 w-4 rounded-full" style={{ backgroundColor: 'var(--accent)' }} />
                            <span className="h-1.5 w-2 rounded-full opacity-35" style={{ backgroundColor: 'var(--text-secondary)' }} />
                            <span className="h-1.5 w-2 rounded-full opacity-35" style={{ backgroundColor: 'var(--text-secondary)' }} />
                            <span className="h-1.5 w-2 rounded-full opacity-35" style={{ backgroundColor: 'var(--text-secondary)' }} />
                          </div>
                        )}

                        {/* Dock táctico en esquina inferior izquierda (tactical-corner GTA VI) */}
                        {iface.navPosition === 'corner-dock' && (
                          <div
                            className="absolute bottom-1.5 left-2 flex h-3.5 items-center gap-1 rounded-lg px-1.5"
                            style={{
                              backgroundColor: 'var(--bg-surface-solid, var(--bg-surface))',
                              border: '1.5px solid var(--accent)',
                            }}
                          >
                            <span className="h-1.5 w-4 rounded-sm" style={{ backgroundColor: 'var(--accent)' }} />
                            <span className="h-1.5 w-2 rounded-sm opacity-40" style={{ backgroundColor: 'var(--text-secondary)' }} />
                            <span className="h-1.5 w-2 rounded-sm opacity-40" style={{ backgroundColor: 'var(--text-secondary)' }} />
                          </div>
                        )}
                      </div>

                      <div>
                        <div className="flex items-center justify-between gap-2">
                          <h3 className="font-display text-sm font-semibold text-slate-900 dark:text-white truncate">
                            {ifaceName}
                          </h3>
                          {isIfaceActive && (
                            <span className="cockpit-pill-lime inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[10px] font-semibold shrink-0">
                              <Check className="h-3 w-3" />
                              <span>{t('more.interfaces.active_badge')}</span>
                            </span>
                          )}
                        </div>
                        <p className="mt-1 text-[11px] leading-relaxed text-slate-600 dark:text-slate-300">
                          {ifaceDesc}
                        </p>
                      </div>
                    </div>
                  </button>
                );
              })}
            </div>
          </section>

          {/* Bloque B: Selector de Temas Visuales */}
          <section className="cockpit-bento p-5">
            <div className="flex flex-col gap-4 pb-4 border-b border-slate-200/70 dark:border-slate-800 lg:flex-row lg:items-center lg:justify-between">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="inline-flex items-center gap-2 font-display text-base font-semibold text-slate-900 dark:text-white">
                    <Palette className="h-4 w-4 text-[var(--accent)]" />
                    <span>{t('more.themes.visual_section_title')}</span>
                  </h2>
                  <span className="text-xs font-mono text-slate-500 dark:text-slate-400">
                    {t('themes.count_badge', { count: themeCatalog.length })} · {t('themes.pack_badge', { ver: themesPackVersion || '2.0.0' })} · {themesOtaSource === 'github' ? t('themes.ota_github') : t('themes.ota_local')}
                  </span>
                </div>
                <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                  {t('more.themes.visual_section_subtitle')}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2 shrink-0">
                <LayoutGroup id="themes-tab-mode-switcher">
                  <div
                    className={`cockpit-subtile inline-flex items-center gap-1 p-1 ${
                      isModeLocked ? 'opacity-65' : ''
                    }`}
                    title={isModeLocked ? t('themes.locked_atmosphere_hint') : undefined}
                  >
                    {(['light', 'dark'] as const).map((modeOpt) => {
                      const active = theme === modeOpt;
                      return (
                        <button
                          key={modeOpt}
                          type="button"
                          disabled={isModeLocked}
                          onClick={() => onChangeTheme(modeOpt)}
                          className={`relative inline-flex min-h-[36px] items-center gap-1.5 rounded-lg px-3 text-xs font-semibold transition-colors ${
                            isModeLocked
                              ? 'cursor-not-allowed'
                              : 'cursor-pointer'
                          } ${
                            active
                              ? 'text-[var(--accent)]'
                              : 'text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white'
                          }`}
                        >
                          {active && <MorphPill layoutId="themes-tab-mode-pill" className="rounded-lg" />}
                          <span className="relative z-10 inline-flex items-center gap-1.5">
                            {isModeLocked && active ? (
                              <Lock className="h-3 w-3 opacity-80" />
                            ) : modeOpt === 'light' ? (
                              <Sun className="h-3.5 w-3.5" />
                            ) : (
                              <Moon className="h-3.5 w-3.5" />
                            )}
                            <span>{modeOpt === 'light' ? t('more.theme_light') : t('more.theme_dark')}</span>
                          </span>
                        </button>
                      );
                    })}
                  </div>
                </LayoutGroup>

                <button
                  type="button"
                  data-testid="sync-themes-btn"
                  disabled={isSyncingThemes}
                  onClick={async () => {
                    const res = await syncThemesFromGitHub();
                    if (res.ok) {
                      onNotify(t('themes.synced_ok', { count: res.count }));
                    } else {
                      onNotify(t('themes.sync_error'), true);
                    }
                  }}
                  className="cockpit-btn-accent inline-flex min-h-[40px] items-center gap-1.5 rounded-xl px-3.5 text-xs font-semibold disabled:opacity-60 transition-colors cursor-pointer"
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${isSyncingThemes ? 'animate-spin' : ''}`} />
                  <span>{isSyncingThemes ? t('themes.syncing') : t('themes.sync_btn')}</span>
                </button>
              </div>
            </div>

            {isModeLocked && (
              <div className="mt-3 cockpit-subtile flex items-center gap-2 px-3 py-2 text-[11px] text-slate-600 dark:text-slate-300">
                <Lock className="h-3.5 w-3.5 shrink-0 text-[var(--accent)]" />
                <span>{t('themes.locked_atmosphere_hint')}</span>
              </div>
            )}

            <div className="mt-4 cockpit-auto-grid-cards">
              {themeCatalog.map((item) => {
                const isActive = item.id === activeThemeId;
                const itemName = resolveThemeLocalizedText(item.name, locale, item.id);
                const itemDesc = resolveThemeLocalizedText(item.description, locale, '');
                const backdropUrl = getThemeBackdropUrl(item);
                const navPos: ThemeNavPosition = item.layout?.navPosition || 'bottom-dock';
                const layoutLabel = t(getThemeLayoutLabelKey(navPos));
                const isLockedAtmosphere = item.colorModePolicy === 'locked-dark' || item.colorModePolicy === 'locked-light';
                const effectType = item.backgroundEffect?.type || 'none';
                const isAnimated = effectType !== 'none';

                const lightPrev = item.preview?.light || {
                  canvas: item.tokens.light['--bg-canvas'] || '#eaf2e6',
                  surface: item.tokens.light['--surface-bento'] || 'rgba(255,255,255,0.50)',
                  accent: item.tokens.light['--accent'] || '#1e6b38',
                  rain: item.backgroundEffect?.light?.headColor || '#1e6b38',
                };
                const darkPrev = item.preview?.dark || {
                  canvas: item.tokens.dark['--bg-canvas'] || '#061007',
                  surface: item.tokens.dark['--surface-bento'] || 'rgba(11,23,13,0.75)',
                  accent: item.tokens.dark['--accent'] || '#c6f19d',
                  rain: item.backgroundEffect?.dark?.headColor || '#c6f19d',
                };
                const chartDarkPrimary = item.chartPalette?.dark?.primary || darkPrev.accent;
                const chartDarkSecondary = item.chartPalette?.dark?.secondary || item.tokens.dark['--hud-accent-2'] || darkPrev.accent;

                const renderMiniNavWireframe = (accentColor: string) => {
                  if (navPos === 'left-hud' || navPos === 'left-sidebar') {
                    return (
                      <div
                        aria-hidden="true"
                        className="absolute left-1.5 top-2 bottom-2 z-20 flex w-2.5 flex-col justify-center gap-1 rounded-sm p-0.5"
                        style={{ backgroundColor: 'rgba(6, 10, 14, 0.72)', border: `1px solid ${accentColor}88` }}
                      >
                        <span className="h-2 w-full rounded-[1px]" style={{ backgroundColor: accentColor }} />
                        <span className="h-1.5 w-full rounded-[1px] bg-white/40" />
                        <span className="h-1.5 w-full rounded-[1px] bg-white/40" />
                        <span className="h-1.5 w-full rounded-[1px] bg-white/40" />
                      </div>
                    );
                  }
                  if (navPos === 'right-rail') {
                    return (
                      <div
                        aria-hidden="true"
                        className="absolute right-1.5 top-2 bottom-2 z-20 flex w-2.5 flex-col justify-center gap-1 rounded-full p-0.5"
                        style={{ backgroundColor: 'rgba(14, 6, 26, 0.76)', border: `1px solid ${accentColor}99` }}
                      >
                        <span className="h-2 w-full rounded-full" style={{ backgroundColor: accentColor }} />
                        <span className="h-1.5 w-full rounded-full bg-white/40" />
                        <span className="h-1.5 w-full rounded-full bg-white/40" />
                      </div>
                    );
                  }
                  if (navPos === 'top-bar' || navPos === 'top-tabs') {
                    return (
                      <div
                        aria-hidden="true"
                        className="absolute left-2 right-2 top-1.5 z-20 flex h-2.5 items-center gap-1 px-1"
                        style={{ backgroundColor: 'rgba(8, 10, 14, 0.78)', borderBottom: `1px solid ${accentColor}` }}
                      >
                        <span className="h-1 w-4" style={{ backgroundColor: accentColor }} />
                        <span className="h-1 w-3 bg-white/45" />
                        <span className="h-1 w-3 bg-white/45" />
                        <span className="h-1 w-3 bg-white/45" />
                      </div>
                    );
                  }
                  if (navPos === 'corner-dock') {
                    return (
                      <div
                        aria-hidden="true"
                        className="absolute right-2 bottom-1.5 z-20 flex h-2.5 items-center gap-1 rounded-full px-1.5"
                        style={{ backgroundColor: 'rgba(12, 8, 22, 0.80)', border: `1px solid ${accentColor}` }}
                      >
                        <span className="h-1 w-3 rounded-full" style={{ backgroundColor: accentColor }} />
                        <span className="h-1 w-1.5 rounded-full bg-white/45" />
                        <span className="h-1 w-1.5 rounded-full bg-white/45" />
                      </div>
                    );
                  }
                  return (
                    <div
                      aria-hidden="true"
                      className="absolute left-1/2 bottom-1.5 z-20 flex h-2.5 -translate-x-1/2 items-center gap-1 rounded-full px-2"
                      style={{ backgroundColor: 'rgba(10, 18, 12, 0.74)', border: `1px solid ${accentColor}88` }}
                    >
                      <span className="h-1 w-3 rounded-full" style={{ backgroundColor: accentColor }} />
                      <span className="h-1 w-1.5 rounded-full bg-white/45" />
                      <span className="h-1 w-1.5 rounded-full bg-white/45" />
                    </div>
                  );
                };

                return (
                  <motion.div
                    key={item.id}
                    layout
                    className={`cockpit-subtile flex flex-col justify-between gap-4 p-4 transition-all ${
                      isActive ? 'ring-2 ring-[var(--accent)]' : ''
                    }`}
                  >
                    <div className="space-y-3">
                      {/* Visual Preview Canvas: Cinematic Artwork for Game Themes / Dual Light+Dark for Dual Themes */}
                      {isLockedAtmosphere && backdropUrl ? (
                        <div
                          className="relative h-28 overflow-hidden rounded-xl border border-black/15 dark:border-white/15"
                          style={{ backgroundColor: darkPrev.canvas }}
                        >
                          <img
                            src={backdropUrl}
                            alt=""
                            aria-hidden="true"
                            loading="lazy"
                            className="absolute inset-0 h-full w-full object-cover"
                          />
                          <div
                            aria-hidden="true"
                            className="absolute inset-0"
                            style={{ backgroundColor: item.backdrop?.scrimDark || 'rgba(8, 10, 14, 0.42)' }}
                          />
                          {renderMiniNavWireframe(darkPrev.accent)}

                          {/* Translucent HUD sample widget */}
                          <div
                            className={`relative z-10 flex h-full flex-col justify-between p-2.5 ${
                              navPos === 'left-hud' || navPos === 'left-sidebar'
                                ? 'pl-6'
                                : navPos === 'right-rail'
                                  ? 'pr-6'
                                  : navPos === 'top-bar' || navPos === 'top-tabs'
                                    ? 'pt-5'
                                    : ''
                            }`}
                          >
                            <div
                              className="flex flex-1 flex-col justify-between rounded-lg border p-2 backdrop-blur-md"
                              style={{
                                backgroundColor: darkPrev.surface,
                                borderColor: `${darkPrev.accent}55`,
                                color: item.tokens.dark['--text-primary'] || '#f4f7f2',
                              }}
                            >
                              <div className="flex items-center justify-between gap-1">
                                <span
                                  className="font-mono text-[9px] font-bold uppercase tracking-wider truncate"
                                  style={{ color: darkPrev.accent }}
                                >
                                  {layoutLabel}
                                </span>
                                <span className="flex items-center gap-1 shrink-0">
                                  <span
                                    className="h-2 w-2 rounded-full"
                                    style={{ backgroundColor: chartDarkPrimary }}
                                  />
                                  <span
                                    className="h-2 w-2 rounded-full"
                                    style={{ backgroundColor: chartDarkSecondary }}
                                  />
                                </span>
                              </div>

                              {/* Mini themed chart sparkline */}
                              <svg viewBox="0 0 120 26" className="h-6 w-full overflow-visible" aria-hidden="true">
                                <polyline
                                  fill="none"
                                  stroke={chartDarkSecondary}
                                  strokeWidth="1.4"
                                  strokeDasharray="3 2"
                                  opacity="0.7"
                                  points="0,20 20,17 42,19 66,12 88,15 120,9"
                                />
                                <polyline
                                  fill="none"
                                  stroke={chartDarkPrimary}
                                  strokeWidth="2"
                                  points="0,22 18,16 38,18 60,7 84,12 104,5 120,8"
                                />
                              </svg>
                            </div>
                          </div>
                        </div>
                      ) : (
                        <div className="grid grid-cols-2 gap-2">
                          {[
                            {
                              key: 'light',
                              label: t('themes.preview_light'),
                              p: lightPrev,
                              ink: item.tokens.light['--text-primary'] || '#0b1a0c',
                              scrim: item.backdrop?.scrimLight,
                            },
                            {
                              key: 'dark',
                              label: t('themes.preview_dark'),
                              p: darkPrev,
                              ink: item.tokens.dark['--text-primary'] || '#f4f7f2',
                              scrim: item.backdrop?.scrimDark,
                            },
                          ].map((sw) => (
                            <div
                              key={sw.key}
                              className="relative h-28 overflow-hidden rounded-xl border border-black/10 dark:border-white/10 p-2"
                              style={{ backgroundColor: sw.p.canvas }}
                            >
                              {backdropUrl && (
                                <>
                                  <img
                                    src={backdropUrl}
                                    alt=""
                                    aria-hidden="true"
                                    loading="lazy"
                                    className="absolute inset-0 h-full w-full object-cover"
                                  />
                                  {sw.scrim && (
                                    <div
                                      aria-hidden="true"
                                      className="absolute inset-0"
                                      style={{ backgroundColor: sw.scrim }}
                                    />
                                  )}
                                </>
                              )}
                              {effectType === 'matrix-telemetry' && (
                                <div
                                  aria-hidden="true"
                                  className="pointer-events-none absolute inset-0 flex justify-around px-1.5 font-mono text-[8px] font-bold leading-tight opacity-85 select-none"
                                  style={{ color: sw.p.rain || sw.p.accent }}
                                >
                                  <span className="flex flex-col">
                                    <span>C</span><span>P</span><span>U</span><span>4</span><span>2</span><span>%</span>
                                  </span>
                                  <span className="flex flex-col pt-2">
                                    <span>5</span><span>1</span><span>°</span><span>C</span><span>R</span><span>A</span>
                                  </span>
                                  <span className="flex flex-col">
                                    <span>W</span><span>A</span><span>N</span><span>↓</span><span>8</span><span>M</span>
                                  </span>
                                  <span className="flex flex-col pt-1">
                                    <span>I</span><span>O</span><span>1</span><span>2</span><span>M</span><span>S</span>
                                  </span>
                                </div>
                              )}
                              {effectType === 'snowfall' && (
                                <div
                                  aria-hidden="true"
                                  className="pointer-events-none absolute inset-0 select-none"
                                  style={{
                                    backgroundImage:
                                      'radial-gradient(circle, rgba(255,255,255,0.92) 1.5px, transparent 2px), radial-gradient(circle, rgba(224,242,254,0.8) 1px, transparent 1.5px)',
                                    backgroundSize: '26px 26px, 18px 18px',
                                    backgroundPosition: '4px 6px, 12px 14px',
                                  }}
                                />
                              )}
                              <div
                                className="relative z-10 flex h-full flex-col justify-between rounded-lg border border-black/10 dark:border-white/20 p-2 backdrop-blur-md"
                                style={{ backgroundColor: sw.p.surface, color: sw.ink }}
                              >
                                <div className="flex items-center justify-between gap-1">
                                  <span className="font-mono text-[9px] font-semibold uppercase tracking-wider opacity-85">
                                    {sw.label}
                                  </span>
                                  <span
                                    className="h-2.5 w-2.5 rounded-full"
                                    style={{ backgroundColor: sw.p.accent }}
                                  />
                                </div>
                                <div className="flex items-center gap-1.5">
                                  <span
                                    className="h-1.5 flex-1 rounded-full opacity-85"
                                    style={{ backgroundColor: sw.p.accent }}
                                  />
                                  <span className="h-1.5 w-5 rounded-full bg-current opacity-25" />
                                </div>
                              </div>
                            </div>
                          ))}
                        </div>
                      )}

                      <div>
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <h3 className="font-display text-sm font-semibold text-slate-900 dark:text-white">
                            {itemName}
                          </h3>
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="cockpit-subtile rounded-md px-1.5 py-0.5 font-mono text-[10px] font-semibold text-slate-600 dark:text-slate-300">
                              v{item.version || '1.0.0'}
                            </span>
                            <span className="cockpit-pill-cyan rounded-full px-2 py-0.5 font-mono text-[10px] font-semibold">
                              {isLockedAtmosphere ? t('themes.mode_native_badge') : t('themes.mode_dual_badge')}
                            </span>
                            {isAnimated && (
                              <span className="cockpit-pill-emerald rounded-full px-2 py-0.5 font-mono text-[10px] font-semibold">
                                {t('themes.animated_badge')}
                              </span>
                            )}
                          </div>
                        </div>
                        {itemDesc && (
                          <p className="mt-1.5 text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                            {itemDesc}
                          </p>
                        )}
                      </div>
                    </div>

                    <div className="flex items-center justify-between gap-2 pt-2 border-t border-slate-200/60 dark:border-slate-800/80">
                      <span className="font-mono text-[10px] uppercase tracking-wider text-slate-500 dark:text-slate-400 truncate">
                        {layoutLabel} · {themesPackFile || 'themes-pack.rcpack.gz'}
                      </span>
                      {isActive ? (
                        <span className="cockpit-pill-lime inline-flex items-center gap-1 rounded-lg px-3 py-1.5 text-xs font-semibold shrink-0">
                          <Check className="h-3.5 w-3.5" />
                          <span>{t('themes.active_badge')}</span>
                        </span>
                      ) : (
                        <button
                          type="button"
                          onClick={() => {
                            selectTheme(item.id);
                            onNotify(t('themes.applied_toast', { name: itemName }));
                          }}
                          className="cockpit-btn-accent inline-flex min-h-[34px] items-center gap-1.5 rounded-lg px-3 text-xs font-semibold transition-colors cursor-pointer shrink-0"
                        >
                          <span>{t('themes.apply_btn')}</span>
                        </button>
                      )}
                    </div>
                  </motion.div>
                );
              })}
            </div>

            <div className="mt-4 cockpit-subtile flex flex-wrap items-center justify-between gap-2 px-3.5 py-2.5 text-[11px] text-slate-600 dark:text-slate-300">
              <span>{t('themes.ota_hint')}</span>
              {themesSyncedAt ? (
                <span className="font-mono text-[10px] text-slate-500 dark:text-slate-400 tabular-nums">
                  {new Date(themesSyncedAt * 1000).toLocaleString()}
                </span>
              ) : null}
            </div>
          </section>
        </div>
      )}

      {/* 1c. Consola del servicio en tiempo real (Solo lectura · Retención máx. 24h) */}
      {subTab === 'console' && <ServiceConsoleView onNotify={onNotify} />}

      {/* 1d. Logs subidos por aplicaciones nativas (Ubuntu / Android / Android TV) */}
      {subTab === 'native-logs' && <NativeClientLogsView onNotify={onNotify} />}

      {/* 2. Dispositivos conectados (Zero-Trust pairing · Diseño Alethia × Zeus Vision) */}
      {subTab === 'devices' && (() => {
        const totalDevicesCount = devices.length;
        const lanVerifiedCount = devices.filter((d) => Boolean(d.verified_in_lan)).length;
        const nativeDevicesCount = devices.filter((d) => Boolean(d.full_access)).length;
        const totalClientsCount = devices.reduce(
          (acc, d) => acc + (Array.isArray(d.clients) ? d.clients.length : 1),
          0
        );
        const filteredDevices = devices.filter((d) => {
          if (deviceFilter === 'native') return Boolean(d.full_access);
          if (deviceFilter === 'web') return !d.full_access;
          if (deviceFilter === 'lan') return Boolean(d.verified_in_lan);
          return true;
        });

        const filterOptions: Array<{ id: 'all' | 'native' | 'web' | 'lan'; label: string; count: number }> = [
          { id: 'all', label: t('devices.filter_all'), count: totalDevicesCount },
          { id: 'native', label: t('devices.filter_native'), count: nativeDevicesCount },
          { id: 'web', label: t('devices.filter_web'), count: totalDevicesCount - nativeDevicesCount },
          { id: 'lan', label: t('devices.filter_lan'), count: lanVerifiedCount },
        ];

        return (
          <section className="space-y-4">
            {/* Capa 1: Cabecera + 4 KPIs ejecutivos */}
            <div className="cockpit-bento p-5">
              <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-slate-200/70 dark:border-slate-800">
                <div>
                  <h2 className="font-display text-base font-semibold text-slate-900 dark:text-white">
                    {t('more.devices_title')}
                  </h2>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    {t('more.devices_sub')}
                  </p>
                </div>
                {devices.length > 1 && (
                  <button
                    type="button"
                    disabled={revokingAll || revokingId !== null}
                    onClick={handleRevokeAllOthers}
                    className="cockpit-btn-off min-h-[38px] rounded-xl px-3.5 text-xs font-semibold transition-colors disabled:opacity-50"
                  >
                    {t('more.revoke_others')}
                  </button>
                )}
              </div>

              <div className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
                <div className="cockpit-subtile flex flex-col justify-between gap-1.5 p-3.5">
                  <span className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                    {t('devices.kpi_total')}
                  </span>
                  <span className="font-mono text-2xl font-semibold tabular-nums text-slate-900 dark:text-white">
                    {totalDevicesCount}
                  </span>
                </div>
                <div className="cockpit-subtile flex flex-col justify-between gap-1.5 p-3.5">
                  <span className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                    {t('devices.kpi_lan_verified')}
                  </span>
                  <span className="font-mono text-2xl font-semibold tabular-nums text-emerald-700 dark:text-[#c6f19d]">
                    {lanVerifiedCount}
                  </span>
                </div>
                <div className="cockpit-subtile flex flex-col justify-between gap-1.5 p-3.5">
                  <span className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                    {t('devices.kpi_native')}
                  </span>
                  <span className="font-mono text-2xl font-semibold tabular-nums text-sky-700 dark:text-sky-300">
                    {nativeDevicesCount}
                  </span>
                </div>
                <div className="cockpit-subtile flex flex-col justify-between gap-1.5 p-3.5">
                  <span className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                    {t('devices.kpi_clients')}
                  </span>
                  <span className="font-mono text-2xl font-semibold tabular-nums text-slate-900 dark:text-white">
                    {totalClientsCount}
                  </span>
                </div>
              </div>

              {/* Barra de filtros segmentados */}
              {devices.length > 0 && (
                <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
                  <div
                    role="tablist"
                    aria-label={t('more.devices_title')}
                    className="cockpit-segmented inline-flex flex-wrap items-center gap-1 rounded-xl p-1"
                  >
                    {filterOptions.map((opt) => {
                      const active = deviceFilter === opt.id;
                      return (
                        <button
                          key={opt.id}
                          type="button"
                          role="tab"
                          aria-selected={active}
                          onClick={() => setDeviceFilter(opt.id)}
                          className={`inline-flex min-h-[34px] items-center gap-1.5 rounded-lg px-3 text-xs font-semibold cursor-pointer ${
                            active
                              ? 'cockpit-btn-accent shadow-sm'
                              : 'bg-transparent text-slate-600 hover:bg-slate-900/5 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-white/10 dark:hover:text-white'
                          }`}
                        >
                          <span>{opt.label}</span>
                          <span className="font-mono text-[10px] opacity-80 tabular-nums">{opt.count}</span>
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>

            {/* Capa 2: Rejilla Bento fluida de tarjetas de dispositivos */}
            {devices.length === 0 ? (
              <div className="cockpit-bento py-10 text-center text-xs text-slate-500 dark:text-slate-400">
                {t('more.devices_empty')}
              </div>
            ) : filteredDevices.length === 0 ? (
              <div className="cockpit-bento py-10 text-center text-xs text-slate-500 dark:text-slate-400">
                {t('devices.filter_empty')}
              </div>
            ) : (
              <div className="cockpit-auto-grid-cards !items-start">
                {filteredDevices.map((dev) => {
                  const accessText = dev.full_access ? t('more.native_verified') : t('more.web_verified');
                  const tel = (dev.device_telemetry || {}) as Record<string, unknown>;
                  const osInfo = String(dev.os_info || tel.os_info || tel.os_distro || '').trim();
                  const archInfo = String(dev.architecture || tel.arch || tel.architecture || '').trim();
                  const modelInfo = String(dev.model || tel.model || '').trim();
                  const manufacturerInfo = String(dev.manufacturer || tel.manufacturer || '').trim();
                  const macInfo = String(dev.mac_address || tel.mac_address || '').trim();
                  const hostnameInfo = String(dev.hostname || tel.hostname || '').trim();
                  const cpuModelInfo = String(tel.cpu_model || '').trim();
                  const cpuLogical = Number(tel.cpu_cores_logical || 0);
                  const cpuPhysical = Number(tel.cpu_cores_physical || 0);
                  const ramTotalGb = Number(tel.ram_total_gb || 0);
                  const storageTotalGb = Number(tel.storage_total_gb || 0);
                  const storageFreeGb = Number(tel.storage_free_gb || 0);
                  const batteryPct =
                    typeof tel.battery_percent === 'number' && Number.isFinite(tel.battery_percent)
                      ? tel.battery_percent
                      : null;
                  const batteryCharging = Boolean(tel.battery_charging);
                  const screenRes = String(tel.screen_resolution || '').trim();
                  const kernelInfo = String(tel.kernel || '').trim();
                  const chassisInfo = String(tel.chassis_type || '').toLowerCase();
                  const uaLower = `${dev.client_type || ''} ${dev.client_label || ''} ${osInfo} ${modelInfo} ${chassisInfo}`.toLowerCase();
                  const isTvDev = uaLower.includes(' tv') || uaLower.includes('tv ') || uaLower.includes('percee') || uaLower.includes('television');
                  const isMobileDev =
                    !isTvDev &&
                    (uaLower.includes('android') || uaLower.includes('iphone') || uaLower.includes('ipad') || uaLower.includes('mobile'));
                  const isUbuntuOrDesktop =
                    uaLower.includes('ubuntu') || uaLower.includes('linux') || uaLower.includes('windows') || uaLower.includes('mac');
                  const subtitleParts = [
                    modelInfo && modelInfo !== dev.name ? modelInfo : '',
                    osInfo || dev.client_label || accessText,
                    archInfo,
                    dev.app_version ? `v${dev.app_version}` : '',
                  ].filter(Boolean);
                  const endpointText = `${dev.connection_mode || 'LAN'} · ${dev.local_ip || dev.last_external_ip || t('more.connected_fallback')}`;
                  const clientsList = Array.isArray(dev.clients) ? dev.clients : [];
                  const observedIps = Array.isArray(dev.observed_ips) ? dev.observed_ips : [];
                  const installIds = Array.isArray(dev.installation_ids) ? dev.installation_ids : [];
                  const hasRoot = Boolean(dev.root_access ?? tel.root_access);
                  const rootMethod = String(dev.root_method || tel.root_method || '').trim();

                  const prov = dev.provenance || {};
                  const isNativeHw = prov.hardware_source === 'native_os' || Boolean(dev.full_access);
                  const isRamEstimate = Boolean(
                    prov.ram_is_estimate ?? (!isNativeHw && ramTotalGb > 0)
                  );
                  const verLan = Boolean(dev.verified_in_lan);
                  const verMaster = Boolean(dev.verified_by_master_key);
                  const verBadgeText = verLan && verMaster
                    ? t('devices.verification_lan_and_master')
                    : verLan
                      ? t('devices.verification_lan')
                      : verMaster
                        ? t('devices.verification_master')
                        : t('devices.verification_none');
                  const provBadgeText = isNativeHw
                    ? t('devices.provenance_native')
                    : t('devices.provenance_browser');
                  const rootLabel = hasRoot
                    ? rootMethod
                      ? t('devices.root_active_method', { method: rootMethod })
                      : t('devices.root_active')
                    : t('devices.root_not_detected');

                  return (
                    <article
                      key={dev.id}
                      className="cockpit-device-card cockpit-bento flex min-w-0 flex-col gap-3 p-4"
                    >
                      {/* Cabecera: Icono + Nombre + Estado real + Procedencia */}
                      {editingId === dev.id ? (
                        <div className="flex w-full min-w-0 items-center gap-2">
                          <input
                            type="text"
                            value={aliasDraft}
                            onChange={(e) => setAliasDraft(e.target.value)}
                            className="cockpit-subtile min-h-[36px] min-w-0 flex-1 px-3 text-xs text-slate-900 outline-none focus:border-sky-500 dark:text-white"
                          />
                          <button
                            type="button"
                            onClick={() => handleSaveAlias(dev.id)}
                            className="cockpit-btn-accent inline-flex min-h-[36px] shrink-0 items-center gap-1 rounded-xl px-3 text-xs font-semibold"
                          >
                            <Check className="h-3.5 w-3.5" />
                            <span>{t('more.save_btn')}</span>
                          </button>
                        </div>
                      ) : (
                        <header className="flex flex-col gap-2.5">
                          <div className="flex items-start justify-between gap-2.5">
                            <div className="flex min-w-0 flex-1 items-center gap-2.5">
                              <span
                                className={`inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${
                                  dev.full_access ? 'cockpit-pill-violet' : 'cockpit-pill-cyan'
                                }`}
                              >
                                {isTvDev ? (
                                  <Tv className="h-4.5 w-4.5" />
                                ) : isMobileDev ? (
                                  <Smartphone className="h-4.5 w-4.5" />
                                ) : isUbuntuOrDesktop ? (
                                  <Laptop className="h-4.5 w-4.5" />
                                ) : (
                                  <Globe className="h-4.5 w-4.5" />
                                )}
                              </span>
                              <div className="min-w-0 flex-1">
                                <div className="flex flex-wrap items-center gap-1.5 min-w-0">
                                  <h3
                                    className="truncate text-sm font-semibold text-slate-900 dark:text-white"
                                    title={dev.name}
                                  >
                                    {dev.name}
                                  </h3>
                                  {dev.is_current && (
                                    <span className="cockpit-pill-emerald shrink-0 rounded-full px-2 py-0.5 text-[10px] font-semibold whitespace-nowrap">
                                      {t('more.this_device')}
                                    </span>
                                  )}
                                </div>
                                <p
                                  className="truncate text-[11px] text-slate-500 dark:text-slate-400"
                                  title={subtitleParts.join(' · ')}
                                >
                                  {subtitleParts.join(' · ')}
                                </p>
                              </div>
                            </div>
                          </div>

                          {/* Chips de verificación real y procedencia de telemetría */}
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span
                              className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold whitespace-nowrap ${
                                verLan
                                  ? 'cockpit-pill-emerald'
                                  : verMaster
                                    ? 'cockpit-pill-amber'
                                    : 'cockpit-subtile text-slate-500 dark:text-slate-400'
                              }`}
                            >
                              {verLan ? (
                                <ShieldCheck className="h-3 w-3" />
                              ) : verMaster ? (
                                <KeyRound className="h-3 w-3" />
                              ) : (
                                <Lock className="h-3 w-3" />
                              )}
                              <span>{verBadgeText}</span>
                            </span>
                            <span
                              className={`cockpit-provenance-chip ${
                                isNativeHw
                                  ? 'cockpit-provenance-chip--native'
                                  : 'cockpit-provenance-chip--estimate'
                              }`}
                            >
                              {provBadgeText}
                            </span>
                            {dev.mtls_enabled && (
                              <span
                                className="cockpit-pill-violet inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold whitespace-nowrap"
                                title={dev.mtls_fingerprint || t('devices.mtls_status_active')}
                              >
                                <ShieldCheck className="h-3 w-3" />
                                <span>{t('devices.mtls_badge')}</span>
                              </span>
                            )}
                          </div>
                        </header>
                      )}

                      {/* Franja compacta de certificado, red y actividad */}
                      <div className="cockpit-subtile cockpit-device-meta-grid grid gap-2 p-2.5 text-[11px]">
                        <div className="min-w-0">
                          <span
                            className="block truncate font-mono font-semibold tabular-nums text-slate-800 dark:text-slate-100"
                            title={endpointText}
                          >
                            {endpointText}
                          </span>
                          <span
                            className="mt-0.5 block truncate font-mono text-[10px] text-slate-500 dark:text-slate-400"
                            title={dev.certificate_serial || ''}
                          >
                            {dev.certificate_serial || '--'}
                            {macInfo ? ` · ${macInfo}` : ''}
                          </span>
                        </div>
                        <div className="min-w-0 sm:text-right">
                          <span
                            className="block truncate font-mono tabular-nums text-slate-700 dark:text-slate-300"
                            title={`${t('more.last_visit_label')}: ${dev.last_seen || '--'}`}
                          >
                            {dev.last_seen || '--'}
                          </span>
                          <span className="mt-0.5 block truncate font-mono text-[10px] text-slate-500 dark:text-slate-400 tabular-nums">
                            {observedIps.length > 0
                              ? t('devices.observed_ips_count', { count: observedIps.length })
                              : dev.first_seen || '--'}
                          </span>
                        </div>
                      </div>

                      {/* Pastillas de hardware verificado (batería solo si existe batería real) */}
                      {(cpuModelInfo || cpuLogical > 0 || ramTotalGb > 0 || storageTotalGb > 0 || batteryPct !== null || hasRoot) && (
                        <div className="flex flex-wrap items-center gap-1.5 text-[10.5px]">
                          {(cpuModelInfo || cpuLogical > 0) && (
                            <span className="cockpit-subtile inline-flex max-w-full items-center gap-1 truncate rounded-lg px-2 py-1 font-mono text-slate-700 dark:text-slate-200">
                              <Cpu className="h-3 w-3 shrink-0 opacity-70" />
                              <span className="truncate">
                                {cpuModelInfo
                                  ? `${cpuModelInfo}${cpuLogical > 0 ? ` (${cpuPhysical > 0 ? `${cpuPhysical}C/` : ''}${cpuLogical}T)` : ''}`
                                  : `${cpuLogical}T`}
                              </span>
                            </span>
                          )}
                          {ramTotalGb > 0 && (
                            <span className="cockpit-subtile inline-flex items-center gap-1 rounded-lg px-2 py-1 font-mono tabular-nums text-slate-700 dark:text-slate-200">
                              <span>
                                {t('devices.spec_ram')}: {ramTotalGb} GB
                              </span>
                              {isRamEstimate && (
                                <span className="text-[9.5px] font-semibold text-amber-700 dark:text-amber-300">
                                  ({t('devices.ram_browser_estimate')})
                                </span>
                              )}
                            </span>
                          )}
                          {storageTotalGb > 0 && (
                            <span className="cockpit-subtile inline-flex items-center gap-1 rounded-lg px-2 py-1 font-mono tabular-nums text-slate-700 dark:text-slate-200">
                              <HardDrive className="h-3 w-3 shrink-0 opacity-70" />
                              <span>
                                {storageFreeGb > 0 ? `${storageFreeGb} / ` : ''}
                                {storageTotalGb} GB
                              </span>
                            </span>
                          )}
                          {batteryPct !== null && (
                            <span className="cockpit-pill-emerald inline-flex items-center gap-1 rounded-lg px-2 py-1 font-mono tabular-nums">
                              <Battery className="h-3 w-3 shrink-0" />
                              <span>
                                {batteryPct}%{batteryCharging ? ' ⚡' : ''}
                              </span>
                            </span>
                          )}
                          {hasRoot && (
                            <span className="cockpit-pill-violet inline-flex items-center gap-1 rounded-lg px-2 py-1 font-mono font-semibold">
                              <span>{rootLabel}</span>
                            </span>
                          )}
                        </div>
                      )}

                      {/* Clientes asociados deduplicados */}
                      {clientsList.length > 0 && (
                        <div className="space-y-1.5">
                          <span className="block text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                            {t('devices.associated_clients_count', { count: clientsList.length })}
                          </span>
                          <div className="flex flex-wrap items-center gap-1">
                            {clientsList.slice(0, 6).map((cl, ci) => (
                              <span
                                key={cl.client_key || `${dev.id}-cl-${ci}`}
                                title={[
                                  cl.client_label || cl.client_type,
                                  cl.browser_engine || '',
                                  cl.app_version ? `v${cl.app_version}` : '',
                                  cl.connection_mode || '',
                                  cl.ip || '',
                                  cl.last_seen || '',
                                ]
                                  .filter(Boolean)
                                  .join(' · ')}
                                className={`inline-flex max-w-full items-center gap-1 truncate rounded-md px-2 py-0.5 text-[10px] font-medium ${
                                  cl.is_current_client
                                    ? 'cockpit-pill-emerald'
                                    : 'bg-slate-100 text-slate-700 dark:bg-slate-800/80 dark:text-slate-200'
                                }`}
                              >
                                <span className="truncate">{cl.browser_engine || cl.client_label || cl.client_type}</span>
                                {cl.connection_mode && (
                                  <span className="font-mono text-[9px] opacity-70">{cl.connection_mode}</span>
                                )}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Pie de acciones + Divulgación progresiva nativa (<details>) */}
                      <footer className="mt-auto space-y-2.5 border-t border-slate-200/70 pt-2.5 dark:border-slate-800">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <button
                              type="button"
                              onClick={() => {
                                setEditingId(dev.id);
                                setAliasDraft(dev.custom_alias || dev.name);
                              }}
                              className="cockpit-subtile min-h-[34px] px-2.5 text-[11px] font-semibold text-slate-700 transition-colors hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800 whitespace-nowrap cursor-pointer"
                            >
                              {t('more.rename_btn')}
                            </button>
                            <button
                              type="button"
                              disabled={issuingMtlsId === dev.id}
                              onClick={() => void handleIssueMtls(dev)}
                              className="cockpit-btn-accent inline-flex min-h-[34px] items-center gap-1 rounded-xl px-2.5 text-[11px] font-semibold transition-colors whitespace-nowrap disabled:opacity-50 cursor-pointer"
                            >
                              <Download className="h-3 w-3" />
                              <span>{dev.mtls_enabled ? t('devices.mtls_rotate_btn') : t('devices.mtls_issue_btn')}</span>
                            </button>
                            {dev.mtls_enabled && (
                              <button
                                type="button"
                                disabled={revokingMtlsId === dev.id}
                                onClick={() => void handleRevokeMtls(dev.id)}
                                className="cockpit-subtile inline-flex min-h-[34px] items-center gap-1 px-2.5 text-[11px] font-semibold text-amber-700 transition-colors hover:bg-amber-50 dark:text-amber-300 dark:hover:bg-amber-950/40 whitespace-nowrap disabled:opacity-50 cursor-pointer"
                              >
                                <Lock className="h-3 w-3" />
                                <span>{t('devices.mtls_revoke_btn')}</span>
                              </button>
                            )}
                            {!dev.is_current && (
                              <button
                                type="button"
                                disabled={revokingAll || revokingId === dev.id}
                                onClick={() => handleRevokeDevice(dev.id)}
                                className="cockpit-btn-off inline-flex min-h-[34px] items-center gap-1 rounded-xl px-2.5 text-[11px] font-semibold transition-colors whitespace-nowrap disabled:opacity-50 cursor-pointer"
                              >
                                <Trash2 className="h-3 w-3" />
                                <span>{t('more.disconnect_btn')}</span>
                              </button>
                            )}
                          </div>
                          <span className="font-mono text-[10px] text-slate-400">
                            {accessText}
                          </span>
                        </div>

                        <details className="cockpit-disclosure rounded-xl border border-slate-200/70 bg-slate-950/[0.025] px-3 py-2 text-[11px] dark:border-slate-800 dark:bg-slate-950/35">
                          <summary className="text-[11px] font-medium text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white">
                            <span>{t('devices.disclosure_summary')}</span>
                          </summary>
                          <div className="mt-2.5 space-y-2.5 border-t border-slate-200/60 pt-2.5 dark:border-slate-800/80">
                            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                              <div className="min-w-0">
                                <span className="block text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                                  {t('devices.credential_cert_label')}
                                </span>
                                <span className="mt-0.5 block truncate font-mono text-slate-700 dark:text-slate-200">
                                  {dev.certificate_serial || '--'}
                                </span>
                              </div>
                              <div className="min-w-0">
                                <span className="block text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                                  {t('devices.lan_verified_at_label')}
                                </span>
                                <span className="mt-0.5 block truncate font-mono tabular-nums text-slate-700 dark:text-slate-200">
                                  {verLan
                                    ? dev.lan_verified_at || t('devices.lan_verified_badge')
                                    : t('devices.not_verified_lan')}
                                </span>
                              </div>
                              {verMaster && (
                                <div className="min-w-0">
                                  <span className="block text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                                    {t('devices.master_verified_at_label')}
                                  </span>
                                  <span className="mt-0.5 block truncate font-mono tabular-nums text-slate-700 dark:text-slate-200">
                                    {dev.master_verified_at || '--'}
                                  </span>
                                </div>
                              )}
                              <div className="min-w-0">
                                <span className="block text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                                  {t('devices.first_seen_label')}
                                </span>
                                <span className="mt-0.5 block truncate font-mono tabular-nums text-slate-700 dark:text-slate-200">
                                  {dev.first_seen || '--'}
                                </span>
                              </div>
                              <div className="min-w-0">
                                <span className="block text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                                  {t('more.last_visit_label')}
                                </span>
                                <span className="mt-0.5 block truncate font-mono tabular-nums text-slate-700 dark:text-slate-200">
                                  {dev.last_seen || '--'}
                                </span>
                              </div>
                              {(osInfo || archInfo) && (
                                <div className="min-w-0">
                                  <span className="block text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                                    {t('devices.os_arch_label')}
                                  </span>
                                  <span className="mt-0.5 block truncate font-mono text-slate-700 dark:text-slate-200">
                                    {[osInfo, archInfo].filter(Boolean).join(' · ')}
                                  </span>
                                </div>
                              )}
                              {(manufacturerInfo || modelInfo || hostnameInfo) && (
                                <div className="min-w-0">
                                  <span className="block text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                                    {t('devices.hardware_label')}
                                  </span>
                                  <span className="mt-0.5 block truncate font-mono text-slate-700 dark:text-slate-200">
                                    {[manufacturerInfo, modelInfo, hostnameInfo].filter(Boolean).join(' · ')}
                                  </span>
                                </div>
                              )}
                              {kernelInfo && (
                                <div className="min-w-0">
                                  <span className="block text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                                    {t('devices.spec_kernel')}
                                  </span>
                                  <span className="mt-0.5 block truncate font-mono text-slate-700 dark:text-slate-200">
                                    {kernelInfo}
                                  </span>
                                </div>
                              )}
                              {screenRes && (
                                <div className="min-w-0">
                                  <span className="block text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                                    {t('devices.spec_screen')}
                                  </span>
                                  <span className="mt-0.5 block truncate font-mono tabular-nums text-slate-700 dark:text-slate-200">
                                    {screenRes}
                                  </span>
                                </div>
                              )}
                              {macInfo && (
                                <div className="min-w-0">
                                  <span className="block text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                                    MAC
                                  </span>
                                  <span className="mt-0.5 block truncate font-mono text-slate-700 dark:text-slate-200">
                                    {macInfo}
                                  </span>
                                </div>
                              )}
                              <div className="min-w-0">
                                <span className="block text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                                  {t('devices.credential_root_label')}
                                </span>
                                <span
                                  className={`mt-0.5 inline-flex items-center gap-1 font-mono font-semibold ${
                                    hasRoot
                                      ? 'text-emerald-700 dark:text-[#c6f19d]'
                                      : 'text-slate-600 dark:text-slate-300'
                                  }`}
                                >
                                  {rootLabel}
                                </span>
                              </div>
                              {installIds.length > 0 && (
                                <div className="min-w-0 sm:col-span-2">
                                  <span className="block text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                                    {t('devices.install_ids_label')}
                                  </span>
                                  <span className="mt-0.5 block truncate font-mono text-[10.5px] text-slate-600 dark:text-slate-300">
                                    {installIds.join(', ')}
                                  </span>
                                </div>
                              )}
                            </div>

                            {observedIps.length > 0 && (
                              <div className="rounded-lg border border-slate-200/70 bg-white/40 p-2 dark:border-slate-800/80 dark:bg-slate-950/40">
                                <span className="block text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                                  {t('devices.observed_ips_label')}
                                </span>
                                <div className="mt-1 space-y-1">
                                  {observedIps.map((ipItem, idx) => (
                                    <div
                                      key={`${ipItem.ip}-${idx}`}
                                      className="flex flex-wrap items-center justify-between gap-2 font-mono text-[10.5px]"
                                    >
                                      <span className="flex items-center gap-1.5 text-slate-700 dark:text-slate-200">
                                        <span className="rounded bg-slate-200/70 px-1.5 py-0.5 text-[9px] font-bold dark:bg-slate-800">
                                          {ipItem.mode || 'LAN'}
                                        </span>
                                        <span>{ipItem.ip}</span>
                                      </span>
                                      <span className="text-slate-400 tabular-nums">{ipItem.last_seen || ipItem.first_seen || '--'}</span>
                                    </div>
                                  ))}
                                </div>
                              </div>
                            )}

                            {clientsList.length > 0 && (
                              <div className="rounded-lg border border-slate-200/70 bg-white/40 p-2 dark:border-slate-800/80 dark:bg-slate-950/40">
                                <span className="block text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                                  {t('devices.associated_clients_label')}
                                </span>
                                <div className="mt-1 space-y-1">
                                  {clientsList.map((cl, idx) => (
                                    <div
                                      key={cl.client_key || `${dev.id}-det-cl-${idx}`}
                                      className="rounded border border-slate-200/50 px-2 py-1 dark:border-slate-800/60"
                                    >
                                      <div className="flex flex-wrap items-center justify-between gap-1">
                                        <span className="font-semibold text-slate-800 dark:text-slate-100">
                                          {cl.client_label || cl.client_type}
                                          {cl.app_version ? ` · v${cl.app_version}` : ''}
                                        </span>
                                        <span className="font-mono text-[10px] text-slate-400 tabular-nums">
                                          {cl.connection_mode || 'LAN'}
                                          {cl.ip ? ` · ${cl.ip}` : ''} · {cl.last_seen || '--'}
                                        </span>
                                      </div>
                                      {cl.user_agent && (
                                        <p className="mt-0.5 truncate font-mono text-[9.5px] text-slate-400" title={cl.user_agent}>
                                          {cl.user_agent}
                                        </p>
                                      )}
                                    </div>
                                  ))}
                                </div>
                              </div>
                            )}

                            <pre
                              data-cockpit-scroll-contain="true"
                              className="cockpit-scroll-panel w-full max-w-full overflow-auto overscroll-contain rounded-lg border border-slate-200/70 bg-slate-950/[0.03] p-2 font-mono text-[10px] leading-relaxed text-slate-600 dark:border-slate-800 dark:bg-slate-950/50 dark:text-slate-300"
                            >
                              {JSON.stringify(
                                {
                                  id: dev.id,
                                  certificado: dev.certificate_serial,
                                  physical_key: dev.physical_key,
                                  verified_in_lan: verLan,
                                  lan_verified_at: verLan ? dev.lan_verified_at || null : null,
                                  verified_by_master_key: verMaster,
                                  master_verified_at: verMaster ? dev.master_verified_at || null : null,
                                  provenance: dev.provenance || { hardware_source: isNativeHw ? 'native_os' : 'web_browser' },
                                  root_access: hasRoot,
                                  root_method: rootMethod || 'none',
                                  hardware: dev.device_telemetry,
                                  mtls: dev.mtls_enabled
                                    ? {
                                        serial: dev.mtls_serial,
                                        fingerprint: dev.mtls_fingerprint,
                                        expires_at: dev.mtls_expires_at,
                                        last_used_at: dev.mtls_last_used_at || null,
                                      }
                                    : null,
                                },
                                null,
                                2
                              )}
                            </pre>
                          </div>
                        </details>
                      </footer>
                    </article>
                  );
                })}
              </div>
            )}

            {mtlsModal && (
              <div
                className="fixed inset-0 z-50 flex items-center justify-center bg-black/55 p-4 backdrop-blur-sm"
                role="dialog"
                aria-modal="true"
                onClick={() => setMtlsModal(null)}
              >
                <div
                  className="cockpit-bento w-full max-w-lg space-y-4 p-5 shadow-2xl"
                  onClick={(e) => e.stopPropagation()}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <h3 className="font-display text-base font-semibold text-slate-900 dark:text-white">
                        {t('devices.mtls_modal_title')}
                      </h3>
                      <p className="mt-0.5 truncate text-xs text-slate-500 dark:text-slate-400">
                        {mtlsModal.deviceName} · {mtlsModal.filename}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => setMtlsModal(null)}
                      className="cockpit-subtile inline-flex h-8 w-8 shrink-0 items-center justify-center text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
                      aria-label="Cerrar"
                    >
                      <X className="h-4 w-4" />
                    </button>
                  </div>

                  <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                    {t('devices.mtls_modal_desc')}
                  </p>

                  <div className="cockpit-subtile space-y-2 p-3">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                        {t('devices.mtls_password_label')}
                      </span>
                      <button
                        type="button"
                        onClick={() => {
                          void navigator.clipboard?.writeText(mtlsModal.importPassword);
                          onNotify(t('devices.mtls_copy_pwd'));
                        }}
                        className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] font-semibold text-emerald-700 hover:bg-emerald-50 dark:text-[#c6f19d] dark:hover:bg-emerald-950/40"
                      >
                        <Copy className="h-3 w-3" />
                        <span>{t('devices.mtls_copy_pwd')}</span>
                      </button>
                    </div>
                    <div className="select-all font-mono text-lg font-bold tracking-wider text-slate-900 dark:text-white">
                      {mtlsModal.importPassword}
                    </div>
                  </div>

                  <div className="grid grid-cols-1 gap-2 text-[11px] sm:grid-cols-2">
                    <div className="cockpit-subtile p-2.5">
                      <span className="block text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                        {t('devices.mtls_expires_label')}
                      </span>
                      <span className="mt-0.5 block font-mono tabular-nums text-slate-700 dark:text-slate-200">
                        {mtlsModal.expiresAt}
                      </span>
                    </div>
                    <div className="cockpit-subtile p-2.5">
                      <span className="block text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                        {t('devices.mtls_fingerprint_label')}
                      </span>
                      <span
                        className="mt-0.5 block truncate font-mono text-[10px] text-slate-700 dark:text-slate-200"
                        title={mtlsModal.fingerprint}
                      >
                        {mtlsModal.fingerprint}
                      </span>
                    </div>
                  </div>

                  <p className="rounded-xl border border-slate-200/70 bg-slate-950/[0.025] p-3 text-[11px] leading-relaxed text-slate-600 dark:border-slate-800 dark:bg-slate-950/40 dark:text-slate-300">
                    {t('devices.mtls_install_hint')}
                  </p>

                  <div className="flex flex-wrap items-center justify-end gap-2">
                    <button
                      type="button"
                      onClick={() => triggerP12Download(mtlsModal.p12Base64, mtlsModal.filename)}
                      className="cockpit-btn-accent inline-flex min-h-[38px] items-center gap-1.5 rounded-xl px-4 text-xs font-semibold"
                    >
                      <Download className="h-3.5 w-3.5" />
                      <span>{t('devices.mtls_download_again')}</span>
                    </button>
                  </div>
                </div>
              </div>
            )}
          </section>
        );
      })()}

      {/* 3. Manual Interactivo */}
      {subTab === 'manual' && (
        <section className="cockpit-bento space-y-3 p-4 sm:p-5">
          <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-slate-200/70 dark:border-slate-800">
            <div>
              <h2 className="font-display text-base font-semibold text-slate-900 dark:text-white">
                {t('more.manual_title')}
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                {t('more.manual_desc')}
              </p>
            </div>
            <a
              href="/manual"
              target="_blank"
              rel="noopener noreferrer"
              className="cockpit-btn-accent inline-flex min-h-[40px] items-center gap-2 rounded-xl px-4 text-xs font-semibold transition-all"
            >
              <span>{t('more.open_fullscreen')}</span>
              <ExternalLink className="h-3.5 w-3.5" />
            </a>
          </div>
          <div className="cockpit-subtile overflow-hidden">
            <iframe
              ref={manualIframeRef}
              src="/manual"
              title={t('more.manual_iframe_title')}
              onLoad={() => {
                try {
                  manualIframeRef.current?.contentWindow?.postMessage(
                    { type: 'RECURSOS_THEME', theme, locale },
                    window.location.origin
                  );
                } catch {
                  // ignore
                }
              }}
              className="cockpit-manual-frame w-full bg-white dark:bg-[#0a140b]"
            />
          </div>
        </section>
      )}

      {/* 5. Control Nativo de Escritorio Ubuntu (Solo en Ubuntu nativa; en web/Android mensaje pasivo) */}
      {subTab === 'ubuntu' && (
        <section className="cockpit-bento p-5" data-testid="ubuntu-native-panel">
          {!isUbuntuNative ? (
            <div className="flex flex-col items-center py-10 text-center">
              <Lock className="h-8 w-8 text-slate-400" />
              <p className="mt-3 text-sm font-medium text-slate-700 dark:text-slate-200">
                {t('more.ubuntu_locked_msg')}
              </p>
            </div>
          ) : (
            <div className="space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200/70 pb-4 dark:border-slate-800">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="font-display text-base font-semibold text-slate-900 dark:text-white">
                      {t('more.ubuntu_title')}
                    </h2>
                    <span className="cockpit-pill-emerald rounded-full px-2.5 py-0.5 text-[11px] font-semibold">
                      {t('more.ubuntu_native_badge')}
                    </span>
                    <span className="cockpit-pill-cyan rounded-full px-2.5 py-0.5 font-mono text-[11px] font-semibold tabular-nums">
                      v{ubuntuControl?.app_display_version || window.__RECURSOS_UBUNTU_APP_VERSION__ || '—'}
                    </span>
                  </div>
                  <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                    {t('more.ubuntu_desc')}
                  </p>
                </div>
                <button
                  type="button"
                  disabled={loadingUbuntuControl}
                  onClick={() => void loadUbuntuControl()}
                  className="cockpit-subtile inline-flex min-h-[40px] items-center gap-1.5 px-3 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-50 dark:text-slate-200 dark:hover:bg-slate-800 cursor-pointer"
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${loadingUbuntuControl ? 'animate-spin' : ''}`} />
                  <span>{t('more.check_btn')}</span>
                </button>
              </div>

              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                {/* Tarjeta 1: Conexión LAN / WAN / Autodescubrimiento */}
                <div className="cockpit-subtile flex flex-col justify-between gap-4 p-4">
                  <div className="space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <Wifi className="h-4 w-4 text-[#1e6b38] dark:text-[#c6f19d]" />
                        <h3 className="font-display text-sm font-semibold text-slate-900 dark:text-white">
                          {t('more.ubuntu_conn_title')}
                        </h3>
                      </div>
                      <span
                        className={`rounded-full px-2.5 py-0.5 font-mono text-[11px] font-bold ${
                          ubuntuControl?.connection_mode === 'LAN'
                            ? 'cockpit-pill-emerald'
                            : ubuntuControl?.connection_mode === 'WAN'
                              ? 'cockpit-pill-cyan'
                              : ubuntuControl?.connection_mode === 'REVOKED'
                                ? 'cockpit-pill-amber'
                                : 'cockpit-subtile text-slate-600 dark:text-slate-300'
                        }`}
                      >
                        {ubuntuControl?.connection_mode === 'LAN'
                          ? t('more.ubuntu_conn_mode_lan')
                          : ubuntuControl?.connection_mode === 'WAN'
                            ? t('more.ubuntu_conn_mode_wan')
                            : ubuntuControl?.connection_mode === 'REVOKED'
                              ? t('native_ubuntu.access_revoked')
                              : t('more.ubuntu_conn_mode_local')}
                      </span>
                    </div>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      {t('more.ubuntu_conn_desc')}
                    </p>
                    <div className="space-y-1.5 rounded-xl border border-slate-200/70 bg-white/60 p-3 font-mono text-[11px] dark:border-slate-800 dark:bg-black/20">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-slate-500 dark:text-slate-400">LAN</span>
                        <span className="truncate font-semibold text-slate-900 dark:text-slate-100">
                          {ubuntuControl?.saved_host
                            ? `${ubuntuControl.saved_host}:${ubuntuControl.node_port || 8085}`
                            : t('native_ubuntu.lan_wait')}
                        </span>
                      </div>
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-slate-500 dark:text-slate-400">DNS (WAN)</span>
                        <span className="truncate font-semibold text-slate-900 dark:text-slate-100">
                          {ubuntuControl?.wan_domain || t('native_ubuntu.dns_auto')}
                        </span>
                      </div>
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-slate-500 dark:text-slate-400">Zero-Trust</span>
                        <span className="inline-flex items-center gap-1 font-semibold text-[#1e6b38] dark:text-[#c6f19d]">
                          <ShieldCheck className="h-3.5 w-3.5" />
                          {ubuntuControl?.is_revoked
                            ? t('native_ubuntu.cert_revoked')
                            : ubuntuControl?.has_token
                              ? t('native_ubuntu.cert_ok')
                              : t('native_ubuntu.no_remote_node')}
                        </span>
                      </div>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <input
                        type="text"
                        value={manualHostInput}
                        onChange={(e) => setManualHostInput(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter') {
                            e.preventDefault();
                            void handleUbuntuConnectionAction('set_host');
                          }
                        }}
                        placeholder={t('more.ubuntu_manual_host_placeholder')}
                        className="cockpit-subtile min-h-[38px] flex-1 px-3 font-mono text-xs text-slate-900 placeholder:text-slate-400 dark:text-white"
                      />
                      <button
                        type="button"
                        disabled={Boolean(ubuntuBusyAction)}
                        onClick={() => void handleUbuntuConnectionAction('set_host')}
                        className="cockpit-subtile min-h-[38px] px-3 text-xs font-semibold text-slate-700 hover:text-[#1e6b38] disabled:opacity-50 dark:text-slate-200 dark:hover:text-[#c6f19d] cursor-pointer"
                      >
                        {t('more.ubuntu_manual_connect_btn')}
                      </button>
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-2 pt-1">
                    <button
                      type="button"
                      disabled={Boolean(ubuntuBusyAction)}
                      onClick={() => void handleUbuntuConnectionAction('reconnect')}
                      className="cockpit-btn-accent inline-flex min-h-[40px] items-center gap-1.5 rounded-xl px-4 text-xs font-semibold disabled:opacity-50 cursor-pointer"
                    >
                      <RefreshCw className={`h-3.5 w-3.5 ${ubuntuBusyAction === 'reconnect' ? 'animate-spin' : ''}`} />
                      <span>
                        {ubuntuBusyAction === 'reconnect'
                          ? t('more.ubuntu_reconnecting')
                          : t('more.ubuntu_reconnect_btn')}
                      </span>
                    </button>
                    <button
                      type="button"
                      disabled={Boolean(ubuntuBusyAction)}
                      onClick={() => void handleUbuntuConnectionAction('connect_local')}
                      className="cockpit-subtile inline-flex min-h-[40px] items-center gap-1.5 px-3 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-50 dark:text-slate-200 dark:hover:bg-slate-800 cursor-pointer"
                    >
                      <Globe className="h-3.5 w-3.5" />
                      <span>{t('more.ubuntu_connect_local_btn')}</span>
                    </button>
                    <button
                      type="button"
                      disabled={Boolean(ubuntuBusyAction)}
                      onClick={() => void handleUbuntuConnectionAction('forget')}
                      className="cockpit-subtile inline-flex min-h-[40px] items-center gap-1.5 px-3 text-xs font-semibold text-rose-600 hover:bg-rose-500/10 disabled:opacity-50 dark:text-rose-400 cursor-pointer"
                    >
                      <span>{t('native_ubuntu.forget_conn')}</span>
                    </button>
                  </div>
                </div>

                {/* Tarjeta 2: Nodo local Ubuntu y Accesos rápidos */}
                <div className="cockpit-subtile flex flex-col justify-between gap-4 p-4">
                  <div className="space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <Server className="h-4 w-4 text-sky-600 dark:text-sky-400" />
                        <h3 className="font-display text-sm font-semibold text-slate-900 dark:text-white">
                          {t('more.ubuntu_local_node_title')}
                        </h3>
                      </div>
                      {ubuntuControl?.local_node?.running ? (
                        <span className="cockpit-pill-emerald inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold">
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          <span>{t('more.ubuntu_local_active_badge')}</span>
                        </span>
                      ) : (
                        <span className="cockpit-pill-amber rounded-full px-2.5 py-0.5 text-[11px] font-semibold">
                          {ubuntuControl?.local_node?.installed
                            ? t('native_ubuntu.local_state_installed')
                            : t('more.ubuntu_conn_mode_local')}
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      {t('more.ubuntu_local_node_desc')}
                    </p>
                    {ubuntuControl?.local_node?.lan_url && (
                      <div className="rounded-xl border border-slate-200/70 bg-white/60 px-3 py-2 font-mono text-[11px] text-slate-700 dark:border-slate-800 dark:bg-black/20 dark:text-slate-200">
                        {ubuntuControl.local_node.lan_url}
                      </div>
                    )}
                    <div className="flex flex-wrap items-center gap-2">
                      {!ubuntuControl?.local_node?.running && (
                        <button
                          type="button"
                          disabled={Boolean(ubuntuBusyAction)}
                          onClick={() => void handleUbuntuLocalNodeAction()}
                          className="cockpit-btn-accent inline-flex min-h-[40px] items-center gap-1.5 rounded-xl px-4 text-xs font-semibold disabled:opacity-50 cursor-pointer"
                        >
                          <span>
                            {ubuntuControl?.local_node?.installed
                              ? t('native_ubuntu.start_local_node')
                              : t('native_ubuntu.install_node')}
                          </span>
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => handleSelectSubTab('dex')}
                        className="cockpit-subtile inline-flex min-h-[40px] items-center gap-1.5 px-3 text-xs font-semibold text-slate-700 hover:text-[#1e6b38] dark:text-slate-200 dark:hover:text-[#c6f19d] cursor-pointer"
                      >
                        <Usb className="h-3.5 w-3.5" />
                        <span>{t('more.ubuntu_open_dex')}</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => handleSelectSubTab('updates')}
                        className="cockpit-subtile inline-flex min-h-[40px] items-center gap-1.5 px-3 text-xs font-semibold text-slate-700 hover:text-sky-700 dark:text-slate-200 dark:hover:text-sky-300 cursor-pointer"
                      >
                        <Download className="h-3.5 w-3.5" />
                        <span>{t('more.ubuntu_open_updates')}</span>
                      </button>
                    </div>
                  </div>
                </div>
              </div>

              {/* Tarjeta 3: Ventana sin bordes y Acerca de */}
              <div className="cockpit-subtile flex flex-col gap-4 p-4 lg:flex-row lg:items-center lg:justify-between">
                <div className="space-y-1">
                  <h3 className="font-display text-sm font-semibold text-slate-900 dark:text-white">
                    {t('more.ubuntu_window_title')}
                  </h3>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    {t('more.ubuntu_window_desc')} · {t('more.ubuntu_about_title')}{' '}
                    <span className="font-mono font-semibold text-slate-700 dark:text-slate-200">
                      v{ubuntuControl?.about?.display_version || window.__RECURSOS_UBUNTU_APP_VERSION__ || '—'}
                    </span>{' '}
                    ({t('more.ubuntu_about_license')})
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  <button
                    type="button"
                    onClick={() => sendUbuntuWindowAction('toggle_fullscreen')}
                    className="cockpit-subtile inline-flex min-h-[38px] items-center gap-1.5 px-3 text-xs font-semibold text-slate-700 hover:text-[#1e6b38] dark:text-slate-200 dark:hover:text-[#c6f19d] cursor-pointer"
                  >
                    {ubuntuControl?.window?.is_fullscreen ? (
                      <Minimize2 className="h-3.5 w-3.5" />
                    ) : (
                      <Maximize2 className="h-3.5 w-3.5" />
                    )}
                    <span>
                      {ubuntuControl?.window?.is_fullscreen
                        ? t('more.ubuntu_exit_fullscreen')
                        : t('native_ubuntu.fullscreen')}
                    </span>
                  </button>
                  <button
                    type="button"
                    onClick={() => sendUbuntuWindowAction('minimize')}
                    className="cockpit-subtile inline-flex min-h-[38px] items-center gap-1.5 px-3 text-xs font-semibold text-slate-700 dark:text-slate-200 cursor-pointer"
                  >
                    <Minus className="h-3.5 w-3.5" />
                    <span>{t('more.ubuntu_minimize')}</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => sendUbuntuWindowAction('toggle_maximize')}
                    className="cockpit-subtile inline-flex min-h-[38px] items-center gap-1.5 px-3 text-xs font-semibold text-slate-700 dark:text-slate-200 cursor-pointer"
                  >
                    <Square className="h-3.5 w-3.5" />
                    <span>
                      {ubuntuControl?.window?.is_maximized
                        ? t('more.ubuntu_restore')
                        : t('more.ubuntu_maximize')}
                    </span>
                  </button>
                  <button
                    type="button"
                    onClick={() => sendUbuntuWindowAction('reload')}
                    className="cockpit-subtile inline-flex min-h-[38px] items-center gap-1.5 px-3 text-xs font-semibold text-slate-700 dark:text-slate-200 cursor-pointer"
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                    <span>{t('more.ubuntu_reload_ui')}</span>
                  </button>
                  <a
                    href={ubuntuControl?.about?.repo_url || 'https://github.com/cminewarIA/recursos-ui'}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="cockpit-subtile inline-flex min-h-[38px] items-center gap-1.5 px-3 text-xs font-semibold text-slate-700 hover:text-sky-700 dark:text-slate-200 dark:hover:text-sky-300"
                  >
                    <ExternalLink className="h-3.5 w-3.5" />
                    <span>GitHub</span>
                  </a>
                  <button
                    type="button"
                    onClick={() => sendUbuntuWindowAction('close')}
                    className="cockpit-subtile inline-flex min-h-[38px] items-center gap-1.5 px-3 text-xs font-semibold text-rose-600 hover:bg-rose-500/10 dark:text-rose-400 cursor-pointer"
                  >
                    <X className="h-3.5 w-3.5" />
                    <span>{t('more.ubuntu_close_app')}</span>
                  </button>
                </div>
              </div>
            </div>
          )}
        </section>
      )}

      {/* 4. Pantalla móvil USB (Solo en Ubuntu nativa; en web/Android mensaje pasivo) */}
      {subTab === 'dex' && (
        <section className="cockpit-bento p-5">
          {!isUbuntuNative ? (
            <div className="flex flex-col items-center py-10 text-center">
              <Lock className="h-8 w-8 text-slate-400" />
              <p className="mt-3 text-sm font-medium text-slate-700 dark:text-slate-200">
                {t('more.dex_locked_msg')}
              </p>
            </div>
          ) : (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2 pb-4 border-b border-slate-200/70 dark:border-slate-800">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="font-display text-base font-semibold text-slate-900 dark:text-white">
                      {t('more.dex_title')}
                    </h2>
                    <span className="cockpit-pill-emerald rounded-full px-2.5 py-0.5 text-[11px] font-semibold">
                      {t('more.dex_native_badge')}
                    </span>
                  </div>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    {t('more.dex_desc')}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={loadDex}
                  className="cockpit-subtile inline-flex min-h-[40px] items-center gap-1.5 px-3 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800"
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                  <span>{t('more.scan_usb')}</span>
                </button>
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3 text-xs">
                <label className="block">
                  <span className="text-slate-500 dark:text-slate-400">{t('more.resolution')}</span>
                  <select
                    value={dexResolution}
                    onChange={(e) => setDexResolution(e.target.value)}
                    className="cockpit-subtile mt-1 min-h-[42px] w-full px-3"
                  >
                    <option value="1920x1080">{t('more.res_fhd')}</option>
                    <option value="2560x1440">{t('more.res_qhd')}</option>
                    <option value="1280x720">{t('more.res_hd')}</option>
                  </select>
                </label>
                <label className="block">
                  <span className="text-slate-500 dark:text-slate-400">{t('more.smoothness')}</span>
                  <select
                    value={dexFps}
                    onChange={(e) => setDexFps(Number(e.target.value))}
                    className="cockpit-subtile mt-1 min-h-[42px] w-full px-3"
                  >
                    <option value={60}>{t('more.dex_fps_val', { fps: 60 })}</option>
                    <option value={30}>{t('more.dex_fps_val', { fps: 30 })}</option>
                  </select>
                </label>
                <label className="flex items-center gap-2 pt-5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={dexFullscreen}
                    onChange={(e) => setDexFullscreen(e.target.checked)}
                    className="h-4 w-4 rounded accent-sky-600"
                  />
                  <span className="text-slate-700 dark:text-slate-300">{t('more.fullscreen_opt')}</span>
                </label>
              </div>

              <div className="flex flex-wrap items-center gap-3 pt-2">
                {dexStatus?.session_running ? (
                  <button
                    type="button"
                    onClick={() => handleDexAction(false)}
                    className="cockpit-btn-off min-h-[44px] rounded-xl px-5 text-xs font-semibold transition-colors"
                  >
                    {t('more.stop_projection')}
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={() => handleDexAction(true, dexStatus?.devices?.[0]?.serial)}
                    className="cockpit-btn-accent min-h-[44px] rounded-xl px-5 text-xs font-semibold transition-all"
                  >
                    {t('more.start_projection')}
                  </button>
                )}
              </div>
            </div>
          )}
        </section>
      )}
      </ViewStage>
    </div>
  );
};
