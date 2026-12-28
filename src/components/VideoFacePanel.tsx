import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Calendar,
  Check,
  CheckCircle2,
  CheckSquare,
  ChevronDown,
  ChevronUp,
  Clock,
  Cpu,
  Database,
  ExternalLink,
  Eye,
  Film,
  Loader2,
  MapPin,
  Play,
  RefreshCw,
  RotateCw,
  ScanFace,
  Sparkles,
  Square,
  Trash2,
  Undo2,
  User,
  UserPlus,
  Users,
  X,
} from 'lucide-react';
import {
  ThemeMode,
  VideoFaceGroupDetailPayload,
  VideoFaceGroupItem,
  VideoFacePersonItem,
  VideoFaceStatusPayload,
  VideoFaceSummary,
} from '../types/telemetry';
import { apiFetchJson, buildApiHeaders } from '../utils/api';
import { useI18n } from '../i18n';
import { RadialKpiGauge } from './DataVizPrimitives';

interface VideoFacePanelProps {
  summary?: VideoFaceSummary;
  theme?: ThemeMode;
  onNotify?: (msg: string, isError?: boolean) => void;
}

function normalizeSearch(s: string): string {
  return s
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .trim();
}

function formatVideoDuration(durationMs?: number): string {
  const ms = Number(durationMs || 0);
  if (!Number.isFinite(ms) || ms <= 0) return '';
  const totalSec = Math.max(1, Math.round(ms / 1000));
  const hrs = Math.floor(totalSec / 3600);
  const mins = Math.floor((totalSec % 3600) / 60);
  const secs = totalSec % 60;
  if (hrs > 0) {
    return `${hrs}:${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
  }
  return `${mins}:${String(secs).padStart(2, '0')}`;
}

function formatTakenAt(raw?: string, locale?: string): string {
  const s = String(raw || '').trim();
  if (!s) return '';
  const d = new Date(s);
  const ts = d.getTime();
  if (!Number.isFinite(ts)) return s.slice(0, 16);
  return d.toLocaleString(locale || undefined, {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function formatScanElapsed(secRaw?: number | null): string {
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

const AuthThumb: React.FC<{
  url: string;
  enabled: boolean;
  alt: string;
  className: string;
  fallback: React.ReactNode;
  eager?: boolean;
}> = ({ url, enabled, alt, className, fallback, eager = false }) => {
  const [src, setSrc] = useState<string>('');
  const [isVisible, setIsVisible] = useState<boolean>(
    eager || typeof IntersectionObserver === 'undefined'
  );
  const holderRef = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    if (isVisible || eager || !enabled || !url) return;
    const node = holderRef.current;
    if (!node || typeof IntersectionObserver === 'undefined') {
      setIsVisible(true);
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          setIsVisible(true);
          observer.disconnect();
        }
      },
      { rootMargin: '300px' }
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, [isVisible, eager, enabled, url]);

  useEffect(() => {
    setSrc('');
    if (!enabled || !url || !isVisible) {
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
  }, [url, enabled, isVisible]);

  if (!src) {
    return (
      <span ref={holderRef} className="inline-flex">
        {fallback}
      </span>
    );
  }
  return <img src={src} alt={alt} className={className} />;
};

const AuthVideoPlayer: React.FC<{ assetId: string }> = ({ assetId }) => {
  const { t } = useI18n();
  const directUrl = `/api/videoface/asset-video?asset_id=${encodeURIComponent(assetId)}`;
  const [src, setSrc] = useState<string>(directUrl);
  const [loadingFallback, setLoadingFallback] = useState<boolean>(false);
  const [playbackError, setPlaybackError] = useState<string | null>(null);
  const [retryNonce, setRetryNonce] = useState<number>(0);
  const [openingExternal, setOpeningExternal] = useState<boolean>(false);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const triedBlobRef = useRef(false);
  const blobUrlRef = useRef<string>('');
  const abortCtrlRef = useRef<AbortController | null>(null);
  const activeAssetRef = useRef<string>(assetId);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      abortCtrlRef.current?.abort();
      abortCtrlRef.current = null;
    };
  }, []);

  useEffect(() => {
    activeAssetRef.current = assetId;
    abortCtrlRef.current?.abort();
    abortCtrlRef.current = null;
    triedBlobRef.current = false;
    setPlaybackError(null);
    setLoadingFallback(false);
    if (blobUrlRef.current) {
      URL.revokeObjectURL(blobUrlRef.current);
      blobUrlRef.current = '';
    }
    setSrc(`/api/videoface/asset-video?asset_id=${encodeURIComponent(assetId)}`);
    return () => {
      abortCtrlRef.current?.abort();
      abortCtrlRef.current = null;
      if (blobUrlRef.current) {
        URL.revokeObjectURL(blobUrlRef.current);
        blobUrlRef.current = '';
      }
    };
  }, [assetId, retryNonce]);

  useEffect(() => {
    const el = videoRef.current;
    if (!el || playbackError) return;
    try {
      void el.play().catch(() => {
        // El usuario puede pulsar Play si el navegador bloquea la reproducción automática
      });
    } catch {
      // Ignorar errores de ciclo de montaje
    }
  }, [src, playbackError]);

  const handleVideoError = () => {
    if (triedBlobRef.current) {
      setLoadingFallback(false);
      setPlaybackError(t('apps.videoface.video_err_browser'));
      return;
    }
    triedBlobRef.current = true;
    setLoadingFallback(true);
    setPlaybackError(null);
    const requestedId = assetId;
    abortCtrlRef.current?.abort();
    const ctrl = new AbortController();
    abortCtrlRef.current = ctrl;
    void (async () => {
      try {
        const res = await fetch(
          `/api/videoface/asset-video?asset_id=${encodeURIComponent(requestedId)}`,
          { headers: buildApiHeaders(), credentials: 'same-origin', signal: ctrl.signal }
        );
        if (!mountedRef.current || ctrl.signal.aborted || activeAssetRef.current !== requestedId) return;
        if (!res.ok) {
          setLoadingFallback(false);
          setPlaybackError(t('apps.videoface.video_err_http', { code: res.status }));
          return;
        }
        const blob = await res.blob();
        if (!mountedRef.current || ctrl.signal.aborted || activeAssetRef.current !== requestedId) return;
        const objUrl = URL.createObjectURL(blob);
        if (blobUrlRef.current) {
          URL.revokeObjectURL(blobUrlRef.current);
        }
        blobUrlRef.current = objUrl;
        setLoadingFallback(false);
        setSrc(objUrl);
      } catch {
        if (!mountedRef.current || ctrl.signal.aborted || activeAssetRef.current !== requestedId) return;
        setLoadingFallback(false);
        setPlaybackError(t('apps.videoface.video_err_network'));
      }
    })();
  };

  const openUrlInNewTab = (targetUrl: string) => {
    const a = document.createElement('a');
    a.href = targetUrl;
    a.target = '_blank';
    a.rel = 'noopener noreferrer';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
  };

  const handleOpenInTab = async () => {
    if (blobUrlRef.current) {
      openUrlInNewTab(blobUrlRef.current);
      return;
    }
    if (openingExternal) return;
    setOpeningExternal(true);
    try {
      const res = await fetch(directUrl, {
        headers: buildApiHeaders(),
        credentials: 'same-origin',
      });
      if (res.ok) {
        const blob = await res.blob();
        const objUrl = URL.createObjectURL(blob);
        if (blobUrlRef.current) {
          URL.revokeObjectURL(blobUrlRef.current);
        }
        blobUrlRef.current = objUrl;
        openUrlInNewTab(objUrl);
        return;
      }
    } catch {
      // Fallback abajo
    } finally {
      if (mountedRef.current) setOpeningExternal(false);
    }
    openUrlInNewTab(directUrl);
  };

  return (
    <div className="relative aspect-video w-full bg-black">
      <video
        ref={videoRef}
        key={src}
        controls
        autoPlay
        playsInline
        preload="metadata"
        onLoadedData={() => {
          setPlaybackError(null);
          setLoadingFallback(false);
        }}
        onError={handleVideoError}
        className="h-full w-full bg-black object-contain"
        src={src}
      />
      {loadingFallback && (
        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center gap-2 bg-slate-950/75 px-3 text-center text-xs text-slate-200">
          <Loader2 className="h-5 w-5 animate-spin text-white" />
          <span>{t('apps.videoface.modal_loading')}</span>
        </div>
      )}
      {playbackError && !loadingFallback && (
        <div className="absolute inset-0 flex flex-col items-center justify-center gap-2.5 bg-slate-950/90 px-4 text-center">
          <p className="text-xs font-medium text-rose-300">{playbackError}</p>
          <div className="flex flex-wrap items-center justify-center gap-2">
            <button
              type="button"
              onClick={() => setRetryNonce((n) => n + 1)}
              className="inline-flex items-center gap-1 rounded-lg bg-white/10 px-2.5 py-1 text-[11px] font-medium text-white hover:bg-white/20"
            >
              <RotateCw className="h-3 w-3" />
              <span>{t('common.retry')}</span>
            </button>
            <button
              type="button"
              disabled={openingExternal}
              onClick={() => void handleOpenInTab()}
              className="inline-flex items-center gap-1 rounded-lg border border-white/20 px-2.5 py-1 text-[11px] font-medium text-slate-200 hover:bg-white/10 disabled:opacity-50"
            >
              <ExternalLink className="h-3 w-3" />
              <span>{t('apps.videoface.video_open_new')}</span>
            </button>
          </div>
        </div>
      )}
    </div>
  );
};

const ImmichPersonAutocomplete: React.FC<{
  value: string;
  people: VideoFacePersonItem[];
  placeholder: string;
  onChange: (nextVal: string) => void;
  onSubmit?: (finalVal: string) => void;
  isGroupInput?: boolean;
}> = ({ value, people, placeholder, onChange, onSubmit, isGroupInput = false }) => {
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
      e.stopPropagation();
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
          data-vf-group-input={isGroupInput ? 'true' : undefined}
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
                    eager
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

const VideoFaceGroupModal: React.FC<{
  groupNo: number;
  initialGroup?: VideoFaceGroupItem;
  people: VideoFacePersonItem[];
  assignValue: string;
  createNew: boolean;
  busy: boolean;
  onAssignValueChange: (val: string) => void;
  onCreateNewChange: (checked: boolean) => void;
  onAssign: (forcedName?: string) => Promise<boolean>;
  onClustersDeleted?: () => Promise<void> | void;
  onNotify?: (msg: string, isError?: boolean) => void;
  onClose: () => void;
}> = ({
  groupNo,
  initialGroup,
  people,
  assignValue,
  createNew,
  busy,
  onAssignValueChange,
  onCreateNewChange,
  onAssign,
  onClustersDeleted,
  onNotify,
  onClose,
}) => {
  const { t, locale } = useI18n();
  const [detail, setDetail] = useState<VideoFaceGroupDetailPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState('');
  const [highlightedAssetId, setHighlightedAssetId] = useState<string | null>(null);
  const [playingVideos, setPlayingVideos] = useState<Record<string, boolean>>({});
  const [selectionMode, setSelectionMode] = useState(false);
  const [selectedClusterIds, setSelectedClusterIds] = useState<Set<number>>(() => new Set());
  const [lastClickedIdx, setLastClickedIdx] = useState<number | null>(null);
  const [confirmDeleteOpen, setConfirmDeleteOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const videoCardRefs = useRef<Record<string, HTMLDivElement | null>>({});
  const loadSeqRef = useRef(0);

  const loadDetail = useCallback(async () => {
    const seq = ++loadSeqRef.current;
    setLoading(true);
    setErrorMsg('');
    try {
      const res = await apiFetchJson<VideoFaceGroupDetailPayload>(
        `/api/videoface/group-detail?group_no=${encodeURIComponent(String(groupNo))}`
      );
      if (seq !== loadSeqRef.current) return;
      if (res.ok && res.data && res.data.ok) {
        setDetail(res.data);
      } else {
        setErrorMsg(res.data?.error || res.error || t('apps.videoface.modal_error'));
      }
    } catch {
      if (seq === loadSeqRef.current) {
        setErrorMsg(t('apps.videoface.modal_error'));
      }
    } finally {
      if (seq === loadSeqRef.current) {
        setLoading(false);
      }
    }
  }, [groupNo, t]);

  useEffect(() => {
    setHighlightedAssetId(null);
    setPlayingVideos({});
    setSelectionMode(false);
    setSelectedClusterIds(new Set());
    setLastClickedIdx(null);
    setConfirmDeleteOpen(false);
    void loadDetail();
  }, [groupNo, loadDetail]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        if (confirmDeleteOpen) {
          setConfirmDeleteOpen(false);
        } else {
          onClose();
        }
      }
    };
    document.addEventListener('keydown', onKeyDown);
    return () => document.removeEventListener('keydown', onKeyDown);
  }, [onClose, confirmDeleteOpen]);

  const gMeta = detail?.group;
  const clusters = detail?.clusters ?? [];
  const videos = detail?.videos ?? [];
  const repClusterId = gMeta?.rep_cluster_id ?? initialGroup?.cluster_id ?? 0;
  const hasRepCrop = Boolean(gMeta?.has_crop ?? initialGroup?.has_crop);
  const videosCount = gMeta?.videos_count ?? initialGroup?.videos_count ?? videos.length;
  const clustersCount = gMeta?.clusters_count ?? initialGroup?.clusters_count ?? clusters.length;
  const observations = gMeta?.observations ?? initialGroup?.observations ?? 0;
  const bestDist = gMeta?.best_distance ?? initialGroup?.best_distance;
  const suggestedCandidates =
    gMeta?.suggested_candidates?.length
      ? gMeta.suggested_candidates
      : initialGroup?.suggested_candidates?.length
      ? initialGroup.suggested_candidates
      : gMeta?.suggested_person
      ? [gMeta.suggested_person]
      : initialGroup?.suggested_person
      ? [initialGroup.suggested_person]
      : [];

  const jumpToVideo = (assetId: string) => {
    setHighlightedAssetId(assetId);
    const el = videoCardRefs.current[assetId];
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
  };

  const toggleClusterSelection = (
    clusterId: number,
    index?: number,
    shiftKey?: boolean
  ) => {
    setSelectionMode(true);
    setSelectedClusterIds((prev) => {
      const next = new Set(prev);
      if (shiftKey && index !== undefined && lastClickedIdx !== null && clusters.length > 0) {
        const start = Math.min(lastClickedIdx, index);
        const end = Math.max(lastClickedIdx, index);
        for (let i = start; i <= end; i += 1) {
          const item = clusters[i];
          if (item) next.add(item.cluster_id);
        }
      } else if (next.has(clusterId)) {
        next.delete(clusterId);
      } else {
        next.add(clusterId);
      }
      return next;
    });
    if (index !== undefined) setLastClickedIdx(index);
  };

  const toggleVideoClusters = (videoClusters?: Array<{ cluster_id: number }>) => {
    const ids = (videoClusters ?? []).map((vc) => vc.cluster_id);
    if (ids.length === 0) return;
    const allSelected = ids.every((id) => selectedClusterIds.has(id));
    if (!allSelected) setSelectionMode(true);
    setSelectedClusterIds((prev) => {
      const next = new Set(prev);
      if (allSelected) {
        ids.forEach((id) => next.delete(id));
      } else {
        ids.forEach((id) => next.add(id));
      }
      return next;
    });
  };

  const handleConfirmDeleteSelected = async () => {
    const ids = Array.from(selectedClusterIds);
    if (ids.length === 0 || deleting) return;
    setDeleting(true);
    try {
      const res = await apiFetchJson<{
        ok?: boolean;
        message?: string;
        error?: string;
        deleted_count?: number;
        remaining_count?: number;
        group_empty?: boolean;
      }>('/api/videoface/action', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          action: 'delete_clusters',
          group_no: groupNo,
          cluster_ids: ids,
        }),
      });
      if (res.ok && res.data?.ok) {
        const deletedCnt = res.data.deleted_count ?? ids.length;
        const emptied = Boolean(res.data.group_empty);
        onNotify?.(
          res.data.message ||
            t(
              emptied ? 'apps.videoface.delete_group_emptied' : 'apps.videoface.delete_ok',
              { count: deletedCnt, group: groupNo }
            )
        );
        setSelectedClusterIds(new Set());
        setLastClickedIdx(null);
        setConfirmDeleteOpen(false);
        await onClustersDeleted?.();
        if (emptied) {
          onClose();
        } else {
          await loadDetail();
        }
      } else {
        onNotify?.(res.data?.error || res.error || t('apps.videoface.action_error'), true);
      }
    } finally {
      setDeleting(false);
    }
  };

  const triggerAssign = async (forcedName?: string) => {
    const ok = await onAssign(forcedName);
    if (ok) onClose();
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={t('apps.videoface.group_label', { n: groupNo })}
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-3 sm:p-5 backdrop-blur-sm"
    >
      <div className="cockpit-bento flex max-h-[92vh] w-full max-w-5xl flex-col overflow-hidden bg-white dark:bg-[#111f13] shadow-2xl border border-slate-200/80 dark:border-slate-700/80">
        {/* Cabecera del inspector */}
        <div className="flex items-center justify-between gap-3 border-b border-slate-200/80 px-4 py-3 sm:px-5 dark:border-slate-800">
          <div className="flex items-center gap-3 min-w-0">
            <AuthThumb
              url={`/api/videoface/crop?cluster_id=${repClusterId}`}
              enabled={Boolean(hasRepCrop && repClusterId)}
              alt={t('apps.videoface.group_label', { n: groupNo })}
              className="h-12 w-12 shrink-0 rounded-xl object-cover border border-slate-200 dark:border-slate-700"
              fallback={
                <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-slate-200/70 text-slate-500 dark:bg-slate-800 dark:text-slate-400">
                  <ScanFace className="h-5 w-5" />
                </div>
              }
            />
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="font-display text-base font-semibold text-slate-900 dark:text-white">
                  {t('apps.videoface.group_label', { n: groupNo })}
                </h3>
                {bestDist !== null && bestDist !== undefined && (
                  <span className="cockpit-subtile rounded-full px-2 py-0.5 font-mono text-[11px] text-slate-600 dark:text-slate-300">
                    dist {bestDist.toFixed(3)}
                  </span>
                )}
              </div>
              <p className="text-xs font-mono tabular-nums text-slate-500 dark:text-slate-400">
                {t('apps.videoface.modal_subtitle', {
                  videos: videosCount,
                  clusters: clustersCount,
                  obs: observations,
                })}
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label={t('apps.videoface.modal_close')}
            className="cockpit-subtile inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl text-slate-600 hover:bg-slate-200/70 dark:text-slate-300 dark:hover:bg-slate-800"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Contenido desplazable: todas las caras agrupadas + vídeos */}
        <div
          data-cockpit-scroll-contain="true"
          className="flex-1 overflow-y-auto px-4 py-4 sm:px-5 space-y-5"
        >
          {loading ? (
            <div className="flex items-center justify-center gap-2 py-12 text-xs text-slate-500 dark:text-slate-400">
              <RefreshCw className="h-4 w-4 animate-spin" />
              <span>{t('apps.videoface.modal_loading')}</span>
            </div>
          ) : errorMsg ? (
            <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-4 text-center text-xs text-rose-700 dark:text-rose-300">
              {errorMsg}
            </div>
          ) : (
            <>
              {/* Bloque 1: Todas las caras agrupadas + barra de selección para borrar erróneas en grupo */}
              <div>
                <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
                  <div className="min-w-0">
                    <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                      {t('apps.videoface.modal_faces_title', { count: clusters.length })}
                    </h4>
                    <p className="text-[11px] text-slate-500 dark:text-slate-400">
                      {selectionMode
                        ? t('apps.videoface.modal_faces_select_hint')
                        : t('apps.videoface.modal_faces_hint')}
                    </p>
                  </div>
                  {clusters.length > 0 && (
                    <div className="flex flex-wrap items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => {
                          setSelectionMode((prev) => {
                            if (prev) {
                              setSelectedClusterIds(new Set());
                              setLastClickedIdx(null);
                            }
                            return !prev;
                          });
                        }}
                        className={`inline-flex min-h-[30px] items-center gap-1.5 rounded-lg px-2.5 text-[11px] font-semibold transition ${
                          selectionMode
                            ? 'bg-slate-800 text-white dark:bg-slate-200 dark:text-slate-900'
                            : 'cockpit-subtile text-slate-700 hover:bg-slate-200/70 dark:text-slate-200 dark:hover:bg-slate-800'
                        }`}
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        <span>
                          {selectionMode
                            ? t('apps.videoface.select_mode_done')
                            : t('apps.videoface.select_mode_btn')}
                        </span>
                      </button>

                      {(selectionMode || selectedClusterIds.size > 0) && (
                        <>
                          <span className="rounded-md bg-rose-500/12 px-2 py-1 font-mono text-[11px] font-semibold tabular-nums text-rose-700 dark:text-rose-300">
                            {t('apps.videoface.selected_count', { count: selectedClusterIds.size })}
                          </span>
                          <button
                            type="button"
                            onClick={() => {
                              setSelectionMode(true);
                              setSelectedClusterIds(new Set(clusters.map((c) => c.cluster_id)));
                            }}
                            className="cockpit-subtile inline-flex min-h-[30px] items-center rounded-lg px-2 text-[11px] font-medium text-slate-700 hover:bg-slate-200/70 dark:text-slate-200 dark:hover:bg-slate-800"
                          >
                            {t('apps.videoface.select_all')}
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              setSelectedClusterIds(new Set());
                              setLastClickedIdx(null);
                            }}
                            disabled={selectedClusterIds.size === 0}
                            className="cockpit-subtile inline-flex min-h-[30px] items-center rounded-lg px-2 text-[11px] font-medium text-slate-700 hover:bg-slate-200/70 disabled:opacity-45 dark:text-slate-200 dark:hover:bg-slate-800"
                          >
                            {t('apps.videoface.clear_selection')}
                          </button>
                          <button
                            type="button"
                            disabled={selectedClusterIds.size === 0 || deleting || busy}
                            onClick={() => setConfirmDeleteOpen(true)}
                            className="cockpit-btn-off inline-flex min-h-[30px] items-center gap-1 rounded-lg px-2.5 text-[11px] font-semibold disabled:opacity-45"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                            <span>
                              {t('apps.videoface.delete_selected_btn', {
                                count: selectedClusterIds.size,
                              })}
                            </span>
                          </button>
                        </>
                      )}
                    </div>
                  )}
                </div>
                <div className="grid grid-cols-[repeat(auto-fill,minmax(78px,1fr))] gap-2">
                  {clusters.map((cl, idx) => {
                    const isSelectedVideo = highlightedAssetId === cl.asset_id;
                    const isChecked = selectedClusterIds.has(cl.cluster_id);
                    return (
                      <div
                        key={cl.cluster_id}
                        className={`cockpit-subtile group relative flex flex-col items-center overflow-hidden rounded-xl p-1 text-center transition-all ${
                          isChecked
                            ? 'ring-2 ring-rose-500 bg-rose-500/10 dark:ring-rose-400 dark:bg-rose-500/15'
                            : isSelectedVideo
                              ? 'ring-2 ring-[#1e6b38] dark:ring-[#c6f19d]'
                              : 'hover:ring-1 hover:ring-slate-400 dark:hover:ring-slate-500'
                        }`}
                      >
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            toggleClusterSelection(cl.cluster_id, idx, e.shiftKey);
                          }}
                          aria-label={t('apps.videoface.select_mode_btn')}
                          aria-pressed={isChecked}
                          className={`absolute right-1.5 top-1.5 z-10 flex h-5 w-5 items-center justify-center rounded-md border transition ${
                            isChecked
                              ? 'border-rose-600 bg-rose-600 text-white shadow'
                              : selectionMode
                                ? 'border-white/90 bg-black/55 text-transparent hover:border-rose-400'
                                : 'border-white/80 bg-black/50 text-transparent opacity-0 group-hover:opacity-100 focus:opacity-100'
                          }`}
                        >
                          <Check className="h-3 w-3 stroke-[3]" />
                        </button>
                        <button
                          type="button"
                          onClick={(e) => {
                            if (selectionMode || e.ctrlKey || e.metaKey || e.shiftKey) {
                              toggleClusterSelection(cl.cluster_id, idx, e.shiftKey);
                            } else {
                              jumpToVideo(cl.asset_id);
                            }
                          }}
                          title={cl.filename || cl.asset_id}
                          className="flex w-full flex-col items-center cursor-pointer"
                        >
                          <AuthThumb
                            url={`/api/videoface/crop?cluster_id=${cl.cluster_id}`}
                            enabled={Boolean(cl.has_crop)}
                            alt={cl.filename || `#${cl.cluster_id}`}
                            className="h-16 w-full rounded-lg object-cover"
                            fallback={
                              <div className="flex h-16 w-full items-center justify-center rounded-lg bg-slate-200/70 text-slate-500 dark:bg-slate-800 dark:text-slate-400">
                                <ScanFace className="h-5 w-5" />
                              </div>
                            }
                          />
                          <div className="mt-1 flex w-full items-center justify-between px-0.5 font-mono text-[10px] tabular-nums text-slate-600 dark:text-slate-300">
                            <span>{cl.observations}×</span>
                            {cl.best_distance !== null && cl.best_distance !== undefined && (
                              <span className="text-slate-400">{cl.best_distance.toFixed(2)}</span>
                            )}
                          </div>
                        </button>
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* Bloque 2: Lista de vídeos donde se ha detectado */}
              <div>
                <h4 className="mb-2.5 text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                  {t('apps.videoface.modal_videos_title', { count: videos.length })}
                </h4>
                <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                  {videos.map((v) => {
                    const isHighlighted = highlightedAssetId === v.asset_id;
                    const isPlaying = Boolean(playingVideos[v.asset_id]);
                    const durLabel = formatVideoDuration(v.duration_ms);
                    const dateLabel = formatTakenAt(v.taken_at, locale);
                    const allVideoFacesSelected =
                      v.clusters.length > 0 &&
                      v.clusters.every((vc) => selectedClusterIds.has(vc.cluster_id));
                    return (
                      <div
                        key={v.asset_id}
                        ref={(el) => {
                          videoCardRefs.current[v.asset_id] = el;
                        }}
                        className={`cockpit-subtile flex flex-col gap-2.5 rounded-2xl p-3 transition-all ${
                          allVideoFacesSelected
                            ? 'ring-2 ring-rose-500 bg-rose-500/5 dark:ring-rose-400'
                            : isHighlighted
                              ? 'ring-2 ring-[#1e6b38] bg-[#1e6b38]/5 dark:ring-[#c6f19d] dark:bg-[#c6f19d]/5'
                              : ''
                        }`}
                      >
                        {/* Portada o reproductor de vídeo */}
                        <div className="relative overflow-hidden rounded-xl bg-slate-950/90">
                          {isPlaying ? (
                            <div className="flex flex-col">
                              <AuthVideoPlayer assetId={v.asset_id} />
                              <button
                                type="button"
                                onClick={() =>
                                  setPlayingVideos((prev) => ({ ...prev, [v.asset_id]: false }))
                                }
                                className="flex items-center justify-center gap-1 bg-slate-900 py-1.5 text-[11px] font-medium text-slate-200 hover:bg-slate-800"
                              >
                                <X className="h-3 w-3" />
                                <span>{t('apps.videoface.video_hide_player')}</span>
                              </button>
                            </div>
                          ) : (
                            <div className="relative aspect-video w-full">
                              <AuthThumb
                                url={`/api/videoface/asset-thumb?asset_id=${encodeURIComponent(v.asset_id)}&size=thumbnail`}
                                enabled={Boolean(v.asset_id)}
                                alt={v.filename || v.asset_id}
                                className="h-full w-full object-cover"
                                fallback={
                                  <div className="flex h-full w-full items-center justify-center bg-slate-800 text-slate-400">
                                    <Film className="h-8 w-8" />
                                  </div>
                                }
                              />
                              {durLabel && (
                                <span className="absolute bottom-2 left-2 inline-flex items-center gap-1 rounded-md bg-black/75 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-white">
                                  <Clock className="h-2.5 w-2.5" />
                                  {durLabel}
                                </span>
                              )}
                              <button
                                type="button"
                                onClick={() =>
                                  setPlayingVideos((prev) => ({ ...prev, [v.asset_id]: true }))
                                }
                                className="absolute bottom-2 right-2 inline-flex items-center gap-1 rounded-lg bg-[#1e6b38] px-2.5 py-1 text-[11px] font-semibold text-white shadow hover:bg-[#18562d] dark:bg-[#c6f19d] dark:text-[#0f1f10] dark:hover:bg-[#b7ea88]"
                              >
                                <Play className="h-3 w-3 fill-current" />
                                <span>{t('apps.videoface.video_play')}</span>
                              </button>
                            </div>
                          )}
                        </div>

                        {/* Metadatos del vídeo */}
                        <div className="min-w-0 space-y-1">
                          <p
                            className="truncate text-xs font-semibold text-slate-900 dark:text-white"
                            title={v.filename || v.asset_id}
                          >
                            {v.filename || t('apps.videoface.video_unknown_name')}
                          </p>
                          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-slate-500 dark:text-slate-400">
                            {dateLabel && (
                              <span className="inline-flex items-center gap-1">
                                <Calendar className="h-3 w-3 shrink-0" />
                                <span>{dateLabel}</span>
                              </span>
                            )}
                            {v.location && (
                              <span className="inline-flex items-center gap-1 truncate">
                                <MapPin className="h-3 w-3 shrink-0" />
                                <span className="truncate">{v.location}</span>
                              </span>
                            )}
                          </div>
                          <div className="flex flex-wrap items-center gap-1.5 pt-0.5 font-mono text-[10px] tabular-nums">
                            <span className="rounded-md bg-emerald-500/12 px-1.5 py-0.5 font-semibold text-[#1e6b38] dark:text-[#c6f19d]">
                              {t('apps.videoface.video_obs', { obs: v.total_observations })}
                            </span>
                            <span className="rounded-md bg-slate-200/80 px-1.5 py-0.5 text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                              {t('apps.videoface.video_faces_badge', { count: v.clusters_count })}
                            </span>
                            {v.min_distance !== null && v.min_distance !== undefined && (
                              <span className="rounded-md bg-slate-200/60 px-1.5 py-0.5 text-slate-500 dark:bg-slate-800/70 dark:text-slate-400">
                                dist {v.min_distance.toFixed(3)}
                              </span>
                            )}
                          </div>
                        </div>

                        {/* Tira de recortes faciales detectados dentro de este vídeo + acción marcar vídeo */}
                        {v.clusters.length > 0 && (
                          <div className="space-y-2 border-t border-slate-200/60 pt-2 dark:border-slate-800">
                            <div className="flex flex-wrap items-center justify-between gap-1.5">
                              <div className="flex flex-wrap gap-1.5">
                                {v.clusters.map((vc) => {
                                  const vcChecked = selectedClusterIds.has(vc.cluster_id);
                                  return (
                                    <button
                                      key={vc.cluster_id}
                                      type="button"
                                      onClick={(e) => toggleClusterSelection(vc.cluster_id, undefined, e.shiftKey)}
                                      title={t('apps.videoface.modal_faces_select_hint')}
                                      className={`relative flex flex-col items-center rounded-lg border p-0.5 transition cursor-pointer ${
                                        vcChecked
                                          ? 'border-rose-500 ring-2 ring-rose-500 bg-rose-500/15'
                                          : 'border-slate-200/70 bg-white/60 hover:border-rose-400 dark:border-slate-700/70 dark:bg-slate-900/50'
                                      }`}
                                    >
                                      {vcChecked && (
                                        <span className="absolute -right-1 -top-1 flex h-4 w-4 items-center justify-center rounded-full bg-rose-600 text-white shadow">
                                          <Check className="h-2.5 w-2.5 stroke-[3]" />
                                        </span>
                                      )}
                                      <AuthThumb
                                        url={`/api/videoface/crop?cluster_id=${vc.cluster_id}`}
                                        enabled={Boolean(vc.has_crop)}
                                        alt={`#${vc.cluster_id}`}
                                        className="h-11 w-11 rounded-md object-cover"
                                        fallback={
                                          <div className="flex h-11 w-11 items-center justify-center rounded-md bg-slate-200 text-slate-500 dark:bg-slate-800">
                                            <ScanFace className="h-4 w-4" />
                                          </div>
                                        }
                                      />
                                      <span className="mt-0.5 font-mono text-[9px] tabular-nums text-slate-500 dark:text-slate-400">
                                        {vc.observations}×
                                      </span>
                                    </button>
                                  );
                                })}
                              </div>
                              <button
                                type="button"
                                onClick={() => toggleVideoClusters(v.clusters)}
                                className={`inline-flex min-h-[28px] shrink-0 items-center gap-1 rounded-lg px-2 text-[10px] font-semibold transition ${
                                  allVideoFacesSelected
                                    ? 'bg-rose-600 text-white hover:bg-rose-700'
                                    : 'border border-rose-500/35 bg-rose-500/10 text-rose-700 hover:bg-rose-500/20 dark:text-rose-300'
                                }`}
                              >
                                <CheckCircle2 className="h-3 w-3" />
                                <span>
                                  {allVideoFacesSelected
                                    ? t('apps.videoface.unselect_video_faces')
                                    : t('apps.videoface.select_video_faces')}
                                </span>
                              </button>
                            </div>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            </>
          )}
        </div>

        {/* Pie: confirmar y asignar nombre de Immich directamente desde el modal */}
        <div className="border-t border-slate-200/80 bg-slate-50/80 px-4 py-3 sm:px-5 dark:border-slate-800 dark:bg-[#0d190e]/80">
          {suggestedCandidates.length > 0 && (
            <div className="mb-2 flex flex-wrap items-center gap-1.5">
              <span className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-500 dark:text-slate-400">
                <Sparkles className="h-3 w-3 text-[#1e6b38] dark:text-[#c6f19d]" />
                <span>{t('apps.videoface.suggested_other')}:</span>
              </span>
              {suggestedCandidates.map((cand) => {
                const badgeCls =
                  cand.confidence === 'high'
                    ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-700 hover:bg-emerald-500/20 dark:border-emerald-400/40 dark:text-emerald-300'
                    : cand.confidence === 'medium'
                    ? 'border-amber-500/40 bg-amber-500/10 text-amber-700 hover:bg-amber-500/20 dark:border-amber-400/40 dark:text-amber-300'
                    : 'border-slate-300/80 bg-slate-100 text-slate-700 hover:bg-slate-200 dark:border-slate-700 dark:bg-slate-800/80 dark:text-slate-300';
                return (
                  <button
                    key={cand.person_id}
                    type="button"
                    title={t('apps.videoface.suggested_hint')}
                    onClick={() => {
                      onAssignValueChange(cand.person_name);
                      onCreateNewChange(false);
                    }}
                    className={`inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[11px] font-medium transition cursor-pointer ${badgeCls}`}
                  >
                    <AuthThumb
                      url={`/api/videoface/person-thumb?person_id=${encodeURIComponent(cand.person_id)}`}
                      enabled={Boolean(cand.has_thumb)}
                      alt={cand.person_name}
                      className="h-4 w-4 rounded-full object-cover"
                      fallback={<User className="h-3 w-3 opacity-70" />}
                    />
                    <span>{cand.person_name}</span>
                    <span className="font-mono text-[10px] tabular-nums opacity-80">{cand.similarity_pct}%</span>
                  </button>
                );
              })}
            </div>
          )}
          <p className="mb-1.5 text-[11px] font-semibold text-slate-600 dark:text-slate-300">
            {t('apps.videoface.modal_assign_title')}
          </p>
          <div className="flex flex-wrap items-start gap-2">
            <ImmichPersonAutocomplete
              value={assignValue}
              people={people}
              placeholder={t('apps.videoface.person_placeholder')}
              onChange={onAssignValueChange}
              onSubmit={(finalVal) => {
                void triggerAssign(finalVal);
              }}
            />
            <label className="inline-flex min-h-[36px] items-center gap-1.5 px-1 text-[11px] text-slate-600 dark:text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={createNew}
                onChange={(e) => onCreateNewChange(e.target.checked)}
                className="rounded border-slate-300 dark:border-slate-700"
              />
              <span>{t('apps.videoface.create_new_person')}</span>
            </label>
            <button
              type="button"
              disabled={busy || deleting || (!assignValue.trim() && !createNew)}
              onClick={() => {
                void triggerAssign();
              }}
              className="cockpit-btn-accent inline-flex min-h-[36px] shrink-0 items-center gap-1.5 rounded-xl px-3 text-xs font-semibold disabled:opacity-50"
            >
              <UserPlus className="h-3.5 w-3.5" />
              <span>{t('apps.videoface.btn_assign')}</span>
            </button>
          </div>
        </div>
      </div>

      {confirmDeleteOpen && (
        <div
          role="alertdialog"
          aria-modal="true"
          className="fixed inset-0 z-[60] flex items-center justify-center bg-black/65 p-4"
        >
          <div className="cockpit-bento w-full max-w-md max-h-[92dvh] overflow-y-auto overscroll-contain space-y-3 border-rose-500/40 p-5 shadow-2xl">
            <div className="flex items-start gap-2.5">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-rose-500/15 text-rose-600 dark:text-rose-400">
                <Trash2 className="h-4 w-4" />
              </div>
              <div className="min-w-0 space-y-1">
                <h4 className="text-sm font-bold text-slate-900 dark:text-white">
                  {t('apps.videoface.delete_confirm_title')}
                </h4>
                <p className="text-xs text-slate-600 dark:text-slate-300">
                  {t('apps.videoface.delete_confirm_body', {
                    count: selectedClusterIds.size,
                    group: groupNo,
                  })}
                </p>
                {clusters.length > 0 && selectedClusterIds.size >= clusters.length && (
                  <p className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-2.5 py-1.5 text-[11px] font-medium text-rose-700 dark:text-rose-300">
                    {t('apps.videoface.delete_confirm_all_warn', { group: groupNo })}
                  </p>
                )}
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-1">
              <button
                type="button"
                disabled={deleting}
                onClick={() => setConfirmDeleteOpen(false)}
                className="cockpit-subtile inline-flex min-h-[34px] items-center rounded-xl px-3 text-xs font-medium text-slate-700 dark:text-slate-200"
              >
                {t('status.power_confirm_cancel')}
              </button>
              <button
                type="button"
                disabled={deleting}
                onClick={() => void handleConfirmDeleteSelected()}
                className="cockpit-btn-off inline-flex min-h-[34px] items-center gap-1.5 rounded-xl px-3.5 text-xs font-semibold disabled:opacity-50"
              >
                {deleting ? (
                  <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Trash2 className="h-3.5 w-3.5" />
                )}
                <span>
                  {t('apps.videoface.delete_selected_btn', { count: selectedClusterIds.size })}
                </span>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export const VideoFacePanel: React.FC<VideoFacePanelProps> = ({ summary, theme = 'light', onNotify }) => {
  const { t } = useI18n();
  const [statusData, setStatusData] = useState<VideoFaceStatusPayload | null>(null);
  const [loading, setLoading] = useState(false);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [showTechnical, setShowTechnical] = useState(false);
  const [assignInputs, setAssignInputs] = useState<Record<number, string>>({});
  const [createNewFlags, setCreateNewFlags] = useState<Record<number, boolean>>({});
  const [bulkMode, setBulkMode] = useState(false);
  const [bulkSelected, setBulkSelected] = useState<Set<number>>(new Set());
  const [bulkFillName, setBulkFillName] = useState('');
  const [bulkFillCreateNew, setBulkFillCreateNew] = useState(false);
  const [inspectGroupNo, setInspectGroupNo] = useState<number | null>(null);
  const [elapsedDriftSec, setElapsedDriftSec] = useState(0);

  const statusSeqRef = useRef(0);
  const statusAbortRef = useRef<AbortController | null>(null);
  const prevBatchRunningRef = useRef<boolean>(false);

  const loadFullStatus = useCallback(async (opts?: { silent?: boolean }) => {
    const seq = ++statusSeqRef.current;
    statusAbortRef.current?.abort();
    const ctrl = new AbortController();
    statusAbortRef.current = ctrl;
    if (!opts?.silent) setLoading(true);
    try {
      const res = await apiFetchJson<VideoFaceStatusPayload>('/api/videoface/status', {
        signal: ctrl.signal,
      });
      if (ctrl.signal.aborted || seq !== statusSeqRef.current) return;
      if (res.ok && res.data) {
        setStatusData(res.data);
      }
    } finally {
      if (!opts?.silent && seq === statusSeqRef.current) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    void loadFullStatus();
    return () => {
      statusAbortRef.current?.abort();
    };
  }, [loadFullStatus]);

  const effectiveSummary: VideoFaceSummary = {
    installed: false,
    ...(statusData?.summary ?? {}),
    ...(summary ?? {}),
    scan_progress: summary?.scan_progress ?? statusData?.summary?.scan_progress ?? null,
    resource_usage: summary?.resource_usage ?? statusData?.summary?.resource_usage ?? null,
  };
  const installed = Boolean(effectiveSummary.installed);
  const serviceActive = Boolean(effectiveSummary.service_active);
  const batchRunning = Boolean(effectiveSummary.batch_running || statusData?.batch_state?.running);
  const immichRecalcCount = Number(effectiveSummary.immich_face_jobs_pending ?? 0);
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
      if (!document.hidden) {
        setElapsedDriftSec((prev) => prev + 1);
      }
    }, 1000);
    return () => window.clearInterval(id);
  }, [scanActive, scanProgress?.updated_at]);

  useEffect(() => {
    if (!installed || !scanActive) return;
    const id = window.setInterval(() => {
      if (!document.hidden) {
        void loadFullStatus({ silent: true });
      }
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

  const runAction = async (
    actionKey: string,
    payload: Record<string, unknown>
  ): Promise<boolean> => {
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
        return true;
      }
      onNotify?.(res.data?.error || res.error || t('apps.videoface.action_error'), true);
      return false;
    } finally {
      setBusyAction(null);
    }
  };

  const groups = statusData?.groups ?? [];
  const people = statusData?.people ?? [];
  const runs = statusData?.runs ?? [];
  const logs = statusData?.logs ?? [];
  const historySnapshots = statusData?.history_snapshots ?? [];

  const pendingAssignments = useMemo(() => {
    const list: Array<{ group_no: number; person_name: string; create_new: boolean }> = [];
    for (const grp of groups) {
      const pname = (assignInputs[grp.group_no] || '').trim();
      const cnew = Boolean(createNewFlags[grp.group_no]);
      if (pname || cnew) {
        list.push({
          group_no: grp.group_no,
          person_name: pname,
          create_new: cnew,
        });
      }
    }
    return list;
  }, [groups, assignInputs, createNewFlags]);

  const toggleBulkSelect = (groupNo: number) => {
    setBulkSelected((prev) => {
      const next = new Set(prev);
      if (next.has(groupNo)) next.delete(groupNo);
      else next.add(groupNo);
      return next;
    });
  };

  const applyBulkFill = (forcedName?: string) => {
    const resolved = (forcedName ?? bulkFillName).trim();
    if (bulkSelected.size === 0 || (!resolved && !bulkFillCreateNew)) return;
    setAssignInputs((prev) => {
      const next = { ...prev };
      for (const gno of bulkSelected) {
        if (resolved) next[gno] = resolved;
      }
      return next;
    });
    if (bulkFillCreateNew) {
      setCreateNewFlags((prev) => {
        const next = { ...prev };
        for (const gno of bulkSelected) {
          next[gno] = true;
        }
        return next;
      });
    }
    setBulkSelected(new Set());
    setBulkFillName('');
    setBulkFillCreateNew(false);
  };

  const suggestedFillableGroups = useMemo(() => {
    return groups.filter((grp) => {
      const top = grp.suggested_candidates?.[0] ?? grp.suggested_person;
      if (!top) return false;
      if (top.confidence !== 'high' && top.confidence !== 'medium') return false;
      const cur = (assignInputs[grp.group_no] || '').trim();
      return !cur && !createNewFlags[grp.group_no];
    });
  }, [groups, assignInputs, createNewFlags]);

  const fillEmptyWithSuggested = () => {
    if (suggestedFillableGroups.length === 0) return;
    setAssignInputs((prev) => {
      const next = { ...prev };
      for (const grp of suggestedFillableGroups) {
        const top = grp.suggested_candidates?.[0] ?? grp.suggested_person;
        if (top && !next[grp.group_no]?.trim()) {
          next[grp.group_no] = top.person_name;
        }
      }
      return next;
    });
    setCreateNewFlags((prev) => {
      const next = { ...prev };
      for (const grp of suggestedFillableGroups) {
        next[grp.group_no] = false;
      }
      return next;
    });
    setBulkMode(true);
    onNotify?.(
      t('apps.videoface.suggested_filled_toast', { count: suggestedFillableGroups.length })
    );
  };

  const clearDraftAssignments = () => {
    setAssignInputs({});
    setCreateNewFlags({});
    setBulkSelected(new Set());
  };

  const runBatchPromote = async () => {
    if (pendingAssignments.length === 0 || busyAction !== null) return;
    setBusyAction('promote-batch');
    try {
      const res = await apiFetchJson<{
        ok?: boolean;
        message?: string;
        error?: string;
        applied_groups?: number[];
        failed_groups?: number[];
        applied_count?: number;
        failed_count?: number;
      }>('/api/videoface/action', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          action: 'promote_batch',
          assignments: pendingAssignments,
        }),
      });

      const appliedList = Array.isArray(res.data?.applied_groups)
        ? res.data.applied_groups
        : res.ok
          ? pendingAssignments.map((it) => it.group_no)
          : [];
      const appliedSet = new Set<number>(appliedList);
      const appliedCnt = Number(res.data?.applied_count ?? appliedList.length);
      const failedCnt = Number(res.data?.failed_count ?? 0);

      if (appliedSet.size > 0) {
        setAssignInputs((prev) => {
          const next = { ...prev };
          for (const gno of appliedSet) delete next[gno];
          return next;
        });
        setCreateNewFlags((prev) => {
          const next = { ...prev };
          for (const gno of appliedSet) delete next[gno];
          return next;
        });
        setBulkSelected((prev) => {
          const next = new Set(prev);
          for (const gno of appliedSet) next.delete(gno);
          return next;
        });
      }

      if (appliedCnt > 0 && failedCnt > 0) {
        onNotify?.(
          t('apps.videoface.bulk_partial_warn', { applied: appliedCnt, failed: failedCnt }),
          true
        );
      } else if (res.ok) {
        onNotify?.(res.data?.message || t('apps.videoface.action_ok'));
      } else {
        onNotify?.(res.data?.error || res.error || t('apps.videoface.action_error'), true);
      }
      await loadFullStatus();
    } finally {
      setBusyAction(null);
    }
  };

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

          {(scanProgress || resourceUsage) && (() => {
            const sp = scanProgress;
            const totalVids = sp?.total_videos ?? effectiveSummary.total_videos ?? null;
            const processedVids = sp?.processed_videos ?? effectiveSummary.scanned_videos ?? 0;
            const remainingVids = sp?.remaining_videos ?? effectiveSummary.remaining_videos ?? null;
            const pctVal = sp?.progress_pct ?? effectiveSummary.progress_pct ?? null;
            const pctClamped = pctVal !== null && pctVal !== undefined
              ? Math.max(0, Math.min(100, Number(pctVal)))
              : 0;
            const failedCount = sp?.failed_videos ?? effectiveSummary.failed_videos ?? 0;
            const elapsedBase = Number(sp?.elapsed_sec ?? 0);
            const liveElapsedSec = sp?.active ? elapsedBase + elapsedDriftSec : elapsedBase;
            const etaLabel = remainingVids === 0 && totalVids !== null
              ? t('apps.videoface.progress_eta_done')
              : sp?.eta_sec !== null && sp?.eta_sec !== undefined && sp.eta_sec > 0
                ? formatScanElapsed(sp.eta_sec)
                : t('apps.videoface.progress_eta_calculating');

            const vpm = sp?.videos_per_min;
            const spv = sp?.sec_per_video;
            const fps = sp?.frames_per_sec;
            const speedPrimary =
              vpm !== null && vpm !== undefined && vpm >= 1
                ? t('apps.videoface.progress_speed_vpm', { val: vpm.toFixed(1) })
                : spv !== null && spv !== undefined && spv > 0
                  ? t('apps.videoface.progress_speed_spv', { val: spv.toFixed(1) })
                  : vpm !== null && vpm !== undefined && vpm > 0
                    ? t('apps.videoface.progress_speed_vpm', { val: vpm.toFixed(2) })
                    : '—';
            const speedSub = fps !== null && fps !== undefined && fps > 0 ? `${fps.toFixed(1)} fps` : '';

            const stateLabel =
              remainingVids === 0 && totalVids !== null
                ? t('apps.videoface.progress_state_done')
                : sp?.active
                  ? t('apps.videoface.progress_state_scanning')
                  : t('apps.videoface.progress_state_paused');
            const modeLabel =
              sp?.mode === 'batch'
                ? t('apps.videoface.progress_mode_batch')
                : sp?.mode === 'daemon'
                  ? t('apps.videoface.progress_mode_daemon')
                  : '';

            const resActive = Boolean(resourceUsage?.active);
            const cpuPctRaw = resourceUsage?.cpu_pct ?? 0;
            const cpuNormPct = resourceUsage?.cpu_norm_pct ?? 0;
            const ramMb = resourceUsage?.ram_mb ?? 0;
            const ramLimitMb = resourceUsage?.ram_limit_mb ?? resourceUsage?.ram_total_mb ?? null;
            const ramPct = resourceUsage?.ram_pct ?? 0;
            const gpuAvail = Boolean(resourceUsage?.gpu_available || resourceUsage?.gpu_util_pct != null);
            const gpuUtilPct = resourceUsage?.gpu_util_pct ?? 0;
            const gpuMemPct = resourceUsage?.gpu_mem_util_pct;
            const vramMb = resourceUsage?.vram_mb ?? 0;
            const vramTotalMb = resourceUsage?.vram_total_mb ?? null;
            const vramPct = resourceUsage?.vram_pct ?? 0;

            return (
              <div className="cockpit-subtile mt-4 space-y-3 p-3.5 sm:p-4">
                {sp && (
                  <>
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div className="min-w-0 flex-1 space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-xs font-semibold text-slate-800 dark:text-slate-100">
                            {t('apps.videoface.progress_title')}
                          </span>
                          <span
                            className={`inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                              sp.active
                                ? 'bg-emerald-500/15 text-[#1e6b38] dark:text-[#c6f19d]'
                                : 'bg-slate-200/80 text-slate-600 dark:bg-slate-800 dark:text-slate-300'
                            }`}
                          >
                            {stateLabel}
                          </span>
                          {modeLabel && (
                            <span className="font-mono text-[10px] text-slate-500 dark:text-slate-400">
                              {modeLabel}
                            </span>
                          )}
                        </div>
                        {sp.current_filename && (
                          <p
                            className="truncate font-mono text-[11px] text-slate-500 dark:text-slate-400"
                            title={sp.current_filename}
                          >
                            {t('apps.videoface.progress_current_file', { name: sp.current_filename })}
                          </p>
                        )}
                      </div>
                      {pctVal !== null && pctVal !== undefined && (
                        <RadialKpiGauge
                          value={pctClamped}
                          size={52}
                          strokeWidth={4.5}
                          theme={theme}
                        />
                      )}
                    </div>

                    {pctVal !== null && pctVal !== undefined && (
                      <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200/80 dark:bg-slate-800">
                        <div
                          className="h-full rounded-full bg-[#1e6b38] transition-all duration-500 dark:bg-[#c6f19d]"
                          style={{ width: `${pctClamped}%` }}
                        />
                      </div>
                    )}

                    <div className="grid grid-cols-2 gap-2 sm:grid-cols-5">
                      <div className="rounded-xl bg-white/60 px-2.5 py-2 dark:bg-black/20">
                        <p className="text-[10px] text-slate-500 dark:text-slate-400">
                          {t('apps.videoface.progress_done')}
                        </p>
                        <p className="font-mono text-xs font-bold tabular-nums text-slate-900 dark:text-white">
                          {totalVids !== null ? `${processedVids} / ${totalVids}` : processedVids}
                        </p>
                        {failedCount > 0 && (
                          <p className="text-[10px] text-amber-600 dark:text-amber-300">
                            {t('apps.videoface.progress_failed_sub', { count: failedCount })}
                          </p>
                        )}
                      </div>
                      <div className="rounded-xl bg-white/60 px-2.5 py-2 dark:bg-black/20">
                        <p className="text-[10px] text-slate-500 dark:text-slate-400">
                          {t('apps.videoface.progress_remaining')}
                        </p>
                        <p className="font-mono text-xs font-bold tabular-nums text-slate-900 dark:text-white">
                          {remainingVids !== null ? remainingVids : '—'}
                        </p>
                      </div>
                      <div className="rounded-xl bg-white/60 px-2.5 py-2 dark:bg-black/20">
                        <p className="text-[10px] text-slate-500 dark:text-slate-400">
                          {t('apps.videoface.progress_elapsed')}
                        </p>
                        <p className="font-mono text-xs font-bold tabular-nums text-slate-900 dark:text-white">
                          {sp.active || liveElapsedSec > 0 ? formatScanElapsed(liveElapsedSec) : '—'}
                        </p>
                      </div>
                      <div className="rounded-xl bg-white/60 px-2.5 py-2 dark:bg-black/20">
                        <p className="text-[10px] text-slate-500 dark:text-slate-400">
                          {t('apps.videoface.progress_eta')}
                        </p>
                        <p className="font-mono text-xs font-bold tabular-nums text-[#1e6b38] dark:text-[#c6f19d]">
                          {etaLabel}
                        </p>
                      </div>
                      <div className="col-span-2 rounded-xl bg-white/60 px-2.5 py-2 sm:col-span-1 dark:bg-black/20">
                        <p className="text-[10px] text-slate-500 dark:text-slate-400">
                          {t('apps.videoface.progress_speed')}
                        </p>
                        <p className="font-mono text-xs font-bold tabular-nums text-slate-900 dark:text-white">
                          {speedPrimary}
                        </p>
                        {speedSub && (
                          <p className="font-mono text-[10px] tabular-nums text-slate-500 dark:text-slate-400">
                            {speedSub}
                          </p>
                        )}
                      </div>
                    </div>
                  </>
                )}

                {resourceUsage && (
                  <div className={sp ? 'border-t border-slate-200/70 pt-3 dark:border-slate-700/60' : ''}>
                    <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                      <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                        {t('apps.videoface.res_title')}
                      </span>
                      <span className="font-mono text-[10px] tabular-nums text-slate-500 dark:text-slate-400">
                        {resActive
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
                          <span className="text-slate-500 dark:text-slate-400">
                            {t('apps.videoface.res_cpu')}
                          </span>
                          <span className="font-mono font-bold tabular-nums text-slate-900 dark:text-white">
                            {cpuNormPct.toFixed(1)}%
                          </span>
                        </div>
                        <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-200/80 dark:bg-slate-800">
                          <div
                            className={`h-full rounded-full transition-all duration-300 ${resBarClass(cpuNormPct)}`}
                            style={{ width: `${Math.max(0, Math.min(100, cpuNormPct))}%` }}
                          />
                        </div>
                        <p className="mt-1 truncate font-mono text-[10px] tabular-nums text-slate-500 dark:text-slate-400">
                          {t('apps.videoface.res_of_host', { raw: cpuPctRaw.toFixed(0) })}
                        </p>
                      </div>

                      <div className="rounded-xl bg-white/60 px-2.5 py-2 dark:bg-black/20">
                        <div className="flex items-center justify-between gap-1 text-[10px]">
                          <span className="text-slate-500 dark:text-slate-400">
                            {t('apps.videoface.res_ram')}
                          </span>
                          <span className="font-mono font-bold tabular-nums text-slate-900 dark:text-white">
                            {formatMemMb(ramMb)}
                          </span>
                        </div>
                        <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-200/80 dark:bg-slate-800">
                          <div
                            className={`h-full rounded-full transition-all duration-300 ${resBarClass(ramPct)}`}
                            style={{ width: `${Math.max(0, Math.min(100, ramPct))}%` }}
                          />
                        </div>
                        <p className="mt-1 truncate font-mono text-[10px] tabular-nums text-slate-500 dark:text-slate-400">
                          {ramLimitMb ? `/ ${formatMemMb(ramLimitMb)} (${ramPct.toFixed(0)}%)` : `${ramPct.toFixed(0)}%`}
                        </p>
                      </div>

                      {gpuAvail && (
                        <>
                          <div className="rounded-xl bg-white/60 px-2.5 py-2 dark:bg-black/20">
                            <div className="flex items-center justify-between gap-1 text-[10px]">
                              <span className="text-slate-500 dark:text-slate-400">
                                {t('apps.videoface.res_gpu')}
                              </span>
                              <span className="font-mono font-bold tabular-nums text-slate-900 dark:text-white">
                                {gpuUtilPct.toFixed(0)}%
                              </span>
                            </div>
                            <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-200/80 dark:bg-slate-800">
                              <div
                                className={`h-full rounded-full transition-all duration-300 ${resBarClass(gpuUtilPct)}`}
                                style={{ width: `${Math.max(0, Math.min(100, gpuUtilPct))}%` }}
                              />
                            </div>
                            <p className="mt-1 truncate font-mono text-[10px] tabular-nums text-slate-500 dark:text-slate-400">
                              {gpuMemPct !== null && gpuMemPct !== undefined ? `MEM ${gpuMemPct.toFixed(0)}%` : 'CUDA'}
                            </p>
                          </div>

                          <div className="rounded-xl bg-white/60 px-2.5 py-2 dark:bg-black/20">
                            <div className="flex items-center justify-between gap-1 text-[10px]">
                              <span className="text-slate-500 dark:text-slate-400">
                                {t('apps.videoface.res_vram')}
                              </span>
                              <span className="font-mono font-bold tabular-nums text-slate-900 dark:text-white">
                                {formatMemMb(vramMb)}
                              </span>
                            </div>
                            <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-200/80 dark:bg-slate-800">
                              <div
                                className={`h-full rounded-full transition-all duration-300 ${resBarClass(vramPct)}`}
                                style={{ width: `${Math.max(0, Math.min(100, vramPct))}%` }}
                              />
                            </div>
                            <p className="mt-1 truncate font-mono text-[10px] tabular-nums text-slate-500 dark:text-slate-400">
                              {vramTotalMb ? `/ ${formatMemMb(vramTotalMb)} (${vramPct.toFixed(0)}%)` : `${vramPct.toFixed(0)}%`}
                            </p>
                          </div>
                        </>
                      )}
                    </div>
                  </div>
                )}
              </div>
            );
          })()}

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

          {/* Capa 2: Revisión visual completa de grupos pendientes con nombrado masivo por lote */}
          <div className="mt-5">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  {t('apps.videoface.groups_title')} ({groups.length})
                </h3>
                {pendingAssignments.length > 0 && (
                  <span className="inline-flex items-center rounded-full bg-[#1e6b38]/12 px-2 py-0.5 font-mono text-[11px] font-semibold text-[#1e6b38] dark:bg-[#c6f19d]/15 dark:text-[#c6f19d]">
                    {t('apps.videoface.bulk_ready_count', { count: pendingAssignments.length })}
                  </span>
                )}
              </div>

              {groups.length > 0 && (
                <div className="flex flex-wrap items-center gap-2">
                  {suggestedFillableGroups.length > 0 && (
                    <button
                      type="button"
                      disabled={busyAction !== null}
                      onClick={fillEmptyWithSuggested}
                      className="cockpit-subtile inline-flex min-h-[34px] items-center gap-1.5 rounded-xl px-3 text-xs font-semibold text-emerald-700 hover:bg-emerald-500/15 dark:text-emerald-300 disabled:opacity-50"
                    >
                      <Sparkles className="h-3.5 w-3.5" />
                      <span>
                        {t('apps.videoface.bulk_fill_suggested', { count: suggestedFillableGroups.length })}
                      </span>
                    </button>
                  )}
                  <button
                    type="button"
                    disabled={busyAction !== null}
                    onClick={() => setBulkMode((v) => !v)}
                    className={`inline-flex min-h-[34px] items-center gap-1.5 rounded-xl px-3 text-xs font-semibold transition-colors ${
                      bulkMode
                        ? 'bg-[#1e6b38]/15 text-[#1e6b38] ring-1 ring-[#1e6b38]/40 dark:bg-[#c6f19d]/18 dark:text-[#c6f19d] dark:ring-[#c6f19d]/40'
                        : 'cockpit-subtile text-slate-700 hover:text-slate-900 dark:text-slate-200 dark:hover:text-white'
                    }`}
                  >
                    {bulkMode ? <CheckSquare className="h-3.5 w-3.5" /> : <Users className="h-3.5 w-3.5" />}
                    <span>
                      {bulkMode ? t('apps.videoface.bulk_mode_exit') : t('apps.videoface.bulk_mode_btn')}
                    </span>
                  </button>

                  {pendingAssignments.length > 0 && (
                    <>
                      <button
                        type="button"
                        disabled={busyAction !== null}
                        onClick={() => void runBatchPromote()}
                        className="cockpit-btn-accent inline-flex min-h-[34px] items-center gap-1.5 rounded-xl px-3.5 text-xs font-semibold disabled:opacity-50"
                      >
                        {busyAction === 'promote-batch' ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        ) : (
                          <CheckCircle2 className="h-3.5 w-3.5" />
                        )}
                        <span>
                          {busyAction === 'promote-batch'
                            ? t('apps.videoface.bulk_applying', { count: pendingAssignments.length })
                            : t('apps.videoface.bulk_apply_btn', { count: pendingAssignments.length })}
                        </span>
                      </button>

                      <button
                        type="button"
                        disabled={busyAction !== null}
                        onClick={clearDraftAssignments}
                        className="cockpit-subtile inline-flex min-h-[34px] items-center gap-1 rounded-xl px-2.5 text-xs font-medium text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white disabled:opacity-50"
                      >
                        <X className="h-3.5 w-3.5" />
                        <span>{t('apps.videoface.bulk_clear_btn')}</span>
                      </button>
                    </>
                  )}
                </div>
              )}
            </div>

            {bulkMode && groups.length > 0 && (
              <div className="cockpit-subtile mb-3 space-y-2.5 rounded-2xl border border-[#1e6b38]/25 bg-[#1e6b38]/[0.04] p-3 dark:border-[#c6f19d]/25 dark:bg-[#c6f19d]/[0.05]">
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <span className="text-slate-600 dark:text-slate-300">
                    {t('apps.videoface.bulk_hint')}
                  </span>
                  <div className="flex items-center gap-2 font-mono text-[11px]">
                    {bulkSelected.size > 0 && (
                      <span className="rounded-full bg-slate-900/10 px-2 py-0.5 font-semibold text-slate-700 dark:bg-white/10 dark:text-slate-200">
                        {t('apps.videoface.bulk_selected_count', { count: bulkSelected.size })}
                      </span>
                    )}
                    <span className="rounded-full bg-[#1e6b38]/12 px-2 py-0.5 font-semibold text-[#1e6b38] dark:bg-[#c6f19d]/15 dark:text-[#c6f19d]">
                      {t('apps.videoface.bulk_ready_count', { count: pendingAssignments.length })}
                    </span>
                  </div>
                </div>

                <div className="flex flex-wrap items-start gap-2">
                  <div className="min-w-[210px] flex-1">
                    <ImmichPersonAutocomplete
                      value={bulkFillName}
                      people={people}
                      placeholder={t('apps.videoface.bulk_fill_placeholder')}
                      onChange={setBulkFillName}
                      onSubmit={(finalVal) => applyBulkFill(finalVal)}
                    />
                  </div>
                  <label className="inline-flex min-h-[36px] items-center gap-1.5 text-xs text-slate-600 dark:text-slate-300 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={bulkFillCreateNew}
                      onChange={(e) => setBulkFillCreateNew(e.target.checked)}
                      className="rounded border-slate-300 dark:border-slate-700"
                    />
                    <span>{t('apps.videoface.create_new_person')}</span>
                  </label>
                  <button
                    type="button"
                    disabled={
                      busyAction !== null ||
                      bulkSelected.size === 0 ||
                      (!bulkFillName.trim() && !bulkFillCreateNew)
                    }
                    onClick={() => applyBulkFill()}
                    className="cockpit-subtile inline-flex min-h-[36px] items-center gap-1.5 rounded-xl px-3 text-xs font-semibold text-[#1e6b38] dark:text-[#c6f19d] disabled:opacity-45"
                  >
                    <Sparkles className="h-3.5 w-3.5" />
                    <span>{t('apps.videoface.bulk_fill_btn', { count: bulkSelected.size })}</span>
                  </button>
                </div>
              </div>
            )}

            {groups.length === 0 ? (
              <div className="cockpit-subtile rounded-xl px-4 py-4 text-center text-xs text-slate-500 dark:text-slate-400">
                {t('apps.videoface.groups_empty')}
              </div>
            ) : (
              <>
                <div className="grid gap-3 [grid-template-columns:repeat(auto-fit,minmax(270px,1fr))]">
                  {groups.map((grp) => {
                    const inputVal = assignInputs[grp.group_no] || '';
                    const createNew = Boolean(createNewFlags[grp.group_no]);
                    const isReady = Boolean(inputVal.trim() || createNew);
                    const isSelected = bulkSelected.has(grp.group_no);

                    const handleAssign = async (forcedName?: string): Promise<boolean> => {
                      const targetName = (forcedName ?? inputVal).trim();
                      if (!targetName && !createNew) return false;
                      return runAction(`promote-${grp.group_no}`, {
                        action: 'promote',
                        group_no: grp.group_no,
                        person_name: targetName,
                        create_new: createNew,
                      });
                    };

                    const handleBulkFieldEnter = (finalVal: string) => {
                      const clean = finalVal.trim();
                      if (clean) {
                        setAssignInputs((prev) => ({ ...prev, [grp.group_no]: clean }));
                      }
                      const inputs = Array.from(
                        document.querySelectorAll<HTMLInputElement>('input[data-vf-group-input="true"]')
                      );
                      const idx = inputs.findIndex((el) => el === document.activeElement);
                      if (idx >= 0 && idx + 1 < inputs.length) {
                        inputs[idx + 1].focus();
                      }
                    };

                    return (
                      <div
                        key={grp.group_no}
                        className={`cockpit-subtile flex flex-col gap-2.5 p-3 transition-all ${
                          isSelected || isReady
                            ? 'ring-2 ring-[#1e6b38]/60 dark:ring-[#c6f19d]/60'
                            : ''
                        }`}
                      >
                        <div className="flex items-center gap-3">
                          <button
                            type="button"
                            onClick={() => setInspectGroupNo(grp.group_no)}
                            title={t('apps.videoface.group_inspect_hint')}
                            className="shrink-0 rounded-xl transition-all hover:ring-2 hover:ring-[#1e6b38] dark:hover:ring-[#c6f19d] cursor-pointer"
                          >
                            <AuthThumb
                              url={`/api/videoface/crop?cluster_id=${grp.cluster_id}`}
                              enabled={Boolean(grp.has_crop && grp.cluster_id)}
                              alt={t('apps.videoface.group_label', { n: grp.group_no })}
                              className="h-20 w-20 rounded-xl object-cover border border-slate-200/80 dark:border-slate-700/80"
                              fallback={
                                <div className="flex h-20 w-20 items-center justify-center rounded-xl bg-slate-200/70 text-slate-500 dark:bg-slate-800/80 dark:text-slate-400">
                                  <ScanFace className="h-7 w-7" />
                                </div>
                              }
                            />
                          </button>
                          <div className="min-w-0 flex-1">
                            <div className="flex items-center justify-between gap-1.5">
                              <p className="text-sm font-semibold text-slate-900 dark:text-white">
                                {t('apps.videoface.group_label', { n: grp.group_no })}
                              </p>
                              <div className="flex items-center gap-1.5">
                                {isReady && (
                                  <span className="inline-flex items-center rounded-full bg-[#1e6b38]/15 px-1.5 py-0.5 text-[10px] font-semibold text-[#1e6b38] dark:bg-[#c6f19d]/18 dark:text-[#c6f19d]">
                                    {t('apps.videoface.bulk_ready_badge')}
                                  </span>
                                )}
                                {bulkMode && (
                                  <input
                                    type="checkbox"
                                    checked={isSelected}
                                    onChange={() => toggleBulkSelect(grp.group_no)}
                                    title={t('apps.videoface.bulk_select_card')}
                                    aria-label={t('apps.videoface.bulk_select_card')}
                                    className="h-4 w-4 rounded border-slate-300 accent-[#1e6b38] cursor-pointer dark:border-slate-600 dark:accent-[#c6f19d]"
                                  />
                                )}
                              </div>
                            </div>
                            <button
                              type="button"
                              onClick={() => setInspectGroupNo(grp.group_no)}
                              title={t('apps.videoface.group_inspect_hint')}
                              className="mt-0.5 -ml-1.5 inline-flex items-center gap-1.5 rounded-lg px-1.5 py-0.5 text-left font-mono text-xs tabular-nums text-[#1e6b38] hover:bg-[#1e6b38]/10 dark:text-[#c6f19d] dark:hover:bg-[#c6f19d]/12 cursor-pointer transition-colors"
                            >
                              <Film className="h-3.5 w-3.5 shrink-0" />
                              <span>
                                {t('apps.videoface.group_stats', {
                                  videos: grp.videos_count,
                                  obs: grp.observations,
                                })}
                              </span>
                              <Eye className="h-3 w-3 shrink-0 opacity-75" />
                            </button>
                            {grp.best_distance !== null && grp.best_distance !== undefined && (
                              <p className="mt-0.5 text-[11px] font-mono tabular-nums text-slate-400">
                                dist {grp.best_distance.toFixed(3)}
                              </p>
                            )}
                          </div>
                        </div>
                        {(() => {
                          const grpCands =
                            grp.suggested_candidates?.length
                              ? grp.suggested_candidates
                              : grp.suggested_person
                              ? [grp.suggested_person]
                              : [];
                          if (grpCands.length === 0) return null;
                          return (
                          <div className="flex flex-wrap items-center gap-1.5">
                            {grpCands.map((cand, cIdx) => {
                              const badgeCls =
                                cand.confidence === 'high'
                                  ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-700 hover:bg-emerald-500/20 dark:border-emerald-400/40 dark:text-emerald-300'
                                  : cand.confidence === 'medium'
                                  ? 'border-amber-500/40 bg-amber-500/10 text-amber-700 hover:bg-amber-500/20 dark:border-amber-400/40 dark:text-amber-300'
                                  : 'border-slate-300/80 bg-slate-100/80 text-slate-600 hover:bg-slate-200/80 dark:border-slate-700 dark:bg-slate-800/70 dark:text-slate-300';
                              return (
                                <button
                                  key={cand.person_id}
                                  type="button"
                                  title={t('apps.videoface.suggested_hint')}
                                  onClick={() => {
                                    setAssignInputs((prev) => ({
                                      ...prev,
                                      [grp.group_no]: cand.person_name,
                                    }));
                                    setCreateNewFlags((prev) => ({
                                      ...prev,
                                      [grp.group_no]: false,
                                    }));
                                  }}
                                  className={`inline-flex max-w-full items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-medium transition cursor-pointer ${badgeCls}`}
                                >
                                  {cIdx === 0 && <Sparkles className="h-3 w-3 shrink-0" />}
                                  <AuthThumb
                                    url={`/api/videoface/person-thumb?person_id=${encodeURIComponent(cand.person_id)}`}
                                    enabled={Boolean(cand.has_thumb)}
                                    alt={cand.person_name}
                                    className="h-3.5 w-3.5 shrink-0 rounded-full object-cover"
                                    fallback={<User className="h-3 w-3 shrink-0 opacity-70" />}
                                  />
                                  <span className="truncate">
                                    {cIdx === 0
                                      ? t('apps.videoface.suggested_label', {
                                          name: cand.person_name,
                                          pct: cand.similarity_pct,
                                        })
                                      : `${cand.person_name} (${cand.similarity_pct}%)`}
                                  </span>
                                </button>
                              );
                            })}
                          </div>
                          );
                        })()}
                        <div className="flex items-start gap-1.5">
                          <ImmichPersonAutocomplete
                            value={inputVal}
                            people={people}
                            placeholder={t('apps.videoface.person_placeholder')}
                            isGroupInput
                            onChange={(nextVal) =>
                              setAssignInputs((prev) => ({ ...prev, [grp.group_no]: nextVal }))
                            }
                            onSubmit={(finalVal) =>
                              bulkMode ? handleBulkFieldEnter(finalVal) : handleAssign(finalVal)
                            }
                          />
                          {!bulkMode && (
                            <button
                              type="button"
                              disabled={busyAction !== null || (!inputVal.trim() && !createNew)}
                              onClick={() => handleAssign()}
                              className="cockpit-btn-accent inline-flex min-h-[36px] shrink-0 items-center gap-1 rounded-xl px-2.5 text-xs font-semibold disabled:opacity-50"
                            >
                              <UserPlus className="h-3.5 w-3.5" />
                              <span>{t('apps.videoface.btn_assign')}</span>
                            </button>
                          )}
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

                {groups.length > 6 && pendingAssignments.length > 0 && (
                  <div className="cockpit-subtile mt-3 flex flex-wrap items-center justify-between gap-2 rounded-2xl p-3">
                    <span className="font-mono text-xs font-semibold text-[#1e6b38] dark:text-[#c6f19d]">
                      {t('apps.videoface.bulk_ready_count', { count: pendingAssignments.length })}
                    </span>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        disabled={busyAction !== null}
                        onClick={clearDraftAssignments}
                        className="cockpit-subtile inline-flex min-h-[34px] items-center gap-1 rounded-xl px-2.5 text-xs font-medium text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white disabled:opacity-50"
                      >
                        <X className="h-3.5 w-3.5" />
                        <span>{t('apps.videoface.bulk_clear_btn')}</span>
                      </button>
                      <button
                        type="button"
                        disabled={busyAction !== null}
                        onClick={() => void runBatchPromote()}
                        className="cockpit-btn-accent inline-flex min-h-[34px] items-center gap-1.5 rounded-xl px-3.5 text-xs font-semibold disabled:opacity-50"
                      >
                        {busyAction === 'promote-batch' ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        ) : (
                          <CheckCircle2 className="h-3.5 w-3.5" />
                        )}
                        <span>
                          {busyAction === 'promote-batch'
                            ? t('apps.videoface.bulk_applying', { count: pendingAssignments.length })
                            : t('apps.videoface.bulk_apply_btn', { count: pendingAssignments.length })}
                        </span>
                      </button>
                    </div>
                  </div>
                )}
              </>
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

      {inspectGroupNo !== null && (
        <VideoFaceGroupModal
          groupNo={inspectGroupNo}
          initialGroup={groups.find((g) => g.group_no === inspectGroupNo)}
          people={people}
          assignValue={assignInputs[inspectGroupNo] || ''}
          createNew={Boolean(createNewFlags[inspectGroupNo])}
          busy={busyAction !== null}
          onAssignValueChange={(val) =>
            setAssignInputs((prev) => ({ ...prev, [inspectGroupNo]: val }))
          }
          onCreateNewChange={(checked) =>
            setCreateNewFlags((prev) => ({ ...prev, [inspectGroupNo]: checked }))
          }
          onAssign={(forcedName) => {
            const targetName = (forcedName ?? assignInputs[inspectGroupNo] ?? '').trim();
            const cNew = Boolean(createNewFlags[inspectGroupNo]);
            if (!targetName && !cNew) return Promise.resolve(false);
            return runAction(`promote-${inspectGroupNo}`, {
              action: 'promote',
              group_no: inspectGroupNo,
              person_name: targetName,
              create_new: cNew,
            });
          }}
          onClustersDeleted={loadFullStatus}
          onNotify={onNotify}
          onClose={() => setInspectGroupNo(null)}
        />
      )}
    </section>
  );
};
