import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Cpu,
  Database,
  Film,
  Languages,
  Loader2,
  Play,
  Plus,
  RefreshCw,
  RotateCcw,
  RotateCw,
  Save,
  Search,
  Sparkles,
  Square,
  Trash2,
  Undo2,
  Volume2,
  X,
} from 'lucide-react';
import {
  DubbingSegmentItem,
  DubbingStatusPayload,
  DubbingSummary,
  DubbingVideoDetailPayload,
  DubbingVideoItem,
  ThemeMode,
} from '../types/telemetry';
import { apiFetchJson, buildApiHeaders } from '../utils/api';
import { formatBytes } from '../utils/formatters';
import { useI18n } from '../i18n';
import { RadialKpiGauge } from './DataVizPrimitives';

interface VideoDubbingPanelProps {
  summary?: DubbingSummary;
  theme?: ThemeMode;
  onNotify?: (msg: string, isError?: boolean) => void;
}

function formatDurationSec(secRaw?: number | null): string {
  const sec = Number(secRaw ?? 0);
  if (!Number.isFinite(sec) || sec <= 0) return '0s';
  const total = Math.floor(sec);
  const d = Math.floor(total / 86400);
  const h = Math.floor((total % 86400) / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  if (d > 0) return `${d}d ${h}h`;
  if (h > 0) return `${h}h ${m}m ${s}s`;
  if (m > 0) return `${m}m ${s}s`;
  return `${s}s`;
}

function formatMemMb(mbRaw?: number | null): string {
  const mb = Number(mbRaw ?? 0);
  if (!Number.isFinite(mb) || mb <= 0) return '0 MB';
  if (mb >= 1024) return `${(mb / 1024).toFixed(1)} GB`;
  return `${Math.round(mb)} MB`;
}

function resBarClass(pct?: number | null): string {
  const v = Number(pct ?? 0);
  if (v >= 90) return 'bg-rose-500 dark:bg-rose-400';
  if (v >= 70) return 'bg-amber-500 dark:bg-amber-400';
  return 'bg-[#1e6b38] dark:bg-[#c6f19d]';
}

const DubbingThumb: React.FC<{
  videoId: number;
  alt: string;
  className: string;
  fallback: React.ReactNode;
}> = ({ videoId, alt, className, fallback }) => {
  const [src, setSrc] = useState<string>('');
  const [visible, setVisible] = useState<boolean>(typeof IntersectionObserver === 'undefined');
  const holderRef = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    if (visible || !videoId) return;
    const node = holderRef.current;
    if (!node || typeof IntersectionObserver === 'undefined') {
      setVisible(true);
      return;
    }
    const obs = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          setVisible(true);
          obs.disconnect();
        }
      },
      { rootMargin: '300px' }
    );
    obs.observe(node);
    return () => obs.disconnect();
  }, [visible, videoId]);

  useEffect(() => {
    setSrc('');
    if (!videoId || !visible) return;
    let active = true;
    let objUrl = '';
    void (async () => {
      try {
        const res = await fetch(`/api/dubbing/thumb?video_id=${encodeURIComponent(String(videoId))}`, {
          headers: buildApiHeaders(),
          credentials: 'same-origin',
        });
        if (!res.ok || !active) return;
        const blob = await res.blob();
        if (!active) return;
        objUrl = URL.createObjectURL(blob);
        setSrc(objUrl);
      } catch {
        // fallback rendered
      }
    })();
    return () => {
      active = false;
      if (objUrl) URL.revokeObjectURL(objUrl);
    };
  }, [videoId, visible]);

  if (!src) {
    return (
      <span ref={holderRef} className="inline-flex">
        {fallback}
      </span>
    );
  }
  return <img src={src} alt={alt} className={className} />;
};

