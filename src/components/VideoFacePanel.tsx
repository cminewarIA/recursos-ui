import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Cpu,
  Database,
  Play,
  RefreshCw,
  RotateCw,
  ScanFace,
  Sparkles,
  Square,
  Undo2,
  User,
  UserPlus,
} from 'lucide-react';
import {
  VideoFacePersonItem,
  VideoFaceStatusPayload,
  VideoFaceSummary,
} from '../types/telemetry';
import { apiFetchJson, buildApiHeaders } from '../utils/api';
import { useI18n } from '../i18n';

interface VideoFacePanelProps {
  summary?: VideoFaceSummary;
  onNotify?: (msg: string, isError?: boolean) => void;
}

function normalizeSearch(s: string): string {
  return s
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .trim();
}

const AuthThumb: React.FC<{
  url: string;
  enabled: boolean;
  alt: string;
  className: string;
  fallback: React.ReactNode;
}> = ({ url, enabled, alt, className, fallback }) => {
  const [src, setSrc] = useState<string>('');

  useEffect(() => {
    if (!enabled || !url) {
      setSrc('');
      return;
    }
    let active = true;
    let objectUrl = '';

    void (async () => {
      try {
        const res = await fetch(url, {
          headers: buildApiHeaders(),
          credentials: 'same-origin',
        });
        if (!res.ok || !active) return;
        const blob = await res.blob();
        if (!active) return;
        objectUrl = URL.createObjectURL(blob);
        setSrc(objectUrl);
      } catch {
        // fallback rendered
      }
    })();

    return () => {
      active = false;
      if (objectUrl) {
        URL.revokeObjectURL(objectUrl);
      }
    };
  }, [url, enabled]);

  if (!src) return <>{fallback}</>;
  return <img src={src} alt={alt} className={className} />;
};

