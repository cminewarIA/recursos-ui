import { useCallback, useEffect, useRef, useState } from 'react';
import { AnimatePresence, motion, MotionConfig } from 'motion/react';
import {
  Activity,
  Lock,
  Maximize2,
  Minimize2,
  Minus,
  Moon,
  RefreshCw,
  Search,
  Square,
  Sun,
  X,
} from 'lucide-react';
import { COCKPIT_EASE, COCKPIT_SPRING, ViewStage } from './components/MotionPrimitives';
import { LoginModal } from './components/LoginModal';
import { OverviewView, ExpandChartSpec } from './components/OverviewView';
import { EquipmentView } from './components/EquipmentView';
import { NetworkSecurityView } from './components/NetworkSecurityView';
import { AppsMediaView } from './components/AppsMediaView';
import { MoreView } from './components/MoreView';
import { ExpandedChartModal } from './components/ExpandedChartModal';
import { NavigationSidebar } from './components/NavigationSidebar';
import { GlobalSearchModal } from './components/GlobalSearchModal';
import { MatrixTelemetryBackdrop } from './components/MatrixTelemetryBackdrop';
import { recordProcessCpuSamples } from './components/ProcessCpuSparkline';
import {
  MainTabId,
  MetricsPayload,
  TelemetryHistoryResponse,
  UbuntuNativeControlPayload,
  UbuntuNativeWindowState,
  VersionInfo,
  WifiClient,
} from './types/telemetry';
import {
  apiFetchJson,
  clearStoredToken,
  collectBrowserDeviceTelemetry,
  detectNativeEnvironment,
  sendUbuntuWindowAction,
  setStoredToken,
} from './utils/api';
import { formatCanonicalRoute, normalizeSubTabForView, resolveAppRoute } from './utils/formatters';
import { getCanonicalDisplayVersion, getCanonicalVersion, isRemoteVersionHigher } from './utils/version';
import { useI18n } from './i18n';
import { useThemeCatalog } from './themes';
import { installCockpitScrollContainment } from './utils/scrollContain';

interface ToastState {
  id: number;
  message: string;
  isError: boolean;
}