const DubbingEditorModal: React.FC<{
  video: DubbingVideoItem;
  redubRunningForVideo: boolean;
  onClose: () => void;
  onSaved: () => void;
  onNotify?: (msg: string, isError?: boolean) => void;
}> = ({ video, redubRunningForVideo, onClose, onSaved, onNotify }) => {
  const { t } = useI18n();
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState('');
  const [detail, setDetail] = useState<DubbingVideoDetailPayload['video'] | null>(null);
  const [segments, setSegments] = useState<DubbingSegmentItem[]>([]);
  const [dirty, setDirty] = useState(false);
  const [savingMode, setSavingMode] = useState<'subs' | 'redub' | 'restore' | null>(null);
  const [confirmRestore, setConfirmRestore] = useState(false);

  const [track, setTrack] = useState<'dubbed' | 'original'>('dubbed');
  const [subVersion, setSubVersion] = useState(1);
  const [videoSrc, setVideoSrc] = useState('');
  const [subUrl, setSubUrl] = useState('');
  const [playbackError, setPlaybackError] = useState<string | null>(null);
  const [loadingBlob, setLoadingBlob] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const pendingSeekRef = useRef<number | null>(null);
  const blobUrlRef = useRef<string>('');
  const subBlobUrlRef = useRef<string>('');
  const attemptedFallbackRef = useRef<boolean>(false);

  const loadDetail = useCallback(async () => {
    setLoading(true);
    setErrorMsg('');
    try {
      const res = await apiFetchJson<DubbingVideoDetailPayload>(
        `/api/dubbing/detail?video_id=${encodeURIComponent(String(video.video_id))}`
      );
      if (res.ok && res.data?.ok && res.data.video) {
        setDetail(res.data.video);
        setSegments(res.data.segments || []);
        setDirty(false);
      } else {
        setErrorMsg(res.data?.error || res.error || t('apps.dubbing.modal_error'));
      }
    } finally {
      setLoading(false);
    }
  }, [video.video_id, t]);

  useEffect(() => {
    void loadDetail();
  }, [loadDetail]);

  useEffect(() => {
    attemptedFallbackRef.current = false;
    setPlaybackError(null);
    setLoadingBlob(false);
    if (blobUrlRef.current) {
      URL.revokeObjectURL(blobUrlRef.current);
      blobUrlRef.current = '';
    }
    const direct = `/api/dubbing/video?video_id=${encodeURIComponent(String(video.video_id))}&track=${track}&v=${subVersion}`;
    setVideoSrc(direct);
    return () => {
      if (blobUrlRef.current) {
        URL.revokeObjectURL(blobUrlRef.current);
        blobUrlRef.current = '';
      }
    };
  }, [video.video_id, track, subVersion]);

  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const res = await fetch(
          `/api/dubbing/subtitles?video_id=${encodeURIComponent(String(video.video_id))}&format=vtt&v=${subVersion}`,
          { headers: buildApiHeaders(), credentials: 'same-origin' }
        );
        if (!res.ok || !active) return;
        const blob = await res.blob();
        if (!active) return;
        if (subBlobUrlRef.current) URL.revokeObjectURL(subBlobUrlRef.current);
        const u = URL.createObjectURL(blob);
        subBlobUrlRef.current = u;
        setSubUrl(u);
      } catch {
        // ignore subtitle load errors
      }
    })();
    return () => {
      active = false;
      if (subBlobUrlRef.current) {
        URL.revokeObjectURL(subBlobUrlRef.current);
        subBlobUrlRef.current = '';
      }
    };
  }, [video.video_id, subVersion]);

  const handleVideoError = async () => {
    if (attemptedFallbackRef.current) {
      setPlaybackError(t('apps.videoface.video_err_browser'));
      return;
    }
    attemptedFallbackRef.current = true;
    setLoadingBlob(true);
    try {
      const url = `/api/dubbing/video?video_id=${encodeURIComponent(String(video.video_id))}&track=${track}&v=${subVersion}`;
      const res = await fetch(url, { headers: buildApiHeaders(), credentials: 'same-origin' });
      if (!res.ok) {
        setPlaybackError(t('apps.videoface.video_err_http', { code: res.status }));
        return;
      }
      const blob = await res.blob();
      if (blobUrlRef.current) URL.revokeObjectURL(blobUrlRef.current);
      const nextUrl = URL.createObjectURL(blob);
      blobUrlRef.current = nextUrl;
      setVideoSrc(nextUrl);
    } catch {
      setPlaybackError(t('apps.videoface.video_err_network'));
    } finally {
      setLoadingBlob(false);
    }
  };

  useEffect(() => {
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        if (confirmRestore) setConfirmRestore(false);
        else onClose();
      }
    };
    window.addEventListener('keydown', handleEsc);
    return () => window.removeEventListener('keydown', handleEsc);
  }, [confirmRestore, onClose]);

  const activeSegment = useMemo(() => {
    return segments.find((s) => currentTime >= s.start_sec && currentTime <= s.end_sec) || null;
  }, [segments, currentTime]);

  const switchAudioTrack = (nextTrack: 'dubbed' | 'original') => {
    if (nextTrack === track) return;
    const tNow = videoRef.current?.currentTime ?? currentTime ?? 0;
    pendingSeekRef.current = Number.isFinite(tNow) ? tNow : 0;
    setTrack(nextTrack);
  };

  const jumpToTimestamp = (sec: number) => {
    const el = videoRef.current;
    if (!el) return;
    try {
      el.currentTime = Math.max(0, sec);
      void el.play().catch(() => {});
    } catch {
      // ignore
    }
  };

  const updateSegment = (idx: number, patch: Partial<DubbingSegmentItem>) => {
    setSegments((prev) =>
      prev.map((item, i) => (i === idx ? { ...item, ...patch } : item))
    );
    setDirty(true);
  };

  const removeSegment = (idx: number) => {
    setSegments((prev) =>
      prev.filter((_, i) => i !== idx).map((item, i) => ({ ...item, seq: i + 1 }))
    );
    setDirty(true);
  };

  const addSegment = () => {
    const baseStart = Math.max(0, Number((videoRef.current?.currentTime ?? 0).toFixed(2)));
    const nextEnd = Number((baseStart + 2.5).toFixed(2));
    setSegments((prev) => [
      ...prev,
      {
        seq: prev.length + 1,
        start_sec: baseStart,
        end_sec: nextEnd,
        text_orig: '',
        text_es: '',
      },
    ]);
    setDirty(true);
  };

  const handleSave = async (redubAudio: boolean) => {
    const cleanSegs = segments
      .map((s, idx) => ({
        seq: idx + 1,
        start_sec: Math.max(0, Number(s.start_sec) || 0),
        end_sec: Math.max((Number(s.start_sec) || 0) + 0.1, Number(s.end_sec) || 0),
        text_orig: (s.text_orig || '').trim(),
        text_es: (s.text_es || '').trim(),
      }))
      .filter((s) => s.text_es.length > 0);

    setSavingMode(redubAudio ? 'redub' : 'subs');
    try {
      const res = await apiFetchJson<{ ok?: boolean; message?: string; error?: string }>(
        '/api/dubbing/action',
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            action: 'save_translation',
            video_id: video.video_id,
            segments: cleanSegs,
            redub_audio: redubAudio,
          }),
        }
      );
      if (res.ok) {
        setSegments(cleanSegs);
        setDirty(false);
        setSubVersion((v) => v + 1);
        onNotify?.(
          redubAudio
            ? res.data?.message || t('apps.dubbing.redub_started')
            : t('apps.dubbing.save_subs_ok')
        );
        onSaved();
      } else {
        onNotify?.(res.data?.error || res.error || t('apps.videoface.action_error'), true);
      }
    } finally {
      setSavingMode(null);
    }
  };

  const handleRestoreOriginal = async () => {
    setSavingMode('restore');
    try {
      const res = await apiFetchJson<{ ok?: boolean; message?: string; error?: string }>(
        '/api/dubbing/action',
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ action: 'restore_original', video_id: video.video_id }),
        }
      );
      if (res.ok) {
        onNotify?.(res.data?.message || t('apps.videoface.action_ok'));
        setConfirmRestore(false);
        onSaved();
        onClose();
      } else {
        onNotify?.(res.data?.error || res.error || t('apps.videoface.action_error'), true);
      }
    } finally {
      setSavingMode(null);
    }
  };

  const effectiveInfo = detail || video;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-3 sm:p-5 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-label={effectiveInfo.filename}
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="cockpit-bento relative flex max-h-[92vh] w-full max-w-5xl flex-col overflow-hidden rounded-2xl shadow-2xl">
        {/* Cabecera */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200/80 px-4 py-3 sm:px-5 dark:border-slate-800">
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <Languages className="h-4 w-4 text-[#1e6b38] dark:text-[#c6f19d]" />
              <h3 className="truncate font-display text-sm sm:text-base font-bold text-slate-900 dark:text-white">
                {effectiveInfo.filename}
              </h3>
              {dirty && (
                <span className="rounded-full bg-amber-500/15 px-2 py-0.5 text-[10px] font-semibold text-amber-700 dark:text-amber-300">
                  {t('apps.dubbing.unsaved_badge')}
                </span>
              )}
              {redubRunningForVideo && (
                <span className="inline-flex items-center gap-1 rounded-full bg-[#1e6b38]/15 px-2 py-0.5 text-[10px] font-semibold text-[#1e6b38] dark:bg-[#c6f19d]/18 dark:text-[#c6f19d]">
                  <Loader2 className="h-3 w-3 animate-spin" />
                  {t('apps.dubbing.status_redubbing')}
                </span>
              )}
            </div>
            <p className="mt-0.5 truncate font-mono text-[11px] text-slate-500 dark:text-slate-400">
              {effectiveInfo.folder !== '.' ? `${effectiveInfo.folder} · ` : ''}
              {effectiveInfo.detected_lang ? `${effectiveInfo.detected_lang.toUpperCase()} → ES · ` : ''}
              {formatBytes(effectiveInfo.size)}
              {detail?.duration_sec ? ` · ${formatDurationSec(detail.duration_sec)}` : ''}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label={t('apps.videoface.modal_close')}
            className="cockpit-subtile inline-flex h-9 w-9 items-center justify-center rounded-xl text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Contenido */}
        <div className="flex-1 space-y-4 overflow-y-auto p-4 sm:p-5">
          {loading ? (
            <div className="flex items-center justify-center gap-2 py-12 text-xs text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin" />
              <span>{t('apps.dubbing.modal_loading')}</span>
            </div>
          ) : errorMsg ? (
            <div className="rounded-xl bg-rose-500/10 p-4 text-xs text-rose-700 dark:text-rose-300">
              {errorMsg}
            </div>
          ) : (
            <div className="grid gap-4 lg:grid-cols-12">
              {/* Columna Reproductor */}
              <div className="space-y-2.5 lg:col-span-6">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="inline-flex rounded-xl bg-slate-200/70 p-0.5 dark:bg-slate-800/80">
                    <button
                      type="button"
                      onClick={() => switchAudioTrack('dubbed')}
                      className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-semibold transition-colors ${
                        track === 'dubbed'
                          ? 'bg-white text-[#1e6b38] shadow-sm dark:bg-[#18291a] dark:text-[#c6f19d]'
                          : 'text-slate-600 dark:text-slate-300'
                      }`}
                    >
                      <Volume2 className="h-3.5 w-3.5" />
                      <span>{t('apps.dubbing.track_dubbed')}</span>
                    </button>
                    {detail?.has_original_audio && (
                      <button
                        type="button"
                        onClick={() => switchAudioTrack('original')}
                        className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-semibold transition-colors ${
                          track === 'original'
                            ? 'bg-white text-[#1e6b38] shadow-sm dark:bg-[#18291a] dark:text-[#c6f19d]'
                            : 'text-slate-600 dark:text-slate-300'
                        }`}
                      >
                        <Volume2 className="h-3.5 w-3.5" />
                        <span>{t('apps.dubbing.track_original')}</span>
                      </button>
                    )}
                  </div>
                </div>

                <div className="overflow-hidden rounded-xl border border-slate-200/80 bg-black dark:border-slate-700/80">
                  {playbackError ? (
                    <div className="flex items-center justify-center p-6 text-center text-xs text-rose-300">
                      {playbackError}
                    </div>
                  ) : loadingBlob ? (
                    <div className="flex items-center justify-center gap-2 p-8 text-xs text-slate-300">
                      <Loader2 className="h-4 w-4 animate-spin" />
                      <span>{t('apps.dubbing.modal_loading')}</span>
                    </div>
                  ) : (
                    <video
                      ref={videoRef}
                      key={`${video.video_id}-${track}-${subVersion}`}
                      src={videoSrc}
                      controls
                      preload="metadata"
                      playsInline
                      crossOrigin="use-credentials"
                      onLoadedMetadata={() => {
                        if (pendingSeekRef.current !== null && videoRef.current) {
                          videoRef.current.currentTime = pendingSeekRef.current;
                          pendingSeekRef.current = null;
                        }
                      }}
                      onTimeUpdate={() => {
                        if (videoRef.current) setCurrentTime(videoRef.current.currentTime);
                      }}
                      onError={() => {
                        void handleVideoError();
                      }}
                      className="max-h-[340px] w-full bg-black object-contain"
                    >
                      {subUrl && (
                        <track
                          kind="subtitles"
                          src={subUrl}
                          srcLang="es"
                          label="Español"
                          default
                        />
                      )}
                    </video>
                  )}
                </div>

                <div className="cockpit-subtile rounded-xl p-3">
                  <div className="flex items-center justify-between gap-2 text-[10px] uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    <span>{t('apps.dubbing.active_sub_label')}</span>
                    <span className="font-mono tabular-nums">{currentTime.toFixed(1)}s</span>
                  </div>
                  <p className="mt-1 min-h-[24px] text-sm font-medium text-slate-900 dark:text-white">
                    {activeSegment ? activeSegment.text_es : '—'}
                  </p>
                </div>
              </div>

              {/* Columna Editor de traducciones */}
              <div className="flex flex-col space-y-2.5 lg:col-span-6">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    {t('apps.dubbing.segments_title', { count: segments.length })}
                  </h4>
                  <button
                    type="button"
                    onClick={addSegment}
                    className="cockpit-subtile inline-flex min-h-[30px] items-center gap-1 rounded-lg px-2.5 text-xs font-semibold text-[#1e6b38] dark:text-[#c6f19d]"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    <span>{t('apps.dubbing.seg_add')}</span>
                  </button>
                </div>

                <div className="max-h-[410px] space-y-2 overflow-y-auto pr-1">
                  {segments.length === 0 ? (
                    <div className="cockpit-subtile rounded-xl p-4 text-center text-xs text-slate-500 dark:text-slate-400">
                      {t('apps.dubbing.segments_empty')}
                    </div>
                  ) : (
                    segments.map((seg, idx) => {
                      const isPlayingHere =
                        currentTime >= seg.start_sec && currentTime <= seg.end_sec;
                      return (
                        <div
                          key={`${idx}-${seg.seq}`}
                          className={`cockpit-subtile rounded-xl p-2.5 space-y-2 transition-all ${
                            isPlayingHere ? 'ring-2 ring-[#1e6b38]/60 dark:ring-[#c6f19d]/60' : ''
                          }`}
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div className="flex items-center gap-1.5 text-[11px]">
                              <span className="font-mono font-bold text-slate-500 dark:text-slate-400">
                                #{idx + 1}
                              </span>
                              <label className="text-slate-400">{t('apps.dubbing.seg_start')}</label>
                              <input
                                type="number"
                                step="0.1"
                                min="0"
                                value={seg.start_sec}
                                onChange={(e) =>
                                  updateSegment(idx, {
                                    start_sec: Math.max(0, Number(e.target.value) || 0),
                                  })
                                }
                                className="w-16 rounded-md border border-slate-200 bg-white/80 px-1.5 py-0.5 font-mono text-[11px] tabular-nums dark:border-slate-700 dark:bg-black/30 dark:text-white"
                              />
                              <label className="text-slate-400">{t('apps.dubbing.seg_end')}</label>
                              <input
                                type="number"
                                step="0.1"
                                min="0.1"
                                value={seg.end_sec}
                                onChange={(e) =>
                                  updateSegment(idx, {
                                    end_sec: Math.max(0.1, Number(e.target.value) || 0.1),
                                  })
                                }
                                className="w-16 rounded-md border border-slate-200 bg-white/80 px-1.5 py-0.5 font-mono text-[11px] tabular-nums dark:border-slate-700 dark:bg-black/30 dark:text-white"
                              />
                            </div>

                            <div className="flex items-center gap-1">
                              <button
                                type="button"
                                onClick={() => jumpToTimestamp(seg.start_sec)}
                                title={t('apps.dubbing.seg_jump')}
                                className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-[#1e6b38]/12 text-[#1e6b38] hover:bg-[#1e6b38]/20 dark:bg-[#c6f19d]/15 dark:text-[#c6f19d]"
                              >
                                <Play className="h-3.5 w-3.5" />
                              </button>
                              <button
                                type="button"
                                onClick={() => removeSegment(idx)}
                                title={t('apps.dubbing.seg_delete')}
                                className="inline-flex h-7 w-7 items-center justify-center rounded-lg text-rose-600 hover:bg-rose-500/12 dark:text-rose-400"
                              >
                                <Trash2 className="h-3.5 w-3.5" />
                              </button>
                            </div>
                          </div>

                          {seg.text_orig && (
                            <p className="text-[11px] text-slate-500 dark:text-slate-400">
                              <span className="font-semibold">{t('apps.dubbing.seg_orig')}:</span>{' '}
                              {seg.text_orig}
                            </p>
                          )}

                          <textarea
                            rows={2}
                            value={seg.text_es}
                            placeholder={t('apps.dubbing.seg_es')}
                            onChange={(e) => updateSegment(idx, { text_es: e.target.value })}
                            className="w-full resize-y rounded-lg border border-slate-200 bg-white/85 px-2.5 py-1.5 text-xs text-slate-900 outline-none focus:border-[#1e6b38] dark:border-slate-700 dark:bg-black/25 dark:text-white dark:focus:border-[#c6f19d]"
                          />
                        </div>
                      );
                    })
                  )}
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Confirmación restaurar original */}
        {confirmRestore && (
          <div className="border-t border-rose-500/30 bg-rose-500/10 px-4 py-3 sm:px-5">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
              <div>
                <p className="font-semibold text-rose-700 dark:text-rose-300">
                  {t('apps.dubbing.restore_confirm_title')}
                </p>
                <p className="text-rose-600/90 dark:text-rose-200/90">
                  {t('apps.dubbing.restore_confirm_body')}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={savingMode !== null}
                  onClick={() => setConfirmRestore(false)}
                  className="cockpit-subtile min-h-[34px] rounded-xl px-3 text-xs font-semibold"
                >
                  {t('status.power_confirm_cancel')}
                </button>
                <button
                  type="button"
                  disabled={savingMode !== null}
                  onClick={() => void handleRestoreOriginal()}
                  className="cockpit-btn-off inline-flex min-h-[34px] items-center gap-1.5 rounded-xl px-3 text-xs font-semibold"
                >
                  {savingMode === 'restore' && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                  <span>{t('apps.dubbing.btn_restore_orig')}</span>
                </button>
              </div>
            </div>
          </div>
        )}

        {/* Pie de acciones */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200/80 px-4 py-3 sm:px-5 dark:border-slate-800">
          <div>
            {detail?.has_backup && (
              <button
                type="button"
                disabled={savingMode !== null}
                onClick={() => setConfirmRestore(true)}
                className="inline-flex min-h-[36px] items-center gap-1.5 rounded-xl bg-rose-500/12 px-3 text-xs font-semibold text-rose-700 hover:bg-rose-500/20 dark:text-rose-300 disabled:opacity-50"
              >
                <Undo2 className="h-3.5 w-3.5" />
                <span>{t('apps.dubbing.btn_restore_orig')}</span>
              </button>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={savingMode !== null || loading}
              onClick={() => void handleSave(false)}
              className="cockpit-subtile inline-flex min-h-[36px] items-center gap-1.5 rounded-xl px-3 text-xs font-semibold text-slate-700 hover:text-slate-900 dark:text-slate-200 dark:hover:text-white disabled:opacity-50"
            >
              {savingMode === 'subs' ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Save className="h-3.5 w-3.5" />
              )}
              <span>{t('apps.dubbing.btn_save_subs')}</span>
            </button>

            <button
              type="button"
              disabled={savingMode !== null || loading || segments.length === 0 || redubRunningForVideo}
              onClick={() => void handleSave(true)}
              className="cockpit-btn-accent inline-flex min-h-[36px] items-center gap-1.5 rounded-xl px-3.5 text-xs font-semibold disabled:opacity-50"
            >
              {savingMode === 'redub' || redubRunningForVideo ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Sparkles className="h-3.5 w-3.5" />
              )}
              <span>{t('apps.dubbing.btn_save_redub')}</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

export const VideoDubbingPanel: React.FC<VideoDubbingPanelProps> = ({
  summary,
  theme = 'light',
  onNotify,
}) => {
  const { t } = useI18n();
  const [statusData, setStatusData] = useState<DubbingStatusPayload | null>(null);
  const [loading, setLoading] = useState(false);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>('DUBBED');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [debouncedQuery, setDebouncedQuery] = useState<string>('');
  const [showTechnical, setShowTechnical] = useState(false);
  const [editingVideo, setEditingVideo] = useState<DubbingVideoItem | null>(null);
  const [elapsedDriftSec, setElapsedDriftSec] = useState(0);

  const reqSeqRef = useRef(0);
  const abortRef = useRef<AbortController | null>(null);
  const prevBatchRunningRef = useRef<boolean>(false);

  useEffect(() => {
    const id = window.setTimeout(() => setDebouncedQuery(searchQuery.trim()), 280);
    return () => window.clearTimeout(id);
  }, [searchQuery]);

  const loadFullStatus = useCallback(
    async (opts?: { silent?: boolean }) => {
      const seq = ++reqSeqRef.current;
      abortRef.current?.abort();
      const ctrl = new AbortController();
      abortRef.current = ctrl;
      if (!opts?.silent) setLoading(true);
      try {
        const qs = new URLSearchParams({
          status: statusFilter,
          q: debouncedQuery,
          limit: '150',
          offset: '0',
        });
        const res = await apiFetchJson<DubbingStatusPayload>(`/api/dubbing/status?${qs.toString()}`, {
          signal: ctrl.signal,
        });
        if (ctrl.signal.aborted || seq !== reqSeqRef.current) return;
        if (res.ok && res.data) {
          setStatusData(res.data);
        }
      } finally {
        if (!opts?.silent && seq === reqSeqRef.current) setLoading(false);
      }
    },
    [statusFilter, debouncedQuery]
  );

  useEffect(() => {
    void loadFullStatus();
    return () => {
      abortRef.current?.abort();
    };
  }, [loadFullStatus]);

  const effectiveSummary: DubbingSummary = {
    installed: false,
    ...(statusData?.summary ?? {}),
    ...(summary ?? {}),
    scan_progress: summary?.scan_progress ?? statusData?.summary?.scan_progress ?? null,
    resource_usage: summary?.resource_usage ?? statusData?.summary?.resource_usage ?? null,
  };
  const installed = Boolean(effectiveSummary.installed);
  const serviceActive = Boolean(effectiveSummary.service_active);
  const batchRunning = Boolean(effectiveSummary.batch_running || statusData?.batch_state?.running);
  const batchMode = effectiveSummary.batch_mode || statusData?.batch_state?.mode || '';
  const scanProgress = effectiveSummary.scan_progress ?? null;
  const resourceUsage = effectiveSummary.resource_usage ?? null;
  const scanActive = Boolean(scanProgress?.active || batchRunning || serviceActive);

  useEffect(() => {
    if (!scanActive) {
      setElapsedDriftSec(0);
      return;
    }
    setElapsedDriftSec(0);
    const id = window.setInterval(() => {
      if (!document.hidden) setElapsedDriftSec((prev) => prev + 1);
    }, 1000);
    return () => window.clearInterval(id);
  }, [scanActive, scanProgress?.updated_at]);

  useEffect(() => {
    if (!installed || !scanActive) return;
    const id = window.setInterval(() => {
      if (!document.hidden) void loadFullStatus({ silent: true });
    }, 3000);
    return () => window.clearInterval(id);
  }, [installed, scanActive, loadFullStatus]);

  useEffect(() => {
    const wasRunning = prevBatchRunningRef.current;
    prevBatchRunningRef.current = batchRunning;
    if (wasRunning && !batchRunning) {
      void loadFullStatus({ silent: true });
    }
  }, [batchRunning, loadFullStatus]);

  const runAction = async (actionKey: string, payload: Record<string, unknown>) => {
    setBusyAction(actionKey);
    try {
      const res = await apiFetchJson<{ ok?: boolean; message?: string; error?: string }>(
        '/api/dubbing/action',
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

  const videos = statusData?.videos ?? [];
  const totalFiltered = statusData?.total_filtered ?? videos.length;
  const logs = statusData?.logs ?? [];
  const events = statusData?.recent_events ?? [];
  const snapshotsCount = statusData?.history_snapshots?.length ?? 0;

  const statusBadge = !installed
    ? t('apps.dubbing.not_installed')
    : batchRunning && batchMode === 'redub'
      ? t('apps.dubbing.status_redubbing')
      : batchRunning
        ? t('apps.dubbing.status_batch')
        : serviceActive
          ? t('apps.dubbing.status_active')
          : t('apps.dubbing.status_inactive');

  const liveElapsedSec =
    scanProgress && scanProgress.active
      ? (scanProgress.elapsed_sec ?? 0) + elapsedDriftSec
      : (scanProgress?.elapsed_sec ?? 0);

  return (
    <section className="cockpit-bento p-5">
      {/* Capa 1: Cabecera ejecutiva */}
      <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-slate-200/70 dark:border-slate-800">
        <div className="flex items-center gap-2.5">
          <span className="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-[#1e6b38]/12 text-[#1e6b38] dark:bg-[#c6f19d]/15 dark:text-[#c6f19d]">
            <Languages className="h-4 w-4" />
          </span>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="font-display text-base font-semibold text-slate-900 dark:text-white">
                {t('apps.dubbing.title')}
              </h2>
              <span
                className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                  serviceActive || batchRunning
                    ? 'bg-[#1e6b38]/15 text-[#1e6b38] dark:bg-[#c6f19d]/15 dark:text-[#c6f19d]'
                    : 'bg-slate-200/80 text-slate-600 dark:bg-slate-800 dark:text-slate-300'
                }`}
              >
                <CheckCircle2 className="h-3 w-3" />
                {statusBadge}
              </span>
              {installed && (
                <>
                  <span
                    className={`inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-medium ${
                      effectiveSummary.ollama_online
                        ? 'bg-emerald-500/12 text-emerald-700 dark:text-emerald-300'
                        : 'bg-amber-500/15 text-amber-700 dark:text-amber-300'
                    }`}
                  >
                    {effectiveSummary.ollama_online
                      ? t('apps.dubbing.ollama_online')
                      : t('apps.dubbing.ollama_offline')}
                  </span>
                  {effectiveSummary.ollama_model && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2 py-0.5 font-mono text-[10px] font-medium text-slate-600 dark:bg-slate-800/80 dark:text-slate-300">
                      <Cpu className="h-3 w-3" />
                      {t('apps.dubbing.engine_badge', { model: effectiveSummary.ollama_model })}
                    </span>
                  )}
                </>
              )}
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              {t('apps.dubbing.subtitle')}
            </p>
          </div>
        </div>

        <button
          type="button"
          disabled={loading}
          onClick={() => void loadFullStatus()}
          className="cockpit-subtile inline-flex min-h-[38px] items-center gap-1.5 px-3 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          <span>{t('apps.dubbing.btn_refresh')}</span>
        </button>
      </div>

      {!installed ? (
        <div className="mt-4 cockpit-subtile rounded-xl px-4 py-4 text-xs text-slate-500 dark:text-slate-400">
          {t('apps.dubbing.not_installed')}
        </div>
      ) : (
        <>
          {/* Botonera de control */}
          <div className="mt-4 flex flex-wrap items-center gap-2">
            {!serviceActive ? (
              <button
                type="button"
                disabled={busyAction !== null}
                onClick={() => void runAction('start', { action: 'start' })}
                className="cockpit-btn-accent inline-flex min-h-[38px] items-center gap-1.5 rounded-xl px-3.5 text-xs font-semibold disabled:opacity-50"
              >
                <Play className="h-3.5 w-3.5" />
                <span>{t('apps.dubbing.btn_start')}</span>
              </button>
            ) : (
              <button
                type="button"
                disabled={busyAction !== null}
                onClick={() => void runAction('stop', { action: 'stop' })}
                className="cockpit-btn-off inline-flex min-h-[38px] items-center gap-1.5 rounded-xl px-3.5 text-xs font-semibold disabled:opacity-50"
              >
                <Square className="h-3.5 w-3.5" />
                <span>{t('apps.dubbing.btn_stop')}</span>
              </button>
            )}

            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() => void runAction('restart', { action: 'restart' })}
              className="cockpit-subtile inline-flex min-h-[38px] items-center gap-1.5 px-3 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800 disabled:opacity-50"
            >
              <RotateCw className="h-3.5 w-3.5" />
              <span>{t('apps.dubbing.btn_restart')}</span>
            </button>

            <button
              type="button"
              disabled={busyAction !== null || batchRunning}
              onClick={() => void runAction('process_batch', { action: 'process_batch', limit: 5 })}
              className="cockpit-subtile inline-flex min-h-[38px] items-center gap-1.5 px-3 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800 disabled:opacity-50"
            >
              {batchRunning ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Sparkles className="h-3.5 w-3.5 text-[#1e6b38] dark:text-[#c6f19d]" />
              )}
              <span>{t('apps.dubbing.btn_batch')}</span>
            </button>

            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() => void runAction('scan_library', { action: 'scan_library' })}
              className="cockpit-subtile inline-flex min-h-[38px] items-center gap-1.5 px-3 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800 disabled:opacity-50"
            >
              <Search className="h-3.5 w-3.5" />
              <span>{t('apps.dubbing.btn_scan')}</span>
            </button>

            {!effectiveSummary.ollama_online && (
              <button
                type="button"
                disabled={busyAction !== null}
                onClick={() => void runAction('start_ollama', { action: 'start_ollama' })}
                className="inline-flex min-h-[38px] items-center gap-1.5 rounded-xl bg-amber-500/15 px-3 text-xs font-semibold text-amber-700 hover:bg-amber-500/25 dark:text-amber-300 disabled:opacity-50"
              >
                <Play className="h-3.5 w-3.5" />
                <span>{t('apps.dubbing.btn_start_ollama')}</span>
              </button>
            )}
          </div>

          {/* Progreso en vivo + Consumo de recursos cgroup v2 */}
          {(scanProgress || resourceUsage) && (
            <div className="cockpit-subtile mt-4 space-y-3 p-3.5 sm:p-4">
              {scanProgress && (
                <>
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="min-w-0 flex-1 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-xs font-semibold text-slate-800 dark:text-slate-100">
                          {t('apps.dubbing.progress_title')}
                        </span>
                        <span
                          className={`inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                            scanProgress.active
                              ? 'bg-emerald-500/15 text-[#1e6b38] dark:text-[#c6f19d]'
                              : 'bg-slate-200/80 text-slate-600 dark:bg-slate-800 dark:text-slate-300'
                          }`}
                        >
                          {statusBadge}
                        </span>
                      </div>
                      {scanProgress.current_filename && (
                        <p className="truncate font-mono text-[11px] text-slate-500 dark:text-slate-400">
                          {t('apps.dubbing.current_file', { name: scanProgress.current_filename })}
                        </p>
                      )}
                    </div>
                    <RadialKpiGauge
                      value={Math.max(0, Math.min(100, Number(scanProgress.progress_pct ?? 0)))}
                      size={52}
                      strokeWidth={4.5}
                      theme={theme}
                    />
                  </div>

                  <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200/80 dark:bg-slate-800">
                    <div
                      className="h-full rounded-full bg-[#1e6b38] transition-all duration-500 dark:bg-[#c6f19d]"
                      style={{
                        width: `${Math.max(0, Math.min(100, Number(scanProgress.progress_pct ?? 0)))}%`,
                      }}
                    />
                  </div>

                  <div className="grid grid-cols-2 gap-2 sm:grid-cols-6">
                    <div className="rounded-xl bg-white/60 px-2.5 py-2 dark:bg-black/20">
                      <p className="text-[10px] text-slate-500 dark:text-slate-400">
                        {t('apps.dubbing.kpi_dubbed')}
                      </p>
                      <p className="font-mono text-xs font-bold tabular-nums text-[#1e6b38] dark:text-[#c6f19d]">
                        {effectiveSummary.dubbed_videos ?? 0}
                      </p>
                    </div>
                    <div className="rounded-xl bg-white/60 px-2.5 py-2 dark:bg-black/20">
                      <p className="text-[10px] text-slate-500 dark:text-slate-400">
                        {t('apps.dubbing.kpi_pending')}
                      </p>
                      <p className="font-mono text-xs font-bold tabular-nums text-slate-900 dark:text-white">
                        {effectiveSummary.pending_videos ?? 0}
                      </p>
                    </div>
                    <div className="rounded-xl bg-white/60 px-2.5 py-2 dark:bg-black/20">
                      <p className="text-[10px] text-slate-500 dark:text-slate-400">
                        {t('apps.dubbing.kpi_skipped')}
                      </p>
                      <p className="font-mono text-xs font-bold tabular-nums text-slate-900 dark:text-white">
                        {effectiveSummary.skipped_videos ?? 0}
                      </p>
                    </div>
                    <div className="rounded-xl bg-white/60 px-2.5 py-2 dark:bg-black/20">
                      <p className="text-[10px] text-slate-500 dark:text-slate-400">
                        {t('apps.dubbing.kpi_errors')}
                      </p>
                      <p className="font-mono text-xs font-bold tabular-nums text-rose-600 dark:text-rose-400">
                        {effectiveSummary.error_videos ?? 0}
                      </p>
                    </div>
                    <div className="rounded-xl bg-white/60 px-2.5 py-2 dark:bg-black/20">
                      <p className="text-[10px] text-slate-500 dark:text-slate-400">
                        {t('apps.videoface.progress_elapsed')}
                      </p>
                      <p className="font-mono text-xs font-bold tabular-nums text-slate-900 dark:text-white">
                        {scanProgress.active || liveElapsedSec > 0 ? formatDurationSec(liveElapsedSec) : '—'}
                      </p>
                    </div>
                    <div className="rounded-xl bg-white/60 px-2.5 py-2 dark:bg-black/20">
                      <p className="text-[10px] text-slate-500 dark:text-slate-400">
                        {t('apps.videoface.progress_speed')}
                      </p>
                      <p className="font-mono text-xs font-bold tabular-nums text-slate-900 dark:text-white">
                        {scanProgress.videos_per_hour
                          ? `${scanProgress.videos_per_hour} víd/h`
                          : scanProgress.sec_per_video
                            ? `${scanProgress.sec_per_video} s/v`
                            : '—'}
                      </p>
                    </div>
                  </div>
                </>
              )}

              {resourceUsage && (
                <div className="border-t border-slate-200/70 pt-3 dark:border-slate-700/60">
                  <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                    <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                      {t('apps.videoface.res_title')}
                    </span>
                    <span className="font-mono text-[10px] tabular-nums text-slate-500 dark:text-slate-400">
                      {resourceUsage.active
                        ? t('apps.videoface.res_tasks', {
                            procs: resourceUsage.pids_count ?? 0,
                            tasks: resourceUsage.tasks_count ?? 0,
                          })
                        : t('apps.videoface.res_idle')}
                    </span>
                  </div>

                  <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                    <div className="rounded-xl bg-white/60 px-2.5 py-2 dark:bg-black/20">
                      <div className="flex items-center justify-between gap-1 text-[10px]">
                        <span className="text-slate-500 dark:text-slate-400">{t('apps.videoface.res_cpu')}</span>
                        <span className="font-mono font-bold tabular-nums text-slate-900 dark:text-white">
                          {(resourceUsage.cpu_norm_pct ?? 0).toFixed(1)}%
                        </span>
                      </div>
                      <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-200/80 dark:bg-slate-800">
                        <div
                          className={`h-full rounded-full ${resBarClass(resourceUsage.cpu_norm_pct)}`}
                          style={{ width: `${Math.max(0, Math.min(100, resourceUsage.cpu_norm_pct ?? 0))}%` }}
                        />
                      </div>
                    </div>

                    <div className="rounded-xl bg-white/60 px-2.5 py-2 dark:bg-black/20">
                      <div className="flex items-center justify-between gap-1 text-[10px]">
                        <span className="text-slate-500 dark:text-slate-400">{t('apps.videoface.res_ram')}</span>
                        <span className="font-mono font-bold tabular-nums text-slate-900 dark:text-white">
                          {formatMemMb(resourceUsage.ram_mb)}
                        </span>
                      </div>
                      <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-200/80 dark:bg-slate-800">
                        <div
                          className={`h-full rounded-full ${resBarClass(resourceUsage.ram_pct)}`}
                          style={{ width: `${Math.max(0, Math.min(100, resourceUsage.ram_pct ?? 0))}%` }}
                        />
                      </div>
                    </div>

                    {resourceUsage.gpu_available && (
                      <>
                        <div className="rounded-xl bg-white/60 px-2.5 py-2 dark:bg-black/20">
                          <div className="flex items-center justify-between gap-1 text-[10px]">
                            <span className="text-slate-500 dark:text-slate-400">{t('apps.videoface.res_gpu')}</span>
                            <span className="font-mono font-bold tabular-nums text-slate-900 dark:text-white">
                              {(resourceUsage.gpu_util_pct ?? 0).toFixed(0)}%
                            </span>
                          </div>
                          <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-200/80 dark:bg-slate-800">
                            <div
                              className={`h-full rounded-full ${resBarClass(resourceUsage.gpu_util_pct)}`}
                              style={{ width: `${Math.max(0, Math.min(100, resourceUsage.gpu_util_pct ?? 0))}%` }}
                            />
                          </div>
                        </div>

                        <div className="rounded-xl bg-white/60 px-2.5 py-2 dark:bg-black/20">
                          <div className="flex items-center justify-between gap-1 text-[10px]">
                            <span className="text-slate-500 dark:text-slate-400">{t('apps.videoface.res_vram')}</span>
                            <span className="font-mono font-bold tabular-nums text-slate-900 dark:text-white">
                              {formatMemMb(resourceUsage.vram_mb)}
                            </span>
                          </div>
                          <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-200/80 dark:bg-slate-800">
                            <div
                              className={`h-full rounded-full ${resBarClass(resourceUsage.vram_pct)}`}
                              style={{ width: `${Math.max(0, Math.min(100, resourceUsage.vram_pct ?? 0))}%` }}
                            />
                          </div>
                        </div>
                      </>
                    )}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Capa 2: Filtros + Buscador + Biblioteca de vídeos traducidos */}
          <div className="mt-5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                {t('apps.dubbing.videos_title')} ({totalFiltered})
              </h3>

              <div className="flex flex-wrap items-center gap-1.5">
                {[
                  { id: 'DUBBED', label: t('apps.dubbing.filter_dubbed') },
                  { id: 'PENDING', label: t('apps.dubbing.filter_pending') },
                  { id: 'ERROR', label: t('apps.dubbing.filter_error') },
                  { id: 'SKIPPED', label: t('apps.dubbing.filter_skipped') },
                  { id: 'ALL', label: t('apps.dubbing.filter_all') },
                ].map((flt) => (
                  <button
                    key={flt.id}
                    type="button"
                    onClick={() => setStatusFilter(flt.id)}
                    className={`rounded-xl px-2.5 py-1 text-xs font-semibold transition-colors ${
                      statusFilter === flt.id
                        ? 'bg-[#1e6b38] text-white dark:bg-[#c6f19d] dark:text-[#0a140b]'
                        : 'cockpit-subtile text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white'
                    }`}
                  >
                    {flt.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder={t('apps.dubbing.search_placeholder')}
                className="cockpit-subtile min-h-[36px] w-full pl-9 pr-3 text-xs text-slate-900 outline-none focus:border-[#1e6b38] dark:text-white dark:focus:border-[#c6f19d]"
              />
            </div>

            {videos.length === 0 ? (
              <div className="cockpit-subtile rounded-xl px-4 py-4 text-center text-xs text-slate-500 dark:text-slate-400">
                {t('apps.dubbing.videos_empty')}
              </div>
            ) : (
              <div className="grid gap-3 [grid-template-columns:repeat(auto-fit,minmax(285px,1fr))]">
                {videos.map((v) => {
                  const isDubbed = v.status === 'DUBBED';
                  return (
                    <div key={v.video_id} className="cockpit-subtile flex flex-col justify-between gap-2.5 p-3">
                      <div className="flex items-start gap-3">
                        <button
                          type="button"
                          onClick={() => setEditingVideo(v)}
                          className="shrink-0 overflow-hidden rounded-xl border border-slate-200/80 dark:border-slate-700/80 cursor-pointer"
                        >
                          <DubbingThumb
                            videoId={v.video_id}
                            alt={v.filename}
                            className="h-16 w-24 object-cover"
                            fallback={
                              <div className="flex h-16 w-24 items-center justify-center bg-slate-200/70 text-slate-500 dark:bg-slate-800/80 dark:text-slate-400">
                                <Film className="h-6 w-6" />
                              </div>
                            }
                          />
                        </button>
                        <div className="min-w-0 flex-1">
                          <p className="truncate text-sm font-semibold text-slate-900 dark:text-white" title={v.filename}>
                            {v.filename}
                          </p>
                          <p className="truncate font-mono text-[11px] text-slate-500 dark:text-slate-400" title={v.folder}>
                            {v.folder !== '.' ? v.folder : '/'}
                          </p>
                          <div className="mt-1 flex flex-wrap items-center gap-1.5 text-[10px]">
                            <span
                              className={`rounded-full px-2 py-0.5 font-semibold ${
                                isDubbed
                                  ? 'bg-[#1e6b38]/15 text-[#1e6b38] dark:bg-[#c6f19d]/18 dark:text-[#c6f19d]'
                                  : v.status === 'ERROR'
                                    ? 'bg-rose-500/15 text-rose-600 dark:text-rose-300'
                                    : 'bg-slate-200/80 text-slate-600 dark:bg-slate-800 dark:text-slate-300'
                              }`}
                            >
                              {v.status}
                            </span>
                            {v.detected_lang && (
                              <span className="rounded-full bg-slate-100 px-1.5 py-0.5 font-mono uppercase text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                                {v.detected_lang} → ES
                              </span>
                            )}
                            {v.dialogue_count > 0 && (
                              <span className="font-mono text-slate-500 dark:text-slate-400">
                                {t('apps.dubbing.dialogues_badge', { count: v.dialogue_count })}
                              </span>
                            )}
                          </div>
                        </div>
                      </div>

                      {v.error_msg && (
                        <p className="line-clamp-2 text-[11px] text-rose-600 dark:text-rose-300">
                          {v.error_msg}
                        </p>
                      )}

                      <div className="flex flex-wrap items-center justify-end gap-1.5 pt-1">
                        {v.status !== 'PENDING' && (
                          <button
                            type="button"
                            disabled={busyAction !== null}
                            onClick={() =>
                              void runAction(`requeue-${v.video_id}`, {
                                action: 'requeue_video',
                                video_id: v.video_id,
                              })
                            }
                            className="cockpit-subtile inline-flex min-h-[32px] items-center gap-1 rounded-xl px-2.5 text-xs font-medium text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white disabled:opacity-50"
                          >
                            <RotateCcw className="h-3 w-3" />
                            <span>{t('apps.dubbing.btn_requeue')}</span>
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => setEditingVideo(v)}
                          className="cockpit-btn-accent inline-flex min-h-[32px] items-center gap-1.5 rounded-xl px-3 text-xs font-semibold"
                        >
                          <Play className="h-3 w-3" />
                          <span>{t('apps.dubbing.btn_watch_edit')}</span>
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* Capa 3: Desglose técnico bajo demanda */}
          <div className="mt-4 pt-3 border-t border-slate-200/70 dark:border-slate-800">
            <button
              type="button"
              onClick={() => setShowTechnical((v) => !v)}
              className="flex w-full items-center justify-between text-xs font-semibold text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white"
            >
              <span className="inline-flex items-center gap-2">
                <span>{t('apps.dubbing.technical_toggle')}</span>
                <span className="inline-flex items-center gap-1 font-mono text-[10px] font-normal text-slate-400">
                  <Database className="h-3 w-3" />
                  SQLite ({snapshotsCount})
                </span>
              </span>
              {showTechnical ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
            </button>

            {showTechnical && (
              <div className="mt-3 space-y-3">
                {events.length > 0 && (
                  <div className="cockpit-subtile p-3">
                    <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                      {t('apps.dubbing.events_title')}
                    </p>
                    <div className="max-h-40 space-y-1.5 overflow-y-auto text-xs">
                      {events.map((ev, i) => (
                        <div key={`${ev.ts}-${i}`} className="flex items-center justify-between gap-2 font-mono text-[11px]">
                          <span className={ev.ok ? 'text-[#1e6b38] dark:text-[#c6f19d]' : 'text-rose-600 dark:text-rose-300'}>
                            [{ev.action}] {ev.detail}
                          </span>
                          <span className="truncate text-slate-500 dark:text-slate-400">{ev.message}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                <div className="cockpit-subtile p-3">
                  <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    {t('apps.dubbing.logs_title')}
                  </p>
                  {logs.length === 0 ? (
                    <p className="text-xs text-slate-400">{t('apps.dubbing.logs_empty')}</p>
                  ) : (
                    <pre className="max-h-52 overflow-y-auto whitespace-pre-wrap break-all font-mono text-[11px] leading-relaxed text-slate-600 dark:text-slate-300">
                      {logs.join('\n')}
                    </pre>
                  )}
                </div>
              </div>
            )}
          </div>
        </>
      )}

      {editingVideo && (
        <DubbingEditorModal
          video={editingVideo}
          redubRunningForVideo={Boolean(
            batchRunning &&
              batchMode === 'redub' &&
              statusData?.batch_state?.video_id === editingVideo.video_id
          )}
          onClose={() => setEditingVideo(null)}
          onSaved={() => void loadFullStatus({ silent: true })}
          onNotify={onNotify}
        />
      )}
    </section>
  );
};