const ImmichPersonAutocomplete: React.FC<{
  value: string;
  people: VideoFacePersonItem[];
  placeholder: string;
  onChange: (nextVal: string) => void;
  onSubmit?: (finalVal: string) => void;
}> = ({ value, people, placeholder, onChange, onSubmit }) => {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const [highlightIdx, setHighlightIdx] = useState(0);
  const containerRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const suggestions = useMemo(() => {
    const q = normalizeSearch(value);
    if (!q) {
      return people.slice(0, 8);
    }
    const prefixMatches: VideoFacePersonItem[] = [];
    const containsMatches: VideoFacePersonItem[] = [];
    for (const p of people) {
      const normName = normalizeSearch(p.name);
      if (normName.startsWith(q)) {
        prefixMatches.push(p);
      } else if (normName.includes(q)) {
        containsMatches.push(p);
      }
    }
    return [...prefixMatches, ...containsMatches].slice(0, 10);
  }, [value, people]);

  const exactMatch = useMemo(() => {
    const q = normalizeSearch(value);
    if (!q) return null;
    return people.find((p) => normalizeSearch(p.name) === q) || null;
  }, [value, people]);

  const activeSuggestion = suggestions[highlightIdx] || suggestions[0] || null;

  // Texto fantasma inline cuando la parte escrita coincide con el inicio del nombre completo en Immich
  const ghostRemainder = useMemo(() => {
    const raw = value;
    if (!raw.trim() || !activeSuggestion) return '';
    const normRaw = normalizeSearch(raw);
    const normSug = normalizeSearch(activeSuggestion.name);
    if (normSug.startsWith(normRaw) && activeSuggestion.name.length > raw.length) {
      return activeSuggestion.name.slice(raw.length);
    }
    return '';
  }, [value, activeSuggestion]);

  useEffect(() => {
    setHighlightIdx(0);
  }, [value]);

  useEffect(() => {
    const handleOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', handleOutside);
    return () => document.removeEventListener('mousedown', handleOutside);
  }, []);

  const acceptSuggestion = (person: VideoFacePersonItem) => {
    onChange(person.name);
    setOpen(false);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      setOpen(true);
      setHighlightIdx((idx) => (suggestions.length ? (idx + 1) % suggestions.length : 0));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setOpen(true);
      setHighlightIdx((idx) =>
        suggestions.length ? (idx - 1 + suggestions.length) % suggestions.length : 0
      );
    } else if (e.key === 'Tab' && activeSuggestion && value.trim()) {
      if (normalizeSearch(activeSuggestion.name) !== normalizeSearch(value)) {
        e.preventDefault();
        acceptSuggestion(activeSuggestion);
      }
    } else if (
      e.key === 'ArrowRight' &&
      ghostRemainder &&
      inputRef.current &&
      inputRef.current.selectionStart === value.length
    ) {
      e.preventDefault();
      if (activeSuggestion) acceptSuggestion(activeSuggestion);
    } else if (e.key === 'Enter') {
      e.preventDefault();
      if (open && activeSuggestion && normalizeSearch(activeSuggestion.name) !== normalizeSearch(value)) {
        acceptSuggestion(activeSuggestion);
      } else {
        const finalName = exactMatch ? exactMatch.name : value.trim();
        if (exactMatch && finalName !== value) {
          onChange(finalName);
        }
        setOpen(false);
        if (finalName) onSubmit?.(finalName);
      }
    } else if (e.key === 'Escape') {
      setOpen(false);
    }
  };

  return (
    <div ref={containerRef} className="relative min-w-0 flex-1">
      <div className="relative">
        {ghostRemainder && open && (
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 flex items-center overflow-hidden px-2.5 text-xs whitespace-pre"
          >
            <span className="text-transparent">{value}</span>
            <span className="text-slate-400 dark:text-slate-500">{ghostRemainder}</span>
          </div>
        )}
        <input
          ref={inputRef}
          type="text"
          value={value}
          onFocus={() => setOpen(true)}
          onChange={(e) => {
            onChange(e.target.value);
            setOpen(true);
          }}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          autoComplete="off"
          className="cockpit-subtile relative z-10 min-h-[36px] w-full bg-transparent px-2.5 text-xs text-slate-900 outline-none focus:border-[#1e6b38] dark:text-white dark:focus:border-[#c6f19d]"
        />
      </div>

      {value.trim() && (
        <p
          className={`mt-1 truncate text-[10px] font-medium ${
            exactMatch
              ? 'text-[#1e6b38] dark:text-[#c6f19d]'
              : activeSuggestion
                ? 'text-slate-500 dark:text-slate-400'
                : 'text-amber-600 dark:text-amber-400'
          }`}
        >
          {exactMatch
            ? `✓ ${t('apps.videoface.autocomplete_match', { name: exactMatch.name })}`
            : activeSuggestion
              ? `${activeSuggestion.name} · ${t('apps.videoface.autocomplete_hint')}`
              : t('apps.videoface.autocomplete_no_match')}
        </p>
      )}

      {open && suggestions.length > 0 && (
        <ul
          role="listbox"
          className="absolute left-0 right-0 top-[39px] z-30 max-h-52 overflow-y-auto rounded-xl border border-slate-200/90 bg-white/95 p-1 shadow-xl backdrop-blur-md dark:border-slate-700/90 dark:bg-[#111f13]/95"
        >
          {suggestions.map((person, idx) => {
            const active = idx === highlightIdx;
            return (
              <li key={person.id} role="option" aria-selected={active}>
                <button
                  type="button"
                  onMouseDown={(ev) => {
                    ev.preventDefault();
                    acceptSuggestion(person);
                  }}
                  onMouseEnter={() => setHighlightIdx(idx)}
                  className={`flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left text-xs transition-colors ${
                    active
                      ? 'bg-[#1e6b38]/12 text-[#1e6b38] dark:bg-[#c6f19d]/15 dark:text-[#c6f19d]'
                      : 'text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800/70'
                  }`}
                >
                  <AuthThumb
                    url={`/api/videoface/person-thumb?person_id=${encodeURIComponent(person.id)}`}
                    enabled={Boolean(person.has_thumb)}
                    alt={person.name}
                    className="h-6 w-6 shrink-0 rounded-full object-cover border border-slate-200 dark:border-slate-700"
                    fallback={
                      <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-slate-200/80 text-slate-500 dark:bg-slate-800 dark:text-slate-400">
                        <User className="h-3.5 w-3.5" />
                      </span>
                    }
                  />
                  <span className="truncate font-medium">{person.name}</span>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
};

export const VideoFacePanel: React.FC<VideoFacePanelProps> = ({ summary, onNotify }) => {
  const { t } = useI18n();
  const [statusData, setStatusData] = useState<VideoFaceStatusPayload | null>(null);
  const [loading, setLoading] = useState(false);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [showTechnical, setShowTechnical] = useState(false);
  const [assignInputs, setAssignInputs] = useState<Record<number, string>>({});
  const [createNewFlags, setCreateNewFlags] = useState<Record<number, boolean>>({});

  const loadFullStatus = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiFetchJson<VideoFaceStatusPayload>('/api/videoface/status');
      if (res.ok && res.data) {
        setStatusData(res.data);
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadFullStatus();
  }, [loadFullStatus]);

  const effectiveSummary: VideoFaceSummary = statusData?.summary ?? summary ?? { installed: false };
  const installed = Boolean(effectiveSummary.installed);
  const serviceActive = Boolean(effectiveSummary.service_active);
  const batchRunning = Boolean(effectiveSummary.batch_running || statusData?.batch_state?.running);
  const immichRecalcCount = Number(effectiveSummary.immich_face_jobs_pending ?? 0);

  const runAction = async (
    actionKey: string,
    payload: Record<string, unknown>
  ) => {
    setBusyAction(actionKey);
    try {
      const res = await apiFetchJson<{ ok?: boolean; message?: string; error?: string }>(
        '/api/videoface/action',
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        }
      );
      if (res.ok) {
        onNotify?.(res.data?.message || t('apps.videoface.action_ok'));
        await loadFullStatus();
      } else {
        onNotify?.(res.data?.error || res.error || t('apps.videoface.action_error'), true);
      }
    } finally {
      setBusyAction(null);
    }
  };

  const groups = statusData?.groups ?? [];
  const people = statusData?.people ?? [];
  const runs = statusData?.runs ?? [];
  const logs = statusData?.logs ?? [];
  const historySnapshots = statusData?.history_snapshots ?? [];

  const statusBadge = !installed
    ? t('apps.videoface.not_installed')
    : batchRunning
      ? t('apps.videoface.status_scanning')
      : serviceActive
        ? t('apps.videoface.status_active')
        : t('apps.videoface.status_inactive');

  return (
    <section className="cockpit-bento p-5 lg:col-span-2">
      {/* Capa 1: Cabecera, estado, modelo de precisión, acciones y KPIs */}
      <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-slate-200/70 dark:border-slate-800">
        <div className="flex items-center gap-2.5 min-w-0">
          <span className="cockpit-pill-emerald inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl">
            <ScanFace className="h-4.5 w-4.5" />
          </span>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="font-display text-base font-semibold text-slate-900 dark:text-white truncate">
                {t('apps.videoface.title')}
              </h2>
              <span
                className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                  serviceActive || batchRunning
                    ? 'bg-emerald-500/15 text-emerald-700 dark:text-[#c6f19d]'
                    : 'bg-slate-200/80 text-slate-600 dark:bg-slate-800 dark:text-slate-300'
                }`}
              >
                {statusBadge}
              </span>
              {installed && (
                <>
                  <span
                    className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium ${
                      effectiveSummary.immich_online
                        ? 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300'
                        : 'bg-amber-500/15 text-amber-700 dark:text-amber-300'
                    }`}
                  >
                    {effectiveSummary.immich_online
                      ? t('apps.videoface.immich_online')
                      : t('apps.videoface.immich_offline')}
                  </span>
                  {effectiveSummary.model && (
                    <span className="cockpit-subtile inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-mono text-[10px] font-medium text-slate-600 dark:text-slate-300">
                      <Cpu className="h-3 w-3" />
                      {t('apps.videoface.model_badge', {
                        model: effectiveSummary.model,
                        edge: effectiveSummary.max_long_edge ?? 1920,
                        fps: effectiveSummary.min_fps ?? 15,
                        det: effectiveSummary.det_size ?? 1280,
                      })}
                    </span>
                  )}
                </>
              )}
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              {t('apps.videoface.subtitle')}
            </p>
          </div>
        </div>

        {installed && (
          <div className="flex flex-wrap items-center gap-2">
            {!serviceActive ? (
              <button
                type="button"
                disabled={busyAction !== null}
                onClick={() => void runAction('start', { action: 'start' })}
                className="cockpit-btn-accent inline-flex min-h-[38px] items-center gap-1.5 rounded-xl px-3 text-xs font-semibold transition-all disabled:opacity-50"
              >
                <Play className="h-3.5 w-3.5" />
                <span>{t('apps.videoface.btn_start')}</span>
              </button>
            ) : (
              <button
                type="button"
                disabled={busyAction !== null}
                onClick={() => void runAction('stop', { action: 'stop' })}
                className="cockpit-subtile inline-flex min-h-[38px] items-center gap-1.5 rounded-xl px-3 text-xs font-semibold text-rose-700 hover:bg-rose-500/10 dark:text-rose-300 disabled:opacity-50"
              >
                <Square className="h-3.5 w-3.5" />
                <span>{t('apps.videoface.btn_stop')}</span>
              </button>
            )}
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() => void runAction('restart', { action: 'restart' })}
              className="cockpit-subtile inline-flex min-h-[38px] items-center gap-1.5 rounded-xl px-3 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800 disabled:opacity-50"
            >
              <RotateCw className="h-3.5 w-3.5" />
              <span>{t('apps.videoface.btn_restart')}</span>
            </button>
            <button
              type="button"
              disabled={busyAction !== null || batchRunning}
              onClick={() => void runAction('scan_batch', { action: 'scan_batch', limit: 10 })}
              className="cockpit-subtile inline-flex min-h-[38px] items-center gap-1.5 rounded-xl px-3 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800 disabled:opacity-50"
            >
              <Sparkles className="h-3.5 w-3.5" />
              <span>{t('apps.videoface.btn_scan_batch')}</span>
            </button>
            {(effectiveSummary.pending_writes ?? 0) > 0 && (
              <button
                type="button"
                disabled={busyAction !== null}
                onClick={() => void runAction('commit', { action: 'commit' })}
                className="cockpit-btn-accent inline-flex min-h-[38px] items-center gap-1.5 rounded-xl px-3 text-xs font-semibold transition-all disabled:opacity-50"
              >
                <CheckCircle2 className="h-3.5 w-3.5" />
                <span>{t('apps.videoface.btn_commit')}</span>
              </button>
            )}
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() => void runAction('check', { action: 'check' })}
              className="cockpit-subtile inline-flex min-h-[38px] items-center gap-1.5 rounded-xl px-3 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800 disabled:opacity-50"
            >
              <span>{t('apps.videoface.btn_check')}</span>
            </button>
            <button
              type="button"
              disabled={loading}
              onClick={() => void loadFullStatus()}
              title={t('apps.videoface.btn_refresh')}
              className="cockpit-subtile inline-flex min-h-[38px] w-[38px] items-center justify-center rounded-xl text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            </button>
          </div>
        )}
      </div>

      {!installed ? (
        <p className="py-6 text-center text-xs text-slate-500 dark:text-slate-400">
          {t('apps.videoface.not_installed')}
        </p>
      ) : (
        <>
          {immichRecalcCount > 0 && (
            <div className="mt-3 rounded-xl border border-amber-500/30 bg-amber-500/10 px-3.5 py-2 text-xs font-medium text-amber-800 dark:text-amber-300">
              {t('apps.videoface.immich_recalculating', { count: immichRecalcCount })}
            </div>
          )}

          <div className="mt-4 grid grid-cols-2 gap-2.5 sm:grid-cols-4">
            <div className="cockpit-subtile rounded-xl px-3 py-2.5 text-center">
              <p className="font-mono text-base font-bold tabular-nums text-slate-900 dark:text-white">
                {effectiveSummary.scanned_videos ?? 0}
              </p>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                {t('apps.videoface.kpi_scanned')}
              </p>
            </div>
            <div className="cockpit-subtile rounded-xl px-3 py-2.5 text-center">
              <p className="font-mono text-base font-bold tabular-nums text-[#1e6b38] dark:text-[#c6f19d]">
                {effectiveSummary.written_faces ?? 0}
              </p>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                {t('apps.videoface.kpi_faces')}
              </p>
            </div>
            <div className="cockpit-subtile rounded-xl px-3 py-2.5 text-center">
              <p className="font-mono text-base font-bold tabular-nums text-slate-900 dark:text-white">
                {effectiveSummary.unmatched_groups ?? 0}
              </p>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                {t('apps.videoface.kpi_groups')}
              </p>
            </div>
            <div className="cockpit-subtile rounded-xl px-3 py-2.5 text-center">
              <p className="font-mono text-base font-bold tabular-nums text-slate-900 dark:text-white">
                {effectiveSummary.total_runs ?? 0}
              </p>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                {t('apps.videoface.kpi_runs')}
              </p>
            </div>
          </div>

          {/* Capa 2: Revisión visual de grupos pendientes con autocompletado inteligente Immich */}
          <div className="mt-5">
            <div className="flex items-center justify-between gap-2 mb-3">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                {t('apps.videoface.groups_title')} ({groups.length})
              </h3>
            </div>

            {groups.length === 0 ? (
              <div className="cockpit-subtile rounded-xl px-4 py-4 text-center text-xs text-slate-500 dark:text-slate-400">
                {t('apps.videoface.groups_empty')}
              </div>
            ) : (
              <div className="grid gap-3 [grid-template-columns:repeat(auto-fit,minmax(270px,1fr))]">
                {groups.map((grp) => {
                  const inputVal = assignInputs[grp.group_no] || '';
                  const createNew = Boolean(createNewFlags[grp.group_no]);
                  const handleAssign = (forcedName?: string) => {
                    const targetName = (forcedName ?? inputVal).trim();
                    if (!targetName && !createNew) return;
                    void runAction(`promote-${grp.group_no}`, {
                      action: 'promote',
                      group_no: grp.group_no,
                      person_name: targetName,
                      create_new: createNew,
                    });
                  };
                  return (
                    <div key={grp.group_no} className="cockpit-subtile flex flex-col gap-2.5 p-3">
                      <div className="flex items-center gap-3">
                        <AuthThumb
                          url={`/api/videoface/crop?cluster_id=${grp.cluster_id}`}
                          enabled={Boolean(grp.has_crop && grp.cluster_id)}
                          alt={t('apps.videoface.group_label', { n: grp.group_no })}
                          className="h-20 w-20 shrink-0 rounded-xl object-cover border border-slate-200/80 dark:border-slate-700/80"
                          fallback={
                            <div className="flex h-20 w-20 shrink-0 items-center justify-center rounded-xl bg-slate-200/70 text-slate-500 dark:bg-slate-800/80 dark:text-slate-400">
                              <ScanFace className="h-7 w-7" />
                            </div>
                          }
                        />
                        <div className="min-w-0 flex-1">
                          <p className="text-sm font-semibold text-slate-900 dark:text-white">
                            {t('apps.videoface.group_label', { n: grp.group_no })}
                          </p>
                          <p className="mt-0.5 text-xs font-mono tabular-nums text-slate-500 dark:text-slate-400">
                            {t('apps.videoface.group_stats', {
                              videos: grp.videos_count,
                              obs: grp.observations,
                            })}
                          </p>
                          {grp.best_distance !== null && grp.best_distance !== undefined && (
                            <p className="mt-0.5 text-[11px] font-mono tabular-nums text-slate-400">
                              dist {grp.best_distance.toFixed(3)}
                            </p>
                          )}
                        </div>
                      </div>
                      <div className="flex items-start gap-1.5">
                        <ImmichPersonAutocomplete
                          value={inputVal}
                          people={people}
                          placeholder={t('apps.videoface.person_placeholder')}
                          onChange={(nextVal) =>
                            setAssignInputs((prev) => ({ ...prev, [grp.group_no]: nextVal }))
                          }
                          onSubmit={(finalVal) => handleAssign(finalVal)}
                        />
                        <button
                          type="button"
                          disabled={busyAction !== null || (!inputVal.trim() && !createNew)}
                          onClick={() => handleAssign()}
                          className="cockpit-btn-accent inline-flex min-h-[36px] shrink-0 items-center gap-1 rounded-xl px-2.5 text-xs font-semibold disabled:opacity-50"
                        >
                          <UserPlus className="h-3.5 w-3.5" />
                          <span>{t('apps.videoface.btn_assign')}</span>
                        </button>
                      </div>
                      <label className="inline-flex items-center gap-1.5 text-[11px] text-slate-500 dark:text-slate-400 cursor-pointer">
                        <input
                          type="checkbox"
                          checked={createNew}
                          onChange={(e) =>
                            setCreateNewFlags((prev) => ({
                              ...prev,
                              [grp.group_no]: e.target.checked,
                            }))
                          }
                          className="rounded border-slate-300 dark:border-slate-700"
                        />
                        <span>{t('apps.videoface.create_new_person')}</span>
                      </label>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* Capa 3: Desglose técnico bajo demanda (Runs + Logs + SQLite) */}
          <div className="mt-4 pt-3 border-t border-slate-200/70 dark:border-slate-800">
            <button
              type="button"
              onClick={() => setShowTechnical((v) => !v)}
              className="flex w-full items-center justify-between text-xs font-semibold text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white"
            >
              <span className="inline-flex items-center gap-2">
                <span>{t('apps.videoface.technical_toggle')}</span>
                <span className="inline-flex items-center gap-1 font-mono text-[10px] font-normal text-slate-400">
                  <Database className="h-3 w-3" />
                  {t('apps.videoface.history_saved_sql', { count: historySnapshots.length })}
                </span>
              </span>
              {showTechnical ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
            </button>

            {showTechnical && (
              <div className="mt-3 grid grid-cols-1 gap-4 lg:grid-cols-2">
                <div className="cockpit-subtile p-3">
                  <p className="mb-2 text-xs font-semibold text-slate-700 dark:text-slate-200">
                    {t('apps.videoface.runs_title')}
                  </p>
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-slate-200/70 text-[11px] text-slate-500 dark:border-slate-800 dark:text-slate-400">
                          <th className="py-1.5 pr-2">{t('apps.videoface.run_col_id')}</th>
                          <th className="py-1.5 px-2">{t('apps.videoface.run_col_mode')}</th>
                          <th className="py-1.5 px-2">{t('apps.videoface.run_col_date')}</th>
                          <th className="py-1.5 pl-2 text-right">{t('apps.videoface.run_col_action')}</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-200/50 dark:divide-slate-800/70">
                        {runs.slice(0, 8).map((r) => (
                          <tr key={r.id}>
                            <td className="py-1.5 pr-2 font-mono tabular-nums font-semibold">
                              #{r.id}
                            </td>
                            <td className="py-1.5 px-2 font-mono">{r.mode}</td>
                            <td className="py-1.5 px-2 font-mono tabular-nums text-slate-500 dark:text-slate-400">
                              {new Date(r.started_at * 1000).toLocaleString()}
                            </td>
                            <td className="py-1.5 pl-2 text-right">
                              {(r.mode === 'commit' || r.mode === 'promote') && (
                                <button
                                  type="button"
                                  disabled={busyAction !== null}
                                  onClick={() =>
                                    void runAction(`undo-${r.id}`, {
                                      action: 'undo',
                                      run_id: r.id,
                                    })
                                  }
                                  className="inline-flex items-center gap-1 rounded-lg px-2 py-0.5 text-[11px] font-medium text-amber-700 hover:bg-amber-500/10 dark:text-amber-300 disabled:opacity-50"
                                >
                                  <Undo2 className="h-3 w-3" />
                                  <span>{t('apps.videoface.btn_undo')}</span>
                                </button>
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                <div className="cockpit-subtile p-3">
                  <p className="mb-2 text-xs font-semibold text-slate-700 dark:text-slate-200">
                    {t('apps.videoface.logs_title')}
                  </p>
                  {logs.length === 0 ? (
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      {t('apps.videoface.logs_empty')}
                    </p>
                  ) : (
                    <pre className="max-h-56 overflow-y-auto whitespace-pre-wrap break-words rounded-lg bg-slate-950/90 p-2.5 font-mono text-[11px] leading-relaxed text-slate-200">
                      {logs.slice(-25).join('\n')}
                    </pre>
                  )}
                </div>
              </div>
            )}
          </div>
        </>
      )}
    </section>
  );
};
