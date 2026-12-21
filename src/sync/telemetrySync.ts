import { buildApiHeaders } from '../utils/api';

export const TELEMETRY_SCHEMA_VERSION = '1.0' as const;
export type BucketProfile = 'full' | 'widget';
export type ConnectionState = 'live' | 'stale' | 'offline';

export interface SeriesPoint {
  t: number;
  v: number;
}

export interface MetricEntryV1 {
  value_pct?: number | null;
  value?: number | null;
  unit: string;
  temp_c?: number | null;
  used_pct?: number | null;
  used_bytes?: number | null;
  total_bytes?: number | null;
  cache_bytes?: number | null;
  rx_bps?: number | null;
  tx_bps?: number | null;
  iface?: string | null;
  state?: string | null;
  series: SeriesPoint[];
}

export interface TelemetrySnapshotV1 {
  schema_version: '1.0';
  host_id: string;
  hostname: string;
  timestamp_utc: string;
  seq: number;
  ttl_ms: number;
  connection_state: ConnectionState;
  bucket_profile: BucketProfile;
  hardware_summary: {
    avg_usage_pct: number;
    temp_c?: number | null;
  };
  network_summary: {
    avg_usage_pct?: number | null;
    rx_bps: number;
    tx_bps: number;
    link_up: boolean;
    latency_ms?: number | null;
  };
  metrics: {
    cpu: MetricEntryV1;
    gpu?: MetricEntryV1;
    ram: MetricEntryV1;
    disk?: MetricEntryV1;
    lan: MetricEntryV1;
  };
}

export interface TelemetryDeltaV1 {
  schema_version: '1.0';
  host_id: string;
  base_seq: number;
  seq: number;
  timestamp_utc: string;
  ttl_ms: number;
  delta: Record<string, unknown>;
}

interface CacheEnvelope {
  etag: string | null;
  savedAtMs: number;
  snapshot: TelemetrySnapshotV1;
}

const CACHE_PREFIX = 'recursos_telemetry_cache:';

function cacheKey(schemaVersion: string, hostId: string, profile: BucketProfile): string {
  return `${CACHE_PREFIX}${schemaVersion}:${hostId}:${profile}`;
}

export function purgeObsoleteTelemetryCaches(): void {
  if (typeof window === 'undefined') return;
  try {
    const validPrefix = `${CACHE_PREFIX}${TELEMETRY_SCHEMA_VERSION}:`;
    const toRemove: string[] = [];
    for (let i = 0; i < window.localStorage.length; i++) {
      const k = window.localStorage.key(i);
      if (k && k.startsWith(CACHE_PREFIX) && !k.startsWith(validPrefix)) {
        toRemove.push(k);
      }
    }
    toRemove.forEach((k) => window.localStorage.removeItem(k));
  } catch {
    // ignore storage errors
  }
}

/** RFC 7396 JSON Merge Patch (inmutable). */
export function applyMergePatch<T>(target: T, patch: unknown): T {
  if (patch === null || typeof patch !== 'object' || Array.isArray(patch)) {
    return patch as T;
  }
  const base: Record<string, unknown> =
    target !== null && typeof target === 'object' && !Array.isArray(target)
      ? { ...(target as Record<string, unknown>) }
      : {};
  for (const [k, v] of Object.entries(patch as Record<string, unknown>)) {
    if (v === null) {
      delete base[k];
    } else if (typeof v === 'object' && !Array.isArray(v)) {
      base[k] = applyMergePatch(base[k], v);
    } else {
      base[k] = v;
    }
  }
  return base as T;
}

export function computeConnectionState(snapshot: TelemetrySnapshotV1 | null, failed: boolean): ConnectionState {
  if (!snapshot) return 'offline';
  if (failed) return 'offline';
  const tsMs = Date.parse(snapshot.timestamp_utc);
  if (!Number.isFinite(tsMs)) return 'stale';
  const ageMs = Date.now() - tsMs;
  if (ageMs > snapshot.ttl_ms) return 'stale';
  return 'live';
}

export class TelemetrySyncClient {
  private readonly hostId: string;
  private readonly profile: BucketProfile;
  private current: TelemetrySnapshotV1 | null = null;
  private etag: string | null = null;
  private inFlight: Promise<TelemetrySnapshotV1 | null> | null = null;
  private eventSource: EventSource | null = null;
  private reconnectTimer: number | null = null;
  private backoffMs = 1500;
  private listeners = new Set<(snap: TelemetrySnapshotV1, state: ConnectionState) => void>();
  private stopped = false;

  constructor(hostId = 'default', profile: BucketProfile = 'full') {
    this.hostId = hostId || 'default';
    this.profile = profile;
    purgeObsoleteTelemetryCaches();
    this.loadCache();
  }

