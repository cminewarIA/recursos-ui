import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowDownToLine,
  Clock,
  Copy,
  Download,
  Laptop,
  Pause,
  Play,
  RefreshCw,
  ScrollText,
  Search,
  Smartphone,
  Trash2,
  Tv,
  X,
} from 'lucide-react';
import {
  NativeClientLogDeviceSummary,
  NativeClientLogEntry,
  NativeClientLogsResponse,
  NativeLogPlatform,
} from '../types/telemetry';
import { apiFetchJson } from '../utils/api';
import { useI18n } from '../i18n';

interface NativeClientLogsViewProps {
  onNotify: (msg: string, isError?: boolean) => void;
}

type NativeLogWindow = '1h' | '6h' | '24h' | '7d';
type NativeLogLevel = 'ALL' | 'DEBUG' | 'INFO' | 'WARN' | 'ERROR';
type PlatformFilter = 'all' | 'ubuntu' | 'android' | 'android_tv';

const WINDOWS: NativeLogWindow[] = ['1h', '6h', '24h', '7d'];
const LEVELS: NativeLogLevel[] = ['ALL', 'DEBUG', 'INFO', 'WARN', 'ERROR'];
const MAX_VISIBLE_LINES = 600;

function getLevelBadgeClass(level: string): string {
  const norm = String(level || 'INFO').toUpperCase();
  if (norm === 'ERROR') {
    return 'bg-rose-500/15 text-rose-700 border border-rose-500/30 dark:bg-rose-500/20 dark:text-rose-300';
  }
  if (norm === 'WARN') {
    return 'bg-amber-500/15 text-amber-800 border border-amber-500/30 dark:bg-amber-500/20 dark:text-amber-300';
  }
  if (norm === 'DEBUG') {
    return 'bg-indigo-500/15 text-indigo-700 border border-indigo-500/30 dark:bg-indigo-500/20 dark:text-indigo-300';
  }
  return 'bg-[#1e6b38]/12 text-[#1e6b38] border border-[#1e6b38]/25 dark:bg-[#c6f19d]/15 dark:text-[#c6f19d] dark:border-[#c6f19d]/25';
}

function getPlatformBadgeClass(platform: NativeLogPlatform): string {
  const p = String(platform || '').toLowerCase();
  if (p === 'android_tv') {
    return 'bg-purple-500/15 text-purple-700 border border-purple-500/30 dark:bg-purple-500/20 dark:text-purple-300';
  }
  if (p === 'android') {
    return 'bg-emerald-500/15 text-emerald-700 border border-emerald-500/30 dark:bg-emerald-500/20 dark:text-emerald-300';
  }
  return 'bg-sky-500/15 text-sky-700 border border-sky-500/30 dark:bg-sky-500/20 dark:text-sky-300';
}

function getPlatformShortCode(platform: NativeLogPlatform): string {
  const p = String(platform || '').toLowerCase();
  if (p === 'android_tv') return 'TV';
  if (p === 'android') return 'AND';
  return 'UBU';
}

