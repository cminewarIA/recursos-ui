import { useCallback, useEffect, useRef, useState } from 'react';
import { AnimatePresence, motion, MotionConfig } from 'motion/react';
import {
  Lock,
  RefreshCw,
} from 'lucide-react';
import { COCKPIT_EASE, COCKPIT_SPRING, ViewStage } from './components/MotionPrimitives';
import { LoginModal } from './components/LoginModal';
import { OverviewView, ExpandChartSpec } from './components/OverviewView';
import { EquipmentView } from './components/EquipmentView';
import { NetworkSecurityView } from './components/NetworkSecurityView';
import { AppsMediaView } from './components/AppsMediaView';
import { MoreView } from './components/MoreView';
import { ExpandedChartModal } from './components/ExpandedChartModal';
import { AppTopBar } from './components/AppTopBar';
import { GlobalSearchModal } from './components/GlobalSearchModal';
import { recordProcessCpuSamples } from './components/ProcessCpuSparkline';
import {
  MainTabId,
  MetricsPayload,
  TelemetryHistoryResponse,
  UbuntuNativeControlPayload,
  VersionInfo,
  WifiClient,
} from './types/telemetry';
import {
  apiFetchJson,
  clearStoredToken,
  collectBrowserDeviceTelemetry,
  detectNativeEnvironment,
  setStoredToken,
} from './utils/api';
import { formatCanonicalRoute, normalizeSubTabForView, resolveAppRoute } from './utils/formatters';
import { getCanonicalDisplayVersion, getCanonicalVersion, isRemoteVersionHigher } from './utils/version';
import { useI18n } from './i18n';
import { useColorScheme } from './utils/colorScheme';
import { ConnectionState, TelemetrySnapshotV1, TelemetrySyncClient } from './sync/telemetrySync';
import { installCockpitScrollContainment } from './utils/scrollContain';

interface ToastState {
  id: number;
  message: string;
  isError: boolean;
}

export function App() {
  const { t } = useI18n();
  const { preference: colorPref, resolved: theme, setPreference: setColorPref } = useColorScheme();
  const applyTheme = useCallback((next: 'light' | 'dark') => setColorPref(next), [setColorPref]);
  const [telemetryV1, setTelemetryV1] = useState<TelemetrySnapshotV1 | null>(null);
  const [v1ConnState, setV1ConnState] = useState<ConnectionState>('offline');
  const syncClientRef = useRef<TelemetrySyncClient | null>(null);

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
  // Sync window state & connection mode exclusively inside Ubuntu native shell
  useEffect(() => {
    if (!isUbuntuNative) return;
    void apiFetchJson<UbuntuNativeControlPayload>('/api/native/ubuntu-control');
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
  }, [purgeSensitiveState, t]);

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

  // Register enriched browser/native telemetry & start canonical v1.0 sync ONLY once certified
  useEffect(() => {
    if (certState !== 'certified' || didRegisterCertifiedRef.current) return;
    didRegisterCertifiedRef.current = true;
    const env = detectNativeEnvironment();
    if (env.isAndroidTv) {
      document.documentElement.setAttribute('data-tv', 'true');
    }
    const client = new TelemetrySyncClient('default', 'full');
    syncClientRef.current = client;
    const unsub = client.subscribe((snap, state) => {
      setTelemetryV1(snap);
      setV1ConnState(state);
    });
    client.start();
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
    return () => {
      unsub();
      client.stop();
      syncClientRef.current = null;
      didRegisterCertifiedRef.current = false;
    };
  }, [certState]);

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
  const topbarErrors = Number(
    metrics?.system_errors_summary?.total_errors ?? metrics?.system_errors_summary?.total ?? 0
  );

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
      <div className="min-h-dvh bg-[var(--bg-canvas)] text-[var(--text-primary)]">
        <AppTopBar
          activeTab={activeTab}
          activeSubTab={subTabHint}
          hostname={telemetryV1?.hostname || metrics?.system?.hostname || t('app.cockpit_fallback')}
          connectionState={connError ? 'offline' : v1ConnState}
          seq={telemetryV1?.seq}
          alertsCount={topbarErrors}
          displayVersion={displayVersion}
          updateAvailable={updateAvailable}
          colorPref={colorPref}
          onChangeColorPref={setColorPref}
          onNavigate={navigateTo}
          onOpenSearch={() => setSearchModalOpen(true)}
          onRefresh={() => {
            void fetchMetrics(true);
            void syncClientRef.current?.fetchSnapshot();
          }}
          isUbuntuNative={isUbuntuNative}
        />
        <div id="cockpit-scroll-stage" className="relative z-10">

        {/* Main Content Container */}
        <main className="cockpit-shell py-4">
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
                  telemetryV1={telemetryV1}
                  connectionState={connError ? 'offline' : v1ConnState}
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
                className="cockpit-bento cockpit-modal-enter w-full max-w-sm max-h-[92dvh] overflow-y-auto overscroll-contain p-5"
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