export function App() {
  const { t } = useI18n();
  const {
    mode: theme,
    setMode: applyTheme,
    isModeLocked,
    activeTheme,
    activeBackdropUrl,
    applyServerAppearance,
    reloadThemesFromServer,
  } = useThemeCatalog();

  const [certState, setCertState] = useState<'checking' | 'certified' | 'locked'>('checking');
  const isAuthenticated = certState === 'certified';
  const [retryingAuth, setRetryingAuth] = useState(false);
  const [unlockingMasterPwd, setUnlockingMasterPwd] = useState(false);
  const [masterPwdError, setMasterPwdError] = useState<string | null>(null);

  const [activeTab, setActiveTab] = useState<MainTabId>(() => {
    if (typeof window !== 'undefined') {
      const qView = new URLSearchParams(window.location.search).get('view');
      return resolveAppRoute(qView || window.location.pathname).view;
    }
    return 'inicio';
  });
  const [subTabHint, setSubTabHint] = useState<string | undefined>(() => {
    if (typeof window !== 'undefined') {
      const qView = new URLSearchParams(window.location.search).get('view');
      return resolveAppRoute(qView || window.location.pathname).subTab;
    }
    return undefined;
  });
  const [navTick, setNavTick] = useState(0);
  const [searchModalOpen, setSearchModalOpen] = useState(false);
  const { isUbuntuNative } = detectNativeEnvironment();
  const [ubuntuWindowState, setUbuntuWindowState] = useState<UbuntuNativeWindowState>(() =>
    typeof window !== 'undefined' && window.__RECURSOS_WINDOW_STATE__
      ? window.__RECURSOS_WINDOW_STATE__
      : { is_fullscreen: true, is_maximized: false }
  );
  const [ubuntuConnMode, setUbuntuConnMode] = useState<string>(() =>
    typeof window !== 'undefined' ? String(window.__RECURSOS_CONN_MODE__ || 'LOCAL') : 'LOCAL'
  );
  const [ubuntuNodeUrl, setUbuntuNodeUrl] = useState<string>(() =>
    typeof window !== 'undefined' ? String(window.__RECURSOS_NODE_URL__ || '') : ''
  );

  // Sync window state & connection mode exclusively inside Ubuntu native GTK3+WebKit2 shell
  useEffect(() => {
    if (!isUbuntuNative) return;
    const onWinState = (ev: Event) => {
      const detail = (ev as CustomEvent<UbuntuNativeWindowState>).detail;
      if (detail) setUbuntuWindowState(detail);
    };
    const onConnState = (ev: Event) => {
      const detail = (ev as CustomEvent<{ mode?: string; url?: string }>).detail;
      if (detail?.mode) setUbuntuConnMode(detail.mode);
      if (detail?.url !== undefined) setUbuntuNodeUrl(detail.url);
    };
    window.addEventListener('recursos-ubuntu-window-state', onWinState);
    window.addEventListener('recursos-ubuntu-state-changed', onConnState);
    void apiFetchJson<UbuntuNativeControlPayload>('/api/native/ubuntu-control').then((res) => {
      if (res.ok && res.data) {
        if (res.data.window) setUbuntuWindowState(res.data.window);
        if (res.data.connection_mode) setUbuntuConnMode(res.data.connection_mode);
        if (res.data.active_url !== undefined) setUbuntuNodeUrl(res.data.active_url);
      }
    });
    return () => {
      window.removeEventListener('recursos-ubuntu-window-state', onWinState);
      window.removeEventListener('recursos-ubuntu-state-changed', onConnState);
    };
  }, [isUbuntuNative]);

  // Global Ctrl+K / Cmd+K quick search shortcut (only when certified)
  useEffect(() => {
    if (certState !== 'certified') return;
    const handleGlobalKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setSearchModalOpen((prev) => !prev);
      }
    };
    window.addEventListener('keydown', handleGlobalKey);
    return () => window.removeEventListener('keydown', handleGlobalKey);
  }, [certState]);

  // Bidirectional browser Back / Forward (popstate) sync for independent submenu pages
  useEffect(() => {
    const onPopState = () => {
      const qView = new URLSearchParams(window.location.search).get('view');
      const resolved = resolveAppRoute(qView || window.location.pathname);
      setActiveTab(resolved.view);
      setSubTabHint(resolved.subTab);
      setNavTick((tVal) => tVal + 1);
    };
    window.addEventListener('popstate', onPopState);
    return () => window.removeEventListener('popstate', onPopState);
  }, []);

  const [metrics, setMetrics] = useState<MetricsPayload | null>(null);
  const [versionInfo, setVersionInfo] = useState<VersionInfo | null>(null);
  const [updateAvailable, setUpdateAvailable] = useState<boolean>(false);
  const [loading, setLoading] = useState(true);
  const [connError, setConnError] = useState<string | null>(null);
  const [logoBroken, setLogoBroken] = useState(false);

  const [netHistory24h, setNetHistory24h] = useState<TelemetryHistoryResponse | null>(null);
  const [netHistoryLoading, setNetHistoryLoading] = useState<boolean>(true);
  const [netHistoryError, setNetHistoryError] = useState<boolean>(false);
  const netHistorySeqRef = useRef(0);
  const didRegisterCertifiedRef = useRef(false);
  const metricsInFlightRef = useRef(false);
  const metricsSeqRef = useRef(0);

  const [expandedChart, setExpandedChart] = useState<ExpandChartSpec | null>(null);
  const [pendingMac, setPendingMac] = useState<string | null>(null);
  const [pendingServiceTarget, setPendingServiceTarget] = useState<string | null>(null);
  const [confirmShutdownClient, setConfirmShutdownClient] = useState<WifiClient | null>(null);
  const [toast, setToast] = useState<ToastState | null>(null);

  const notify = useCallback((message: string, isError = false) => {
    const id = Date.now();
    setToast({ id, message, isError });
    setTimeout(() => {
      setToast((cur) => (cur?.id === id ? null : cur));
    }, 3600);
  }, []);

  const purgeSensitiveState = useCallback(() => {
    setMetrics(null);
    setNetHistory24h(null);
    setVersionInfo(null);
    setUpdateAvailable(false);
    setExpandedChart(null);
    setSearchModalOpen(false);
    setConfirmShutdownClient(null);
    didRegisterCertifiedRef.current = false;
  }, []);

  // Fetch telemetry with strict Zero-Trust LAN gate
  const fetchMetrics = useCallback(async (force = false) => {
    if (metricsInFlightRef.current && !force) return;
    metricsInFlightRef.current = true;
    const reqSeq = ++metricsSeqRef.current;
    try {
      const res = await apiFetchJson<MetricsPayload>('/api/metrics');
      if (reqSeq !== metricsSeqRef.current) return;
      setLoading(false);
      if (res.ok && res.data) {
        if (res.data.auth_status?.is_trusted === false) {
          purgeSensitiveState();
          clearStoredToken();
          setCertState('locked');
          setConnError(t('status.verify_lan_required'));
          return;
        }
        recordProcessCpuSamples(res.data.system_processes);
        setMetrics(res.data);
        if (res.data.ui_appearance) {
          applyServerAppearance(res.data.ui_appearance as Parameters<typeof applyServerAppearance>[0]);
        }
        setCertState('certified');
        setConnError(null);
        if (res.data.auth_status?.token) {
          setStoredToken(res.data.auth_status.token);
        }
      } else if (res.status === 401 || res.status === 403) {
        purgeSensitiveState();
        clearStoredToken();
        setCertState('locked');
        setConnError(t('status.verify_lan_required'));
      } else {
        setConnError(t('status.reconnecting_server'));
      }
    } finally {
      if (reqSeq === metricsSeqRef.current) {
        metricsInFlightRef.current = false;
      }
    }
  }, [applyServerAppearance, purgeSensitiveState, t]);

  const handleRetryLanVerification = useCallback(async () => {
    setRetryingAuth(true);
    setMasterPwdError(null);
    try {
      const authRes = await apiFetchJson<{ is_trusted?: boolean; is_local?: boolean; token?: string }>(
        '/api/auth/status'
      );
      if (authRes.ok && authRes.data?.is_trusted) {
        if (authRes.data.token) setStoredToken(authRes.data.token);
        await fetchMetrics();
      } else {
        purgeSensitiveState();
        setCertState('locked');
        setConnError(t('status.verify_lan_required'));
      }
    } finally {
      setRetryingAuth(false);
    }
  }, [fetchMetrics, purgeSensitiveState, t]);

  const handleUnlockWithMasterPassword = useCallback(
    async (rawPassword: string): Promise<boolean> => {
      const pwd = rawPassword.trim();
      if (!pwd || unlockingMasterPwd) return false;
      setUnlockingMasterPwd(true);
      setMasterPwdError(null);
      try {
        const telemetry = await collectBrowserDeviceTelemetry(getCanonicalVersion());
        const res = await apiFetchJson<{ success?: boolean; token?: string; status?: string }>('/api/auth/unlock', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ key: pwd, device_telemetry: telemetry }),
        });
        if (res.ok && res.data?.success) {
          if (res.data.token) {
            setStoredToken(res.data.token);
          }
          setMasterPwdError(null);
          await fetchMetrics();
          return true;
        } else if (res.status === 429 || res.data?.status === 'locked_out') {
          setMasterPwdError(t('lock.master_pwd_locked'));
        } else {
          setMasterPwdError(t('lock.master_pwd_invalid'));
        }
        return false;
      } catch {
        setMasterPwdError(t('lock.master_pwd_invalid'));
        return false;
      } finally {
        setUnlockingMasterPwd(false);
      }
    },
    [fetchMetrics, t, unlockingMasterPwd]
  );

  useEffect(() => {
    const isPaused = () =>
      (typeof document !== 'undefined' && document.hidden) ||
      Boolean((window as unknown as { __RECURSOS_PAUSED__?: boolean }).__RECURSOS_PAUSED__);

    const syncDomPauseAttr = () => {
      if (typeof document !== 'undefined') {
        if (isPaused()) {
          document.documentElement.setAttribute('data-paused', 'true');
        } else {
          document.documentElement.removeAttribute('data-paused');
        }
      }
    };

    syncDomPauseAttr();
    if (!isPaused()) {
      void fetchMetrics();
    }

    const pollIntervalMs = certState === 'locked' ? 10000 : 1500;
    const timer = setInterval(() => {
      if (!isPaused()) {
        if (certState === 'locked') {
          void apiFetchJson<{ is_trusted?: boolean; token?: string }>('/api/auth/status').then((authRes) => {
            if (authRes.ok && authRes.data?.is_trusted) {
              if (authRes.data.token) setStoredToken(authRes.data.token);
              void fetchMetrics();
            }
          });
        } else {
          void fetchMetrics();
        }
      }
    }, pollIntervalMs);

    const onVisibilityOrPause = () => {
      syncDomPauseAttr();
      if (!isPaused()) {
        if (certState === 'locked') {
          void apiFetchJson<{ is_trusted?: boolean; token?: string }>('/api/auth/status').then((authRes) => {
            if (authRes.ok && authRes.data?.is_trusted) {
              if (authRes.data.token) setStoredToken(authRes.data.token);
              void fetchMetrics();
            }
          });
        } else {
          void fetchMetrics();
        }
      }
    };

    document.addEventListener('visibilitychange', onVisibilityOrPause);
    window.addEventListener('recursos-visibility', onVisibilityOrPause);
    return () => {
      clearInterval(timer);
      document.removeEventListener('visibilitychange', onVisibilityOrPause);
      window.removeEventListener('recursos-visibility', onVisibilityOrPause);
    };
  }, [certState, fetchMetrics]);

  // Native bridge helpers (Ubuntu WebKit2 / Android WebView)
  useEffect(() => {
    window.switchView = (viewName: string) => {
      const resolved = resolveAppRoute(viewName);
      setActiveTab(resolved.view);
      setSubTabHint(resolved.subTab);
      setNavTick((tVal) => tVal + 1);
      if (typeof window !== 'undefined' && window.history?.replaceState) {
        const targetPath = formatCanonicalRoute(resolved.view, resolved.subTab);
        if (window.location.pathname !== targetPath) {
          window.history.replaceState({ tab: resolved.view, sub: resolved.subTab }, '', targetPath);
        }
      }
    };

    window.injectNativeSession = (token: string, telemetry?: Record<string, unknown>) => {
      if (token) setStoredToken(token);
      if (telemetry) {
        window.__RECURSOS_DEVICE_TELEMETRY__ = telemetry;
        void apiFetchJson<{ token?: string }>('/api/auth/register-device', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ device_telemetry: telemetry }),
        }).then((res) => {
          if (res.ok && res.data?.token) {
            setStoredToken(res.data.token);
          }
        });
      }
      if (detectNativeEnvironment().isAndroidTv) {
        document.documentElement.setAttribute('data-tv', 'true');
      }
      void fetchMetrics();
    };
  }, [fetchMetrics]);

  // Android TV / D-Pad smooth scroll-to-focus helper & attribute sync
  useEffect(() => {
    const syncTvAttr = () => {
      if (detectNativeEnvironment().isAndroidTv) {
        document.documentElement.setAttribute('data-tv', 'true');
      }
    };
    syncTvAttr();
    const handleFocusIn = (ev: FocusEvent) => {
      if (document.documentElement.getAttribute('data-tv') !== 'true') return;
      const target = ev.target as HTMLElement | null;
      if (target && typeof target.scrollIntoView === 'function') {
        target.scrollIntoView({ behavior: 'smooth', block: 'nearest', inline: 'nearest' });
      }
    };
    document.addEventListener('focusin', handleFocusIn, { passive: true });
    return () => document.removeEventListener('focusin', handleFocusIn);
  }, []);

  // Close shutdown confirmation dialog on Escape
  useEffect(() => {
    if (!confirmShutdownClient) return;
    const onKeyDown = (ev: KeyboardEvent) => {
      if (ev.key === 'Escape') setConfirmShutdownClient(null);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [confirmShutdownClient]);

  // Lock background viewport when modals open & add elastic jelly overscroll physics on modals/popovers
  useEffect(() => {
    return installCockpitScrollContainment();
  }, []);

  // Register enriched browser/native telemetry & reload themes ONLY once certified
  useEffect(() => {
    if (certState !== 'certified' || didRegisterCertifiedRef.current) return;
    didRegisterCertifiedRef.current = true;
    const env = detectNativeEnvironment();
    if (env.isAndroidTv) {
      document.documentElement.setAttribute('data-tv', 'true');
    }
    void reloadThemesFromServer();
    void collectBrowserDeviceTelemetry(getCanonicalVersion()).then((payload) => {
      void apiFetchJson<{ token?: string }>('/api/auth/register-device', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ device_telemetry: payload }),
      }).then((res) => {
        if (res.ok && res.data?.token) {
          setStoredToken(res.data.token);
        }
      });
    });
  }, [certState, reloadThemesFromServer]);

  const handleVersionChange = useCallback((nextVer: VersionInfo) => {
    setVersionInfo(nextVer);
    setUpdateAvailable(isRemoteVersionHigher(nextVer));
  }, []);

  // Fetch /api/version only when certified
  const refreshVersionInfo = useCallback(async () => {
    if (certState !== 'certified') return;
    const res = await apiFetchJson<VersionInfo>('/api/version');
    if (res.ok && res.data) {
      handleVersionChange(res.data);
    }
  }, [certState, handleVersionChange]);

  useEffect(() => {
    if (certState !== 'certified') return;
    void refreshVersionInfo();
    const timerId = window.setInterval(() => {
      if (typeof document === 'undefined' || !document.hidden) {
        void refreshVersionInfo();
      }
    }, 300000);
    return () => window.clearInterval(timerId);
  }, [certState, refreshVersionInfo]);

  useEffect(() => {
    if (typeof window !== 'undefined' && window.history?.replaceState) {
      const targetPath = formatCanonicalRoute(activeTab, subTabHint);
      if (window.location.pathname !== targetPath && window.location.pathname !== '/' && !window.location.pathname.startsWith('/manual')) {
        window.history.replaceState({ tab: activeTab, sub: subTabHint }, '', targetPath);
      }
    }
    // Solo al montar para normalizar alias de URL iniciales (p.ej. /red/speedtest -> /red/testdevelocidad)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const metricsCurrentVersion = metrics?.version_info?.current_version;
  const metricsVersionInfoRef = useRef(metrics?.version_info);
  metricsVersionInfoRef.current = metrics?.version_info;
  useEffect(() => {
    if (certState !== 'certified' || !metricsCurrentVersion) return;
    if (!versionInfo) {
      setUpdateAvailable(isRemoteVersionHigher(metricsVersionInfoRef.current));
      return;
    }
    if (metricsCurrentVersion !== versionInfo.current_version && !versionInfo.ubuntu_native_bridge) {
      void refreshVersionInfo();
    }
  }, [certState, metricsCurrentVersion, versionInfo, refreshVersionInfo]);

  // Fetch 24h persistent network traffic history ONLY when certified
  const fetchNetworkHistory24h = useCallback(async (showSpinner = false) => {
    if (certState !== 'certified') return;
    const seq = ++netHistorySeqRef.current;
    if (showSpinner) {
      setNetHistoryLoading(true);
    }
    const res = await apiFetchJson<TelemetryHistoryResponse>('/api/metrics/history?window_sec=86400&limit=288');
    if (seq !== netHistorySeqRef.current) return;
    if (res.ok && res.data?.ok) {
      setNetHistory24h(res.data);
      setNetHistoryError(false);
    } else {
      setNetHistoryError(true);
    }
    setNetHistoryLoading(false);
  }, [certState]);

  useEffect(() => {
    if (certState !== 'certified') return;
    const isPaused = () =>
      (typeof document !== 'undefined' && document.hidden) ||
      Boolean((window as unknown as { __RECURSOS_PAUSED__?: boolean }).__RECURSOS_PAUSED__);

    void fetchNetworkHistory24h(true);
    const intervalId = window.setInterval(() => {
      if (!isPaused()) {
        void fetchNetworkHistory24h(false);
      }
    }, 30000);
    return () => window.clearInterval(intervalId);
  }, [certState, fetchNetworkHistory24h]);

  const navigateTo = useCallback((tab: MainTabId, sub?: string) => {
    const normalizedSub = normalizeSubTabForView(tab, sub);
    setActiveTab(tab);
    setSubTabHint(normalizedSub);
    setNavTick((tVal) => tVal + 1);
    if (typeof window !== 'undefined' && window.history?.pushState) {
      const targetPath = formatCanonicalRoute(tab, normalizedSub);
      if (window.location.pathname !== targetPath) {
        window.history.pushState({ tab, sub: normalizedSub }, '', targetPath);
      }
    }
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }, []);

  const handleSubTabChange = useCallback((tab: MainTabId, sub: string) => {
    const normalizedSub = normalizeSubTabForView(tab, sub);
    setSubTabHint(normalizedSub);
    if (typeof window !== 'undefined' && window.history?.pushState) {
      const targetPath = formatCanonicalRoute(tab, normalizedSub);
      if (window.location.pathname !== targetPath) {
        window.history.pushState({ tab, sub: normalizedSub }, '', targetPath);
      }
    }
  }, []);

  // Keep browser document.title synced with the active independent page route
  useEffect(() => {
    if (typeof document === 'undefined') return;
    const routePath = formatCanonicalRoute(activeTab, subTabHint);
    const baseTitle = t('app.brand');
    document.title = routePath === '/' ? baseTitle : `${baseTitle} · ${routePath}`;
  }, [activeTab, subTabHint, t]);

  const executePowerAction = useCallback(
    async (action: 'wake' | 'shutdown', client: WifiClient) => {
      const macKey = client.mac || client.ip || 'dev';
      setPendingMac(macKey);
      const endpoint = action === 'wake' ? '/api/wol/wake' : '/api/wol/shutdown';
      const res = await apiFetchJson<{ success?: boolean; message?: string; error?: string }>(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          mac: client.mac || '',
          ip: client.ip || '',
          name: client.name || client.hostname || client.ip || t('overview.device_fallback'),
        }),
      });
      setPendingMac(null);
      if (res.ok && res.data?.success !== false) {
        notify(
          res.data?.message ||
            (action === 'wake' ? t('status.wake_sent') : t('status.sleep_sent'))
        );
      } else {
        notify(res.data?.error || res.error || t('status.signal_error'), true);
      }
    },
    [notify, t]
  );

  const handlePowerClick = useCallback(
    (action: 'wake' | 'shutdown', client: WifiClient) => {
      if (action === 'shutdown') {
        setConfirmShutdownClient(client);
        return;
      }
      void executePowerAction('wake', client);
    },
    [executePowerAction]
  );

  const handleServiceAction = useCallback(
    async (type: 'docker' | 'systemd', target: string, action: 'start' | 'restart' | 'stop') => {
      setPendingServiceTarget(target);
      const res = await apiFetchJson<{ message?: string; error?: string }>('/api/service/action', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ type, target, action }),
      });
      setPendingServiceTarget(null);
      if (res.ok) {
        notify(res.data?.message || t('status.action_sent'));
        setTimeout(() => void fetchMetrics(), 900);
      } else {
        notify(res.data?.error || res.error || t('status.action_error'), true);
      }
    },
    [fetchMetrics, notify, t]
  );

  const activeVersionInfo = versionInfo ?? metrics?.version_info;
  const displayVersion = getCanonicalDisplayVersion(activeVersionInfo);
  const remoteDisplayVersion = activeVersionInfo?.remote_version
    ? getCanonicalDisplayVersion({
        current_version: activeVersionInfo.remote_version,
        display_version: activeVersionInfo.remote_display_version,
      })
    : displayVersion;
  const topbarErrors = Number(
    metrics?.system_errors_summary?.total_errors ?? metrics?.system_errors_summary?.total ?? 0
  );
  const cpuNow = Number(metrics?.cpu?.usage_percent ?? 0);
  const ramNow = Number(metrics?.ram?.percent ?? 0);
  const isHealthy = !connError && topbarErrors === 0 && cpuNow < 88 && ramNow < 90;

  const currentRoutePath = formatCanonicalRoute(activeTab, subTabHint);

  // Strict Zero-Trust Gate: render ZERO system data, navigation, hostname, or metrics until certified on LAN
  if (certState === 'checking') {
    return (
      <MotionConfig reducedMotion="user">
        <div className="flex min-h-dvh items-center justify-center bg-[var(--bg-canvas)] px-4 text-[var(--text-primary)]">
          <div className="cockpit-bento flex w-full max-w-sm flex-col items-center gap-4 p-7 text-center">
            {!logoBroken ? (
              <img
                src="/recursos-cockpit.png"
                alt={t('app.brand_alt')}
                onError={() => setLogoBroken(true)}
                className="h-14 w-14 object-contain"
              />
            ) : (
              <div className="flex h-14 w-14 items-center justify-center rounded-2xl border border-[#9bd86b] bg-[#e5f8d3] text-[#144d23] dark:border-[#c6f19d]/25 dark:bg-[#0f1f10] dark:text-[#c6f19d]">
                <Lock className="h-6 w-6" />
              </div>
            )}
            <div className="space-y-1">
              <h1 className="font-display text-base font-bold tracking-tight text-slate-900 dark:text-[#f5f4f2]">
                {t('app.brand')}
              </h1>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                {connError || t('lock.checking')}
              </p>
            </div>
            <RefreshCw className="h-4 w-4 animate-spin text-[#1e6b38] dark:text-[#c6f19d]" />
          </div>
        </div>
      </MotionConfig>
    );
  }

  if (!isAuthenticated) {
    return (
      <MotionConfig reducedMotion="user">
        <LoginModal
          onSubmitMasterPassword={handleUnlockWithMasterPassword}
          onRetryLanVerification={handleRetryLanVerification}
          unlockingMasterPwd={unlockingMasterPwd}
          retryingAuth={retryingAuth}
          errorMessage={masterPwdError}
          onClearError={() => setMasterPwdError(null)}
        />
      </MotionConfig>
    );
  }

  return (
    <MotionConfig reducedMotion="user">
      <div className="cockpit-stage-wrap relative min-h-dvh text-[var(--text-primary)] pb-[clamp(5rem,12dvh,7.25rem)] transition-[padding] duration-200">
        <MatrixTelemetryBackdrop
          metrics={metrics}
          effect={activeTheme.backgroundEffect}
          backdropUrl={activeBackdropUrl}
          backdropConfig={activeTheme.backdrop}
          mode={theme}
        />
        <div id="cockpit-scroll-stage" data-cockpit-jelly-stage="true" className="relative z-10">
          {/* Clean Editorial Top Header: Brand + Route · Quick Search (Ctrl+K) · Health & Theme */}
          <motion.div
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.38, ease: COCKPIT_EASE }}
            className="cockpit-shell pt-[clamp(0.5rem,1.4dvh,1.1rem)]"
          >
          <header className="cockpit-topbar flex flex-wrap items-center justify-between gap-[clamp(0.5rem,1.5vw,1rem)] px-[clamp(0.75rem,1.6vw,1.25rem)] py-[clamp(0.45rem,0.9dvh,0.7rem)]">
            {/* Zone 1: Brand with CMineWar emblem & current independent route */}
            <motion.button
              type="button"
              onClick={() => navigateTo('inicio')}
              className="flex min-w-0 items-center gap-[clamp(0.55rem,1.2vw,0.9rem)] text-left cursor-pointer"
            >
              {!logoBroken ? (
                <img
                  src="/recursos-cockpit.png"
                  alt={t('app.brand_alt')}
                  onError={() => setLogoBroken(true)}
                  className="h-[clamp(2.25rem,min(5vw,7.5dvh),3.25rem)] w-[clamp(2.25rem,min(5vw,7.5dvh),3.25rem)] shrink-0 object-contain drop-shadow-[0_4px_12px_rgba(30,107,56,0.22)] dark:drop-shadow-[0_4px_16px_rgba(198,241,157,0.28)]"
                />
              ) : (
                <div className="flex h-[clamp(2.25rem,min(5vw,7.5dvh),3.25rem)] w-[clamp(2.25rem,min(5vw,7.5dvh),3.25rem)] shrink-0 items-center justify-center rounded-xl border border-[#9bd86b] bg-[#e5f8d3] text-[#144d23] dark:border-[#c6f19d]/25 dark:bg-[#0f1f10] dark:text-[#c6f19d]">
                  <Activity className="h-5 w-5" />
                </div>
              )}
              <div className="min-w-0 leading-tight">
                <span className="block truncate font-display text-[clamp(1rem,1.15vw+0.55rem,1.35rem)] font-bold tracking-tight text-slate-900 dark:text-[#f5f4f2]">
                  {t('app.brand')}
                </span>
                <span className="mt-0.5 block truncate font-mono text-[clamp(0.625rem,0.45vw+0.42rem,0.72rem)] tracking-[0.04em] text-slate-500 dark:text-slate-400">
                  {metrics?.system?.hostname || t('app.cockpit_fallback')} · {currentRoutePath}
                </span>
              </div>
            </motion.button>

            {/* Zone 2: Global Quick Search Trigger (Ctrl+K) */}
            <button
              type="button"
              onClick={() => setSearchModalOpen(true)}
              aria-label={t('search.quick_search')}
              className="cockpit-subtile hidden md:flex items-center justify-between gap-4 min-h-[38px] w-[clamp(210px,24vw,340px)] px-3.5 text-xs text-slate-500 transition-colors hover:border-[#1e6b38]/40 hover:text-slate-900 dark:text-slate-400 dark:hover:border-[#c6f19d]/40 dark:hover:text-[#f5f4f2] cursor-pointer"
            >
              <span className="inline-flex items-center gap-2 truncate">
                <Search className="h-3.5 w-3.5 shrink-0 text-slate-400" />
                <span className="truncate">{t('search.quick_search')}</span>
              </span>
              <kbd className="shrink-0 rounded border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/80 px-1.5 py-0.5 font-mono text-[10px] text-slate-400">
                Ctrl K
              </kbd>
            </button>

            {/* Zone 3: Mobile Search + Live Health + Quick Theme + Version */}
            <div className="flex items-center gap-2 shrink-0">
              <motion.button
                type="button"
                aria-label={t('search.quick_search')}
                onClick={() => setSearchModalOpen(true)}
                className="cockpit-subtile flex md:hidden min-h-[36px] min-w-[36px] items-center justify-center text-slate-700 transition-colors hover:border-[#1e6b38]/40 hover:text-[#1e6b38] dark:text-slate-200 dark:hover:border-[#c6f19d]/40 dark:hover:text-[#c6f19d] cursor-pointer"
              >
                <Search className="h-4 w-4" />
              </motion.button>
              <motion.button
                type="button"
                onClick={() => navigateTo(topbarErrors > 0 ? 'mas' : 'inicio', topbarErrors > 0 ? 'logs' : undefined)}
                className={`hidden sm:inline-flex min-h-[36px] items-center gap-1.5 rounded-lg px-3 py-1 font-mono text-[11px] font-semibold tracking-[0.03em] transition-colors whitespace-nowrap cursor-pointer ${
                  connError || topbarErrors > 0 ? 'cockpit-pill-amber' : 'cockpit-pill-emerald'
                }`}
              >
                <span
                  className={`h-2 w-2 rounded-full ${
                    connError || topbarErrors > 0
                      ? 'bg-amber-500 text-amber-500'
                      : 'bg-[#1e6b38] dark:bg-[#c6f19d] text-[#1e6b38] dark:text-[#c6f19d] cockpit-live-dot cockpit-live-ring'
                  }`}
                />
                <span>
                  {connError
                    ? t('status.reconnecting')
                    : topbarErrors > 0
                      ? `${topbarErrors} ${topbarErrors === 1 ? t('status.notice_single') : t('status.notice_plural')}`
                      : isHealthy
                        ? t('status.healthy')
                        : t('status.high_load')}
                </span>
              </motion.button>

              <motion.button
                type="button"
                disabled={isModeLocked}
                title={
                  isModeLocked
                    ? t('themes.locked_atmosphere_hint')
                    : theme === 'dark'
                      ? t('app.toggle_to_light')
                      : t('app.toggle_to_dark')
                }
                aria-label={
                  isModeLocked
                    ? t('themes.locked_atmosphere_hint')
                    : theme === 'dark'
                      ? t('app.toggle_to_light')
                      : t('app.toggle_to_dark')
                }
                onClick={() => {
                  if (!isModeLocked) applyTheme(theme === 'dark' ? 'light' : 'dark');
                }}
                className={`cockpit-subtile flex min-h-[36px] min-w-[36px] items-center justify-center text-slate-700 transition-colors dark:text-slate-200 ${
                  isModeLocked
                    ? 'opacity-45 cursor-not-allowed'
                    : 'hover:border-[#1e6b38]/40 hover:text-[#1e6b38] dark:hover:border-[#c6f19d]/40 dark:hover:text-[#c6f19d] cursor-pointer'
                }`}
              >
                <AnimatePresence mode="wait" initial={false}>
                  <motion.span
                    key={theme}
                    initial={{ opacity: 0, rotate: -45, scale: 0.7 }}
                    animate={{ opacity: 1, rotate: 0, scale: 1 }}
                    exit={{ opacity: 0, rotate: 45, scale: 0.7 }}
                    transition={{ duration: 0.2 }}
                    className="inline-flex"
                  >
                    {theme === 'dark' ? (
                      <Sun className="h-4 w-4 text-[var(--accent)]" />
                    ) : (
                      <Moon className="h-4 w-4 text-[var(--text-primary)]" />
                    )}
                  </motion.span>
                </AnimatePresence>
              </motion.button>

              <motion.button
                type="button"
                onClick={() => navigateTo('mas', 'updates')}
                title={
                  updateAvailable
                    ? t('more.new_version_available', { ver: remoteDisplayVersion })
                    : `v${displayVersion}`
                }
                aria-label={
                  updateAvailable
                    ? t('more.new_version_available', { ver: remoteDisplayVersion })
                    : `v${displayVersion}`
                }
                className={`${
                  updateAvailable ? 'cockpit-pill-lime' : 'cockpit-subtile text-slate-800 dark:text-[#f5f4f2]'
                } inline-flex min-h-[36px] items-center gap-1.5 rounded-lg px-2.5 py-1 font-mono text-[11px] font-bold tabular-nums transition-opacity hover:opacity-90 whitespace-nowrap cursor-pointer`}
              >
                <span
                  className={`h-2 w-2 rounded-[3px] ${
                    updateAvailable
                      ? 'bg-[#0f1f10] cockpit-live-dot'
                      : 'bg-[#1e6b38] dark:bg-[#c6f19d] ring-1 ring-[#0f1f10]/15 dark:ring-[#0f1f10]/20'
                  }`}
                />
                <span>v{displayVersion}</span>
              </motion.button>

              {/* Controles nativos de escritorio (exclusivos de la App Nativa Ubuntu) */}
              {isUbuntuNative && (
                <>
                  <span aria-hidden="true" className="mx-0.5 hidden sm:inline-block h-5 w-px bg-slate-200/80 dark:bg-slate-700/70" />
                  <motion.button
                    type="button"
                    data-testid="ubuntu-conn-pill"
                    onClick={() => navigateTo('mas', 'ubuntu')}
                    title={ubuntuNodeUrl && ubuntuNodeUrl !== 'local' ? `${ubuntuConnMode} · ${ubuntuNodeUrl}` : ubuntuConnMode}
                    aria-label={t('more.subtabs.ubuntu')}
                    className={`hidden md:inline-flex min-h-[36px] items-center gap-1.5 rounded-lg px-2.5 py-1 font-mono text-[10.5px] font-bold tracking-[0.04em] cursor-pointer ${
                      ubuntuConnMode === 'REVOKED'
                        ? 'cockpit-pill-amber'
                        : ubuntuConnMode === 'WAN'
                          ? 'cockpit-pill-cyan'
                          : ubuntuConnMode === 'LAN'
                            ? 'cockpit-pill-emerald'
                            : 'cockpit-subtile text-slate-600 dark:text-slate-300'
                    }`}
                  >
                    <span>{ubuntuConnMode || 'LOCAL'}</span>
                  </motion.button>
                  <button
                    type="button"
                    data-testid="ubuntu-win-minimize"
                    onClick={() => sendUbuntuWindowAction('minimize')}
                    title={t('more.ubuntu_minimize')}
                    aria-label={t('more.ubuntu_minimize')}
                    className="cockpit-subtile flex min-h-[36px] min-w-[36px] items-center justify-center text-slate-600 transition-colors hover:border-[#1e6b38]/40 hover:text-slate-900 dark:text-slate-300 dark:hover:border-[#c6f19d]/40 dark:hover:text-white cursor-pointer"
                  >
                    <Minus className="h-3.5 w-3.5" />
                  </button>
                  {!ubuntuWindowState.is_fullscreen && (
                    <button
                      type="button"
                      data-testid="ubuntu-win-maximize"
                      onClick={() => sendUbuntuWindowAction('toggle_maximize')}
                      title={ubuntuWindowState.is_maximized ? t('more.ubuntu_restore') : t('more.ubuntu_maximize')}
                      aria-label={ubuntuWindowState.is_maximized ? t('more.ubuntu_restore') : t('more.ubuntu_maximize')}
                      className="cockpit-subtile flex min-h-[36px] min-w-[36px] items-center justify-center text-slate-600 transition-colors hover:border-[#1e6b38]/40 hover:text-slate-900 dark:text-slate-300 dark:hover:border-[#c6f19d]/40 dark:hover:text-white cursor-pointer"
                    >
                      <Square className="h-3.5 w-3.5" />
                    </button>
                  )}
                  <button
                    type="button"
                    data-testid="ubuntu-win-fullscreen"
                    onClick={() => sendUbuntuWindowAction('toggle_fullscreen')}
                    title={t('native_ubuntu.fullscreen_tip')}
                    aria-label={ubuntuWindowState.is_fullscreen ? t('more.ubuntu_exit_fullscreen') : t('native_ubuntu.fullscreen')}
                    className="cockpit-subtile flex min-h-[36px] min-w-[36px] items-center justify-center text-slate-600 transition-colors hover:border-[#1e6b38]/40 hover:text-[#1e6b38] dark:text-slate-300 dark:hover:border-[#c6f19d]/40 dark:hover:text-[#c6f19d] cursor-pointer"
                  >
                    {ubuntuWindowState.is_fullscreen ? (
                      <Minimize2 className="h-3.5 w-3.5" />
                    ) : (
                      <Maximize2 className="h-3.5 w-3.5" />
                    )}
                  </button>
                  <button
                    type="button"
                    data-testid="ubuntu-win-close"
                    onClick={() => sendUbuntuWindowAction('close')}
                    title={t('more.ubuntu_close_app')}
                    aria-label={t('more.ubuntu_close_app')}
                    className="cockpit-subtile flex min-h-[36px] min-w-[36px] items-center justify-center text-slate-600 transition-colors hover:border-rose-500/50 hover:bg-rose-500/15 hover:text-rose-600 dark:text-slate-300 dark:hover:border-rose-400/50 dark:hover:text-rose-400 cursor-pointer"
                  >
                    <X className="h-4 w-4" />
                  </button>
                </>
              )}
            </div>
          </header>
          {/* Top-bar / Top-tabs desktop navigation (GTA III, GTA IV, GTA V) */}
          <NavigationSidebar activeTab={activeTab} onNavigate={navigateTo} placement="top-inline" />
        </motion.div>

        {/* Main Content Container */}
        <main className="cockpit-shell py-[clamp(0.5rem,1.6dvh,1.25rem)]">
          <AnimatePresence>
            {connError && (
              <motion.div
                initial={{ opacity: 0, y: -8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -8 }}
                className="cockpit-pill-amber mb-4 rounded-xl px-4 py-3 text-xs font-medium"
              >
                {connError}
              </motion.div>
            )}
          </AnimatePresence>

          {loading && !metrics ? (
            <div className="cockpit-auto-grid">
              {[0, 1, 2, 3].map((k) => (
                <div
                  key={k}
                  className="cockpit-bento cockpit-chart-medium animate-pulse p-5"
                />
              ))}
            </div>
          ) : (
            <ViewStage tabKey={activeTab}>
              {activeTab === 'inicio' && (
                <OverviewView
                  metrics={metrics}
                  theme={theme}
                  onNavigate={navigateTo}
                  onExpandChart={setExpandedChart}
                  onPowerAction={handlePowerClick}
                  actionPendingMac={pendingMac}
                />
              )}
              {activeTab === 'equipo' && (
                <EquipmentView
                  metrics={metrics}
                  theme={theme}
                  initialSubTab={subTabHint}
                  navTick={navTick}
                  onExpandChart={setExpandedChart}
                  onNavigate={navigateTo}
                  onSubTabChange={(sub) => handleSubTabChange('equipo', sub)}
                />
              )}
              {activeTab === 'red' && (
                <NetworkSecurityView
                  metrics={metrics}
                  theme={theme}
                  initialSubTab={subTabHint}
                  navTick={navTick}
                  onExpandChart={setExpandedChart}
                  onPowerAction={handlePowerClick}
                  actionPendingMac={pendingMac}
                  onRefreshMetrics={() => void fetchMetrics()}
                  onNotify={notify}
                  netHistory24h={netHistory24h}
                  netHistoryLoading={netHistoryLoading}
                  netHistoryError={netHistoryError}
                  onRefreshNetHistory24h={() => void fetchNetworkHistory24h(true)}
                  onSubTabChange={(sub) => handleSubTabChange('red', sub)}
                />
              )}
              {activeTab === 'programas' && (
                <AppsMediaView
                  metrics={metrics}
                  theme={theme}
                  initialSubTab={subTabHint}
                  navTick={navTick}
                  onServiceAction={handleServiceAction}
                  actionPendingTarget={pendingServiceTarget}
                  onSubTabChange={(sub) => handleSubTabChange('programas', sub)}
                  onNotify={notify}
                />
              )}
              {activeTab === 'mas' && (
                <MoreView
                  metrics={metrics}
                  theme={theme}
                  onChangeTheme={applyTheme}
                  initialSubTab={subTabHint}
                  navTick={navTick}
                  onRefreshMetrics={() => void fetchMetrics()}
                  onVersionChange={handleVersionChange}
                  onNotify={notify}
                  onSubTabChange={(sub) => handleSubTabChange('mas', sub)}
                />
              )}
            </ViewStage>
          )}
        </main>
        </div>

        {/* Ergonomic Obsidian Floating Dock with Electric Lime Spring Morph Pill */}
        <NavigationSidebar activeTab={activeTab} onNavigate={navigateTo} />

        {/* Global Quick Search Modal (Ctrl+K) with direct deep-link routes */}
        <GlobalSearchModal
          isOpen={searchModalOpen}
          onClose={() => setSearchModalOpen(false)}
          onNavigate={navigateTo}
          metrics={metrics}
        />

        {/* Expanded Chart Modal (Inspección táctil e historial completo SQLite) */}
        <AnimatePresence>
          {expandedChart && (
            <ExpandedChartModal
              spec={expandedChart}
              liveMetrics={metrics}
              theme={theme}
              onClose={() => setExpandedChart(null)}
            />
          )}
        </AnimatePresence>

        {/* Custom Shutdown Confirmation Modal */}
        <AnimatePresence>
          {confirmShutdownClient && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0, transition: { duration: 0.16, ease: COCKPIT_EASE } }}
              transition={{ duration: 0.18 }}
              data-cockpit-scroll-contain="true"
              className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-sm overscroll-contain"
              onClick={() => setConfirmShutdownClient(null)}
            >
              <motion.div
                role="dialog"
                aria-modal="true"
                data-cockpit-scroll-contain="true"
                initial={{ opacity: 0, scale: 0.94, y: 12 }}
                animate={{ opacity: 1, scale: 1, y: 0 }}
                exit={{ opacity: 0, scale: 0.96, y: 8, transition: { duration: 0.16, ease: COCKPIT_EASE } }}
                transition={COCKPIT_SPRING}
                className="cockpit-bento cockpit-modal-enter w-full max-w-sm p-5"
                onClick={(e) => e.stopPropagation()}
              >
                <div className="pb-3 border-b border-slate-200/70 dark:border-slate-800">
                  <h3 className="font-display text-base font-semibold text-slate-900 dark:text-white">
                    {t('status.power_confirm_title')}
                  </h3>
                </div>
                <p className="mt-3 text-xs text-slate-600 dark:text-slate-300">
                  {t('status.power_confirm_body_pre')}{' '}
                  <strong>
                    {confirmShutdownClient.name || confirmShutdownClient.hostname || confirmShutdownClient.ip}
                  </strong>
                  .
                </p>
                <div className="mt-5 flex justify-end gap-2">
                  <button
                    type="button"
                    onClick={() => setConfirmShutdownClient(null)}
                    className="cockpit-subtile min-h-[42px] px-4 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800"
                  >
                    {t('status.power_confirm_cancel')}
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      const target = confirmShutdownClient;
                      setConfirmShutdownClient(null);
                      void executePowerAction('shutdown', target);
                    }}
                    className="cockpit-btn-off min-h-[42px] rounded-xl px-4 text-xs font-semibold transition-colors"
                  >
                    {t('status.power_confirm_yes')}
                  </button>
                </div>
              </motion.div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Non-blocking Animated Toast */}
        <AnimatePresence>
          {toast && (
            <motion.div
              key={toast.id}
              initial={{ opacity: 0, x: 24, scale: 0.94 }}
              animate={{ opacity: 1, x: 0, scale: 1 }}
              exit={{ opacity: 0, x: 24, scale: 0.94 }}
              transition={COCKPIT_SPRING}
              className="cockpit-bento cockpit-toast-enter fixed right-4 top-20 z-50 max-w-xs px-4 py-3 text-xs font-medium text-slate-900 dark:text-white"
            >
              <span className={toast.isError ? 'text-rose-600 dark:text-rose-400' : 'text-[#1e6b38] dark:text-[#c6f19d]'}>
                {toast.message}
              </span>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </MotionConfig>
  );
}

export default App;