export const NativeClientLogsView: React.FC<NativeClientLogsViewProps> = ({ onNotify }) => {
  const { t } = useI18n();
  const [windowRange, setWindowRange] = useState<NativeLogWindow>('24h');
  const [platformFilter, setPlatformFilter] = useState<PlatformFilter>('all');
  const [deviceFilter, setDeviceFilter] = useState<string>('all');
  const [levelFilter, setLevelFilter] = useState<NativeLogLevel>('ALL');
  const [searchQuery, setSearchQuery] = useState('');
  const [paused, setPaused] = useState(false);
  const [autoScroll, setAutoScroll] = useState(true);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [clearing, setClearing] = useState(false);
  const [confirmClearOpen, setConfirmClearOpen] = useState(false);

  const [entries, setEntries] = useState<NativeClientLogEntry[]>([]);
  const [devices, setDevices] = useState<NativeClientLogDeviceSummary[]>([]);
  const [totalRetained, setTotalRetained] = useState(0);
  const [retentionDays, setRetentionDays] = useState(7);
  const [platformCounts, setPlatformCounts] = useState<{ ubuntu: number; android: number; android_tv: number }>({
    ubuntu: 0,
    android: 0,
    android_tv: 0,
  });
  const [errorCount, setErrorCount] = useState(0);
  const [errorMsg, setErrorMsg] = useState('');

  const lastIdRef = useRef<number>(0);
  const scrollContainerRef = useRef<HTMLDivElement | null>(null);
  const abortCtrlRef = useRef<AbortController | null>(null);
  const reqSeqRef = useRef<number>(0);
  const inFlightRef = useRef<boolean>(false);

  useEffect(() => {
    return () => {
      abortCtrlRef.current?.abort();
    };
  }, []);

  const fetchLogs = useCallback(
    async (incremental: boolean) => {
      if (incremental && inFlightRef.current) return;
      const useAfterId = incremental && lastIdRef.current > 0;
      if (!incremental) {
        abortCtrlRef.current?.abort();
      }
      const ctrl = new AbortController();
      abortCtrlRef.current = ctrl;
      const reqSeq = ++reqSeqRef.current;
      inFlightRef.current = true;

      try {
        const params = new URLSearchParams();
        params.set('window', windowRange);
        params.set('platform', platformFilter);
        params.set('device_id', deviceFilter);
        params.set('level', levelFilter);
        params.set('limit', '350');
        if (searchQuery.trim()) {
          params.set('q', searchQuery.trim());
        }
        if (useAfterId) {
          params.set('after_id', String(lastIdRef.current));
        } else {
          setRefreshing(true);
        }

        const res = await apiFetchJson<NativeClientLogsResponse>(
          `/api/native-logs?${params.toString()}`,
          { signal: ctrl.signal }
        );
        if (ctrl.signal.aborted || reqSeq !== reqSeqRef.current) return;
        setLoading(false);
        setRefreshing(false);

        if (!res.ok || !res.data || res.data.ok === false) {
          setErrorMsg(res.data?.error || res.error || t('native_logs.load_error'));
          return;
        }

        setErrorMsg('');
        const payload = res.data;
        setTotalRetained(Number(payload.total_retained || 0));
        setRetentionDays(Number(payload.retention_days || 7));
        setPlatformCounts({
          ubuntu: Number(payload.counts_by_platform?.ubuntu || 0),
          android: Number(payload.counts_by_platform?.android || 0),
          android_tv: Number(payload.counts_by_platform?.android_tv || 0),
        });
        setErrorCount(Number(payload.counts_by_level?.ERROR || 0));
        if (Array.isArray(payload.devices)) {
          setDevices(payload.devices);
        }
        const incoming = Array.isArray(payload.entries) ? payload.entries : [];

        if (useAfterId) {
          if (incoming.length > 0) {
            setEntries((prev) => {
              const seen = new Set(prev.map((e) => e.id));
              const merged = [...prev];
              for (const row of incoming) {
                if (!seen.has(row.id)) {
                  merged.push(row);
                  seen.add(row.id);
                }
              }
              return merged.length > MAX_VISIBLE_LINES
                ? merged.slice(merged.length - MAX_VISIBLE_LINES)
                : merged;
            });
          }
          if (Number(payload.last_id || 0) > lastIdRef.current) {
            lastIdRef.current = Number(payload.last_id || 0);
          }
        } else {
          setEntries(
            incoming.length > MAX_VISIBLE_LINES
              ? incoming.slice(incoming.length - MAX_VISIBLE_LINES)
              : incoming
          );
          lastIdRef.current = Number(payload.last_id || 0);
        }
      } finally {
        if (reqSeq === reqSeqRef.current) {
          inFlightRef.current = false;
        }
      }
    },
    [deviceFilter, levelFilter, platformFilter, searchQuery, t, windowRange]
  );

  useEffect(() => {
    lastIdRef.current = 0;
    const timer = window.setTimeout(() => {
      void fetchLogs(false);
    }, searchQuery ? 220 : 0);
    return () => {
      window.clearTimeout(timer);
      abortCtrlRef.current?.abort();
    };
  }, [fetchLogs, searchQuery]);

  useEffect(() => {
    if (paused) return;
    const poll = window.setInterval(() => {
      if (typeof document !== 'undefined' && document.hidden) return;
      void fetchLogs(true);
    }, 3000);
    return () => window.clearInterval(poll);
  }, [fetchLogs, paused]);

  useEffect(() => {
    if (!autoScroll || !scrollContainerRef.current) return;
    const el = scrollContainerRef.current;
    el.scrollTop = el.scrollHeight;
  }, [entries, autoScroll]);

  const formatExportLines = () =>
    entries
      .map((item) => {
        const platCode = getPlatformShortCode(item.platform);
        const ver = item.app_version ? `v${item.app_version}` : '';
        return `[${item.time_str}] [${platCode}] [${item.device_name || item.device_id} ${ver}] [${item.level}] [${item.tag}] ${item.message}`;
      })
      .join('\n');

  const handleCopyVisible = async () => {
    if (entries.length === 0) return;
    try {
      await navigator.clipboard.writeText(formatExportLines());
      onNotify(t('native_logs.copied'));
    } catch {
      onNotify(t('console.copy_error'), true);
    }
  };

  const handleDownloadLog = () => {
    if (entries.length === 0) return;
    const text = formatExportLines();
    const blob = new Blob([text], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `recursos-native-logs-${platformFilter}-${new Date().toISOString().slice(0, 19).replace(/[:T]/g, '-')}.log`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  };

  const handleConfirmClear = async () => {
    if (clearing) return;
    setClearing(true);
    try {
      const params = new URLSearchParams();
      if (platformFilter !== 'all') params.set('platform', platformFilter);
      if (deviceFilter !== 'all') params.set('device_id', deviceFilter);
      const qStr = params.toString();
      const res = await apiFetchJson<{ ok?: boolean; deleted?: number; error?: string }>(
        `/api/native-logs${qStr ? `?${qStr}` : ''}`,
        { method: 'DELETE' }
      );
      setConfirmClearOpen(false);
      if (res.ok && res.data?.ok !== false) {
        const del = Number(res.data?.deleted || 0);
        onNotify(t('native_logs.cleared_ok', { count: del }));
        lastIdRef.current = 0;
        await fetchLogs(false);
      } else {
        onNotify(res.data?.error || res.error || t('native_logs.load_error'), true);
      }
    } finally {
      setClearing(false);
    }
  };

  const platformLabel = useCallback(
    (plat: NativeLogPlatform): string => {
      const p = String(plat || '').toLowerCase();
      if (p === 'android_tv') return t('native_logs.platform_android_tv');
      if (p === 'android') return t('native_logs.platform_android');
      return t('native_logs.platform_ubuntu');
    },
    [t]
  );

  const visibleDevices = useMemo(() => {
    if (platformFilter === 'all') return devices;
    return devices.filter((d) => String(d.platform).toLowerCase() === platformFilter);
  }, [devices, platformFilter]);

  const totalPlatformLogs = platformCounts.ubuntu + platformCounts.android + platformCounts.android_tv;

  return (
    <section
      className="cockpit-bento flex flex-col gap-4 p-4 sm:p-5"
      data-testid="native-client-logs-panel"
    >
      {/* Cabecera */}
      <div className="flex flex-col gap-3 border-b border-slate-200/70 pb-4 dark:border-slate-800 lg:flex-row lg:items-center lg:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="inline-flex items-center gap-2 font-display text-base font-semibold text-slate-900 dark:text-white">
              <ScrollText className="h-4 w-4 text-[#1e6b38] dark:text-[#c6f19d]" />
              <span>{t('native_logs.title')}</span>
            </h2>
            <span className="cockpit-pill-cyan inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 font-mono text-[10.5px] font-semibold tabular-nums">
              <Clock className="h-3 w-3" />
              <span>{t('native_logs.retention_badge', { days: retentionDays })}</span>
            </span>
            <span className="cockpit-subtile rounded-full px-2.5 py-0.5 font-mono text-[10.5px] font-semibold tabular-nums text-slate-600 dark:text-slate-300">
              {t('native_logs.entries_count', { count: totalRetained })}
            </span>
            <span className="cockpit-subtile rounded-full px-2.5 py-0.5 font-mono text-[10.5px] font-semibold tabular-nums text-slate-600 dark:text-slate-300">
              {t('native_logs.devices_count', { count: devices.length })}
            </span>
            {errorCount > 0 && (
              <span className="rounded-full border border-rose-500/30 bg-rose-500/15 px-2.5 py-0.5 font-mono text-[10.5px] font-semibold tabular-nums text-rose-700 dark:text-rose-300">
                {t('native_logs.errors_count', { count: errorCount })}
              </span>
            )}
          </div>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            {t('native_logs.subtitle')}
          </p>
        </div>

        {/* Acciones */}
        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <button
            type="button"
            onClick={() => setPaused((p) => !p)}
            className="cockpit-subtile inline-flex min-h-[36px] items-center gap-1.5 rounded-xl px-3 text-xs font-semibold text-slate-700 hover:bg-slate-200/70 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            {paused ? <Play className="h-3.5 w-3.5" /> : <Pause className="h-3.5 w-3.5" />}
            <span>{paused ? t('console.resume_btn') : t('console.pause_btn')}</span>
          </button>

          <button
            type="button"
            onClick={() => setAutoScroll((v) => !v)}
            className={`inline-flex min-h-[36px] items-center gap-1.5 rounded-xl px-3 text-xs font-semibold transition-colors ${
              autoScroll
                ? 'cockpit-pill-emerald'
                : 'cockpit-subtile text-slate-600 dark:text-slate-300'
            }`}
          >
            <ArrowDownToLine className="h-3.5 w-3.5" />
            <span>{t('console.autoscroll_btn')}</span>
          </button>

          <button
            type="button"
            onClick={() => {
              lastIdRef.current = 0;
              void fetchLogs(false);
            }}
            disabled={refreshing}
            className="cockpit-subtile inline-flex min-h-[36px] items-center gap-1.5 rounded-xl px-3 text-xs font-semibold text-slate-700 hover:bg-slate-200/70 disabled:opacity-60 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`} />
            <span>{t('console.refresh_btn')}</span>
          </button>

          <button
            type="button"
            onClick={handleCopyVisible}
            disabled={entries.length === 0}
            className="cockpit-subtile inline-flex min-h-[36px] items-center gap-1.5 rounded-xl px-3 text-xs font-semibold text-slate-700 hover:bg-slate-200/70 disabled:opacity-45 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            <Copy className="h-3.5 w-3.5" />
            <span>{t('console.copy_btn')}</span>
          </button>

          <button
            type="button"
            onClick={handleDownloadLog}
            disabled={entries.length === 0}
            className="cockpit-subtile inline-flex min-h-[36px] items-center gap-1.5 rounded-xl px-3 text-xs font-semibold text-slate-700 hover:bg-slate-200/70 disabled:opacity-45 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            <Download className="h-3.5 w-3.5" />
            <span>{t('native_logs.download_btn')}</span>
          </button>

          <button
            type="button"
            onClick={() => setConfirmClearOpen(true)}
            disabled={totalRetained === 0 || clearing}
            className="cockpit-btn-off inline-flex min-h-[36px] items-center gap-1.5 rounded-xl px-3 text-xs font-semibold disabled:opacity-45"
          >
            <Trash2 className="h-3.5 w-3.5" />
            <span>{t('native_logs.clear_btn')}</span>
          </button>
        </div>
      </div>

      {/* KPIs clicables por plataforma */}
      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
        {([
          {
            id: 'all' as PlatformFilter,
            label: t('native_logs.platform_all'),
            count: totalPlatformLogs,
            icon: <ScrollText className="h-3.5 w-3.5" />,
          },
          {
            id: 'ubuntu' as PlatformFilter,
            label: t('native_logs.platform_ubuntu'),
            count: platformCounts.ubuntu,
            icon: <Laptop className="h-3.5 w-3.5 text-sky-500" />,
          },
          {
            id: 'android' as PlatformFilter,
            label: t('native_logs.platform_android'),
            count: platformCounts.android,
            icon: <Smartphone className="h-3.5 w-3.5 text-emerald-500" />,
          },
          {
            id: 'android_tv' as PlatformFilter,
            label: t('native_logs.platform_android_tv'),
            count: platformCounts.android_tv,
            icon: <Tv className="h-3.5 w-3.5 text-purple-500" />,
          },
        ]).map((card) => {
          const active = platformFilter === card.id;
          return (
            <button
              key={card.id}
              type="button"
              onClick={() => {
                setPlatformFilter(card.id);
                setDeviceFilter('all');
              }}
              className={`cockpit-subtile flex items-center justify-between gap-2 rounded-xl px-3 py-2.5 text-left transition-all ${
                active
                  ? 'ring-2 ring-[#1e6b38]/60 bg-[#1e6b38]/8 dark:ring-[#c6f19d]/60 dark:bg-[#c6f19d]/10'
                  : 'hover:bg-slate-200/50 dark:hover:bg-slate-800/60'
              }`}
            >
              <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-700 dark:text-slate-200">
                {card.icon}
                <span>{card.label}</span>
              </span>
              <span className="font-mono text-xs font-bold tabular-nums text-slate-900 dark:text-white">
                {card.count}
              </span>
            </button>
          );
        })}
      </div>

      {/* Barra de filtros: Dispositivo + Ventana + Nivel + Búsqueda */}
      <div className="flex flex-col gap-2.5 xl:flex-row xl:items-center xl:justify-between">
        <div className="flex flex-wrap items-center gap-2">
          {/* Selector de dispositivo */}
          <select
            aria-label={t('native_logs.device_label')}
            value={deviceFilter}
            onChange={(e) => setDeviceFilter(e.target.value)}
            className="cockpit-subtile min-h-[34px] max-w-[260px] rounded-xl px-2.5 text-xs font-medium text-slate-700 outline-none focus:ring-2 focus:ring-[#1e6b38]/40 dark:text-slate-200 dark:focus:ring-[#c6f19d]/40"
          >
            <option value="all">{t('native_logs.device_all')}</option>
            {visibleDevices.map((d) => (
              <option key={`${d.device_id}-${d.platform}`} value={d.device_id}>
                {d.device_name || d.device_id} ({getPlatformShortCode(d.platform)}
                {d.app_version ? ` v${d.app_version}` : ''}) · {d.count}
              </option>
            ))}
          </select>

          {/* Ventana temporal */}
          <div className="cockpit-segmented inline-flex flex-wrap items-center gap-1 p-1">
            {WINDOWS.map((win) => {
              const active = windowRange === win;
              return (
                <button
                  key={win}
                  type="button"
                  onClick={() => setWindowRange(win)}
                  className={`rounded-lg px-2.5 py-1 text-[11px] font-semibold transition-colors ${
                    active
                      ? 'bg-[#1e6b38] text-white dark:bg-[#c6f19d] dark:text-[#0f1f10]'
                      : 'text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white'
                  }`}
                >
                  {win}
                </button>
              );
            })}
          </div>

          {/* Filtro por nivel */}
          <div className="cockpit-segmented inline-flex flex-wrap items-center gap-1 p-1">
            {LEVELS.map((lvl) => {
              const active = levelFilter === lvl;
              return (
                <button
                  key={lvl}
                  type="button"
                  onClick={() => setLevelFilter(lvl)}
                  className={`rounded-lg px-2 py-1 font-mono text-[10.5px] font-semibold transition-colors ${
                    active
                      ? 'bg-slate-900 text-white dark:bg-slate-100 dark:text-slate-900'
                      : 'text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white'
                  }`}
                >
                  {lvl === 'ALL' ? t('console.level_all') : lvl}
                </button>
              );
            })}
          </div>
        </div>

        {/* Buscador */}
        <div className="relative w-full xl:w-72">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder={t('native_logs.search_placeholder')}
            aria-label={t('native_logs.search_placeholder')}
            className="cockpit-subtile w-full rounded-xl py-1.5 pl-8 pr-8 text-xs text-slate-800 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-[#1e6b38]/40 dark:text-slate-100 dark:focus:ring-[#c6f19d]/40"
          />
          {searchQuery && (
            <button
              type="button"
              onClick={() => setSearchQuery('')}
              className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
              aria-label="Clear search"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
      </div>

      {/* Visor de registros */}
      <div className="overflow-hidden rounded-2xl border border-slate-200/90 bg-slate-50 dark:border-slate-800 dark:bg-[#081009]">
        <div className="flex items-center justify-between border-b border-slate-200/80 bg-slate-100/80 px-3.5 py-2 text-[11px] font-mono text-slate-500 dark:border-slate-800 dark:bg-[#0f1b10] dark:text-slate-400">
          <span>{t('console.visible_lines', { count: entries.length })}</span>
          <span className="inline-flex items-center gap-1.5">
            <span
              className={`inline-block h-2 w-2 rounded-full ${
                paused ? 'bg-amber-400' : 'bg-[#1e6b38] dark:bg-[#c6f19d] animate-pulse'
              }`}
            />
            <span>{paused ? t('console.status_paused') : t('console.status_streaming')}</span>
          </span>
        </div>

        <div
          ref={scrollContainerRef}
          data-cockpit-scroll-contain="true"
          className="h-[clamp(22rem,56dvh,42rem)] overflow-y-auto px-3 py-2.5 font-mono text-[11.5px] leading-relaxed select-text"
        >
          {loading ? (
            <div className="flex h-full items-center justify-center text-xs text-slate-400">
              {t('console.loading')}
            </div>
          ) : errorMsg ? (
            <div className="flex h-full items-center justify-center text-xs text-rose-500">
              {errorMsg}
            </div>
          ) : entries.length === 0 ? (
            <div className="flex h-full flex-col items-center justify-center gap-1.5 px-4 text-center">
              <p className="text-xs font-semibold text-slate-600 dark:text-slate-300">
                {t('native_logs.empty')}
              </p>
              <p className="max-w-lg text-[11px] text-slate-500 dark:text-slate-400">
                {t('native_logs.empty_hint')}
              </p>
            </div>
          ) : (
            <div className="space-y-1">
              {entries.map((entry) => (
                <div
                  key={entry.id}
                  className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5 rounded-lg px-2 py-1 hover:bg-slate-200/60 dark:hover:bg-white/[0.04]"
                >
                  <span className="shrink-0 text-[10.5px] tabular-nums text-slate-400 dark:text-slate-500">
                    {entry.time_str}
                  </span>
                  <span
                    title={platformLabel(entry.platform)}
                    className={`shrink-0 rounded px-1.5 py-0.2 text-[9.5px] font-bold uppercase tracking-wider ${getPlatformBadgeClass(
                      entry.platform
                    )}`}
                  >
                    {getPlatformShortCode(entry.platform)}
                  </span>
                  <span
                    className={`shrink-0 rounded px-1.5 py-0.2 text-[9.5px] font-bold uppercase tracking-wider ${getLevelBadgeClass(
                      entry.level
                    )}`}
                  >
                    {entry.level}
                  </span>
                  <span className="shrink-0 text-[10.5px] font-semibold text-slate-700 dark:text-slate-300">
                    {entry.device_name || entry.device_id || 'client'}
                    {entry.app_version ? ` v${entry.app_version}` : ''}
                  </span>
                  <span className="shrink-0 text-[10.5px] text-sky-600 dark:text-sky-400">
                    [{entry.tag}]
                  </span>
                  <span className="min-w-0 flex-1 whitespace-pre-wrap break-words text-slate-800 dark:text-slate-200">
                    {entry.message}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Modal de confirmación para limpiar logs */}
      {confirmClearOpen && (
        <div
          role="dialog"
          aria-modal="true"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget && !clearing) setConfirmClearOpen(false);
          }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/55 p-4 backdrop-blur-sm"
        >
          <div className="cockpit-bento w-full max-w-md max-h-[92dvh] overflow-y-auto overscroll-contain space-y-4 p-5 shadow-2xl">
            <h3 className="font-display text-base font-semibold text-slate-900 dark:text-white">
              {t('native_logs.clear_confirm_title')}
            </h3>
            <p className="text-xs text-slate-600 dark:text-slate-300">
              {t('native_logs.clear_confirm_desc')}
            </p>
            <div className="flex items-center justify-end gap-2">
              <button
                type="button"
                disabled={clearing}
                onClick={() => setConfirmClearOpen(false)}
                className="cockpit-subtile min-h-[38px] rounded-xl px-3.5 text-xs font-semibold text-slate-700 dark:text-slate-200"
              >
                {t('status.power_confirm_cancel')}
              </button>
              <button
                type="button"
                disabled={clearing}
                onClick={() => void handleConfirmClear()}
                className="cockpit-btn-off min-h-[38px] rounded-xl px-4 text-xs font-semibold disabled:opacity-50"
              >
                {t('native_logs.clear_btn')}
              </button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
};