  private get storageKey(): string {
    return cacheKey(TELEMETRY_SCHEMA_VERSION, this.hostId, this.profile);
  }

  private loadCache(): void {
    if (typeof window === 'undefined') return;
    try {
      const raw = window.localStorage.getItem(this.storageKey);
      if (!raw) return;
      const env = JSON.parse(raw) as Partial<CacheEnvelope>;
      if (env?.snapshot?.schema_version === TELEMETRY_SCHEMA_VERSION) {
        this.current = env.snapshot;
        this.etag = env.etag || null;
      }
    } catch {
      // ignore corrupted cache
    }
  }

  private saveCache(snapshot: TelemetrySnapshotV1, etag: string | null): void {
    if (typeof window === 'undefined') return;
    try {
      const env: CacheEnvelope = { etag, savedAtMs: Date.now(), snapshot };
      window.localStorage.setItem(this.storageKey, JSON.stringify(env));
      if (snapshot.host_id && snapshot.host_id !== this.hostId) {
        window.localStorage.setItem(
          cacheKey(TELEMETRY_SCHEMA_VERSION, snapshot.host_id, this.profile),
          JSON.stringify(env)
        );
      }
    } catch {
      // ignore quota errors
    }
  }

  private emit(snap: TelemetrySnapshotV1, state: ConnectionState): void {
    const decorated: TelemetrySnapshotV1 = { ...snap, connection_state: state };
    this.listeners.forEach((cb) => cb(decorated, state));
  }

  subscribe(cb: (snap: TelemetrySnapshotV1, state: ConnectionState) => void): () => void {
    this.listeners.add(cb);
    if (this.current) {
      cb(
        { ...this.current, connection_state: computeConnectionState(this.current, false) },
        computeConnectionState(this.current, false)
      );
    }
    return () => this.listeners.delete(cb);
  }

  private pollFallbackTimer: number | null = null;
  private sseFailures = 0;
  private visibilityListener: (() => void) | null = null;

  /** Fetch deduplicado por host con soporte ETag / 304 Not Modified y backoff exponencial con jitter. */
  async fetchSnapshot(): Promise<TelemetrySnapshotV1 | null> {
    if (this.inFlight) return this.inFlight;
    this.inFlight = (async () => {
      try {
        const qs = new URLSearchParams({ bucket_profile: this.profile });
        if (this.hostId !== 'default') qs.set('host_id', this.hostId);
        const headers = buildApiHeaders();
        if (this.etag) headers.set('If-None-Match', this.etag);
        const res = await fetch(`/api/v1/telemetry/snapshot?${qs.toString()}`, {
          method: 'GET',
          headers,
          credentials: 'same-origin',
          cache: 'no-cache',
        });
        if (res.status === 304 && this.current) {
          this.backoffMs = 1500;
          const refreshed: TelemetrySnapshotV1 = {
            ...this.current,
            connection_state: 'live',
          };
          this.emit(refreshed, 'live');
          return refreshed;
        }
        if (res.status === 401 || res.status === 403) {
          this.stop();
          return null;
        }
        if (!res.ok) {
          if (this.current) this.emit(this.current, 'stale');
          return this.current;
        }
        const dto = (await res.json()) as TelemetrySnapshotV1;
        if (dto.schema_version !== TELEMETRY_SCHEMA_VERSION) return this.current;
        if (this.current && dto.host_id === this.current.host_id && dto.seq < this.current.seq) {
          // Idempotencia: nunca retroceder secuencia
          return this.current;
        }
        this.sseFailures = 0;
        this.stopPollFallback();
        this.current = dto;
        this.etag = res.headers.get('ETag') || `"v1-${dto.host_id}-${this.profile}-${dto.seq}"`;
        this.backoffMs = 1500;
        this.saveCache(dto, this.etag);
        this.emit(dto, 'live');
        return dto;
      } catch {
        if (this.current) this.emit(this.current, 'offline');
        return null;
      } finally {
        this.inFlight = null;
      }
    })();
    return this.inFlight;
  }

  private startPollFallback(): void {
    if (this.stopped || this.pollFallbackTimer !== null) return;
    this.pollFallbackTimer = window.setInterval(() => {
      if (!this.stopped && !document.hidden) {
        void this.fetchSnapshot();
      }
    }, 3000);
  }

  private stopPollFallback(): void {
    if (this.pollFallbackTimer !== null) {
      window.clearInterval(this.pollFallbackTimer);
      this.pollFallbackTimer = null;
    }
  }

  private scheduleReconnect(): void {
    if (this.stopped || this.reconnectTimer !== null || (typeof document !== 'undefined' && document.hidden)) return;
    const jitter = Math.random() * 450;
    const wait = Math.min(30_000, this.backoffMs) + jitter;
    this.backoffMs = Math.min(30_000, Math.round(this.backoffMs * 1.8));
    this.reconnectTimer = window.setTimeout(() => {
      this.reconnectTimer = null;
      if (!this.stopped && !document.hidden) {
        if (this.sseFailures >= 2) this.startPollFallback();
        else this.openStream();
      }
    }, wait);
  }

  private openStream(): void {
    if (this.stopped || typeof window === 'undefined' || typeof EventSource === 'undefined') return;
    if (this.eventSource) {
      this.eventSource.close();
      this.eventSource = null;
    }
    const qs = new URLSearchParams({ bucket_profile: this.profile });
    if (this.current?.seq) qs.set('base_seq', String(this.current.seq));
    if (this.current?.host_id) qs.set('host_id', this.current.host_id);
    const es = new EventSource(`/api/v1/telemetry/stream?${qs.toString()}`, { withCredentials: true });
    this.eventSource = es;

    es.addEventListener('snapshot', (ev) => {
      try {
        const dto = JSON.parse((ev as MessageEvent).data) as TelemetrySnapshotV1;
        if (dto.schema_version !== TELEMETRY_SCHEMA_VERSION) return;
        this.sseFailures = 0;
        this.stopPollFallback();
        this.current = dto;
        this.etag = `"v1-${dto.host_id}-${this.profile}-${dto.seq}"`;
        this.backoffMs = 1500;
        this.saveCache(dto, this.etag);
        this.emit(dto, 'live');
      } catch {
        // ignore malformed event
      }
    });

    es.addEventListener('delta', (ev) => {
      try {
        const pkt = JSON.parse((ev as MessageEvent).data) as TelemetryDeltaV1;
        if (pkt.schema_version !== TELEMETRY_SCHEMA_VERSION) return;
        if (!this.current || pkt.host_id !== this.current.host_id) {
          void this.fetchSnapshot();
          return;
        }
        // Idempotencia: descartar deltas antiguos o duplicados
        if (pkt.seq <= this.current.seq) return;
        // Hueco de secuencia: forzar resincronización por snapshot
        if (pkt.base_seq !== this.current.seq) {
          void this.fetchSnapshot();
          return;
        }
        const merged = applyMergePatch<TelemetrySnapshotV1>(this.current, pkt.delta);
        merged.seq = pkt.seq;
        merged.timestamp_utc = pkt.timestamp_utc;
        merged.ttl_ms = pkt.ttl_ms;
        merged.connection_state = 'live';
        this.sseFailures = 0;
        this.stopPollFallback();
        this.current = merged;
        this.etag = `"v1-${merged.host_id}-${this.profile}-${merged.seq}"`;
        this.backoffMs = 1500;
        this.saveCache(merged, this.etag);
        this.emit(merged, 'live');
      } catch {
        void this.fetchSnapshot();
      }
    });

    es.onerror = () => {
      es.close();
      if (this.eventSource === es) this.eventSource = null;
      if (this.stopped || (typeof document !== 'undefined' && document.hidden)) return;
      this.sseFailures += 1;
      if (this.current) {
        const nextSt = this.sseFailures >= 2
          ? computeConnectionState(this.current, true)
          : computeConnectionState(this.current, false);
        this.emit(this.current, nextSt);
      }
      this.scheduleReconnect();
    };
  }

  start(): void {
    this.stopped = false;
    this.sseFailures = 0;
    if (typeof document !== 'undefined' && !this.visibilityListener) {
      this.visibilityListener = () => {
        if (this.stopped) return;
        if (document.hidden) {
          if (this.eventSource) {
            this.eventSource.close();
            this.eventSource = null;
          }
          if (this.reconnectTimer !== null) {
            window.clearTimeout(this.reconnectTimer);
            this.reconnectTimer = null;
          }
          this.stopPollFallback();
        } else {
          this.sseFailures = 0;
          void this.fetchSnapshot().then(() => {
            if (!this.stopped && !document.hidden) this.openStream();
          });
        }
      };
      document.addEventListener('visibilitychange', this.visibilityListener);
    }
    void this.fetchSnapshot().then(() => {
      if (!this.stopped && (typeof document === 'undefined' || !document.hidden)) this.openStream();
    });
  }

  stop(): void {
    this.stopped = true;
    this.stopPollFallback();
    if (this.visibilityListener && typeof document !== 'undefined') {
      document.removeEventListener('visibilitychange', this.visibilityListener);
      this.visibilityListener = null;
    }
    if (this.reconnectTimer !== null) {
      window.clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    if (this.eventSource) {
      this.eventSource.close();
      this.eventSource = null;
    }
  }
}
