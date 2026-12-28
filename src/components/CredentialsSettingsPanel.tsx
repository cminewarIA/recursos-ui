import React, { useCallback, useEffect, useState } from 'react';
import {
  CheckCircle2,
  Database,
  Eye,
  EyeOff,
  KeyRound,
  Lock,
  RefreshCw,
  Router,
  ShieldCheck,
  Sparkles,
  Trash2,
  Unlock,
  X,
} from 'lucide-react';
import { SystemCredentialsResponse } from '../types/telemetry';
import { apiFetchJson } from '../utils/api';
import { useI18n } from '../i18n';

interface CredentialsSettingsPanelProps {
  onNotify: (msg: string, isError?: boolean) => void;
  onRefreshMetrics?: () => void;
}

export const CredentialsSettingsPanel: React.FC<CredentialsSettingsPanelProps> = ({
  onNotify,
  onRefreshMetrics,
}) => {
  const { t } = useI18n();
  const [status, setStatus] = useState<SystemCredentialsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [busyKey, setBusyKey] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{ ok: boolean; text: string } | null>(null);

  // Router Asus (SSH)
  const [routerIp, setRouterIp] = useState('');
  const [routerPort, setRouterPort] = useState('22');
  const [routerUser, setRouterUser] = useState('');
  const [routerPass, setRouterPass] = useState('');
  const [showRouterPass, setShowRouterPass] = useState(false);

  // Pi-hole
  const [piholeMode, setPiholeMode] = useState<'local_db' | 'remote_api' | 'hybrid'>('local_db');
  const [piholeUrl, setPiholeUrl] = useState('');
  const [piholeDbPath, setPiholeDbPath] = useState('/etc/pihole/pihole-FTL.db');
  const [piholePass, setPiholePass] = useState('');
  const [showPiholePass, setShowPiholePass] = useState(false);

  // Servicios e IA
  const [geminiKey, setGeminiKey] = useState('');
  const [immichUrl, setImmichUrl] = useState('');
  const [immichKey, setImmichKey] = useState('');
  const [duckdnsDomain, setDuckdnsDomain] = useState('');
  const [duckdnsToken, setDuckdnsToken] = useState('');
  const [telegramToken, setTelegramToken] = useState('');
  const [showServiceSecrets, setShowServiceSecrets] = useState(false);

  // Modal de desbloqueo con contraseña maestra y confirmación explícita de bloqueo
  const [unlockModalOpen, setUnlockModalOpen] = useState(false);
  const [confirmLockOpen, setConfirmLockOpen] = useState(false);
  const [unlockMasterKey, setUnlockMasterKey] = useState('');
  const [unlockError, setUnlockError] = useState('');

  const applyServerStatus = useCallback((d: SystemCredentialsResponse) => {
    setStatus(d);
    if (d.router) {
      setRouterIp(d.router.router_ip || '');
      setRouterPort(String(d.router.router_port || 22));
      setRouterUser(d.router.router_user || '');
    }
    if (d.pihole) {
      const m = d.pihole.mode;
      setPiholeMode(m === 'remote_api' || m === 'hybrid' ? m : 'local_db');
      setPiholeUrl(d.pihole.url || '');
      setPiholeDbPath(d.pihole.db_path || '/etc/pihole/pihole-FTL.db');
    }
    if (d.services) {
      setImmichUrl(d.services.immich_url || '');
      setDuckdnsDomain(d.services.duckdns_domain || '');
    }
  }, []);

  const loadCredentials = useCallback(async () => {
    setLoading(true);
    const res = await apiFetchJson<SystemCredentialsResponse>('/api/settings/credentials');
    setLoading(false);
    if (res.ok && res.data) {
      applyServerStatus(res.data);
    } else {
      setFeedback({ ok: false, text: res.data?.error || res.error || t('status.action_error') });
    }
  }, [applyServerStatus, t]);

  useEffect(() => {
    void loadCredentials();
  }, [loadCredentials]);

  const editLocked = Boolean(status?.edit_locked);

  const handleLock = async () => {
    setBusyKey('lock');
    setFeedback(null);
    const res = await apiFetchJson<SystemCredentialsResponse>('/api/settings/credentials/lock', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action: 'lock' }),
    });
    setBusyKey(null);
    setConfirmLockOpen(false);
    if (res.ok && res.data) {
      applyServerStatus(res.data);
      const msg = t('creds.locked_toast');
      setFeedback({ ok: true, text: msg });
      onNotify(msg);
    } else {
      const msg = res.data?.error || res.error || t('status.action_error');
      setFeedback({ ok: false, text: msg });
      onNotify(msg, true);
    }
  };

  const handleUnlockSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!unlockMasterKey.trim()) return;
    setBusyKey('unlock');
    setUnlockError('');
    const res = await apiFetchJson<SystemCredentialsResponse>('/api/settings/credentials/lock', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action: 'unlock', master_key: unlockMasterKey }),
    });
    setBusyKey(null);
    if (res.ok && res.data) {
      applyServerStatus(res.data);
      setUnlockMasterKey('');
      setUnlockModalOpen(false);
      const msg = t('creds.unlocked_toast');
      setFeedback({ ok: true, text: msg });
      onNotify(msg);
    } else {
      setUnlockError(res.data?.error || res.error || t('status.action_error'));
    }
  };

  const handleSave = async (
    section: 'router' | 'pihole' | 'services',
    lockAfterSave = false
  ) => {
    if (editLocked) {
      onNotify(t('creds.locked_error_toast'), true);
      return;
    }
    setBusyKey(`save_${section}`);
    setFeedback(null);
    const body: Record<string, unknown> = { action: 'save', lock_after_save: lockAfterSave };
    if (section === 'router') {
      body.router = {
        router_ip: routerIp.trim(),
        router_port: Number(routerPort.trim() || 22),
        router_user: routerUser.trim(),
        router_pass: routerPass,
      };
    } else if (section === 'pihole') {
      body.pihole = {
        mode: piholeMode,
        url: piholeUrl.trim(),
        db_path: piholeDbPath.trim() || '/etc/pihole/pihole-FTL.db',
        password: piholePass,
      };
    } else {
      body.services = {
        gemini_api_key: geminiKey.trim(),
        immich_url: immichUrl.trim(),
        immich_api_key: immichKey.trim(),
        duckdns_domain: duckdnsDomain.trim(),
        duckdns_token: duckdnsToken.trim(),
        telegram_bot_token: telegramToken.trim(),
      };
    }
    const res = await apiFetchJson<SystemCredentialsResponse>('/api/settings/credentials', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    setBusyKey(null);
    if (res.ok && res.data) {
      applyServerStatus(res.data);
      if (section === 'router') setRouterPass('');
      if (section === 'pihole') setPiholePass('');
      if (section === 'services') {
        setGeminiKey('');
        setImmichKey('');
        setDuckdnsToken('');
        setTelegramToken('');
      }
      const msg = lockAfterSave
        ? `${t('creds.saved_toast')} · ${t('creds.locked_toast')}`
        : t('creds.saved_toast');
      setFeedback({ ok: true, text: msg });
      onNotify(msg);
      onRefreshMetrics?.();
    } else {
      const msg = res.data?.error || res.error || t('status.action_error');
      setFeedback({ ok: false, text: msg });
      onNotify(msg, true);
      if (res.status === 423) {
        void loadCredentials();
      }
    }
  };

  const handleTest = async (target: 'router' | 'pihole') => {
    setBusyKey(`test_${target}`);
    setFeedback(null);
    const body =
      target === 'router'
        ? {
            action: 'test_router',
            router: {
              router_ip: routerIp.trim(),
              router_port: Number(routerPort.trim() || 22),
              router_user: routerUser.trim(),
              router_pass: routerPass,
            },
          }
        : {
            action: 'test_pihole',
            pihole: {
              mode: piholeMode,
              url: piholeUrl.trim(),
              db_path: piholeDbPath.trim() || '/etc/pihole/pihole-FTL.db',
              password: piholePass,
            },
          };
    const res = await apiFetchJson<{ ok?: boolean; message?: string; error?: string }>(
      '/api/settings/credentials',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      }
    );
    setBusyKey(null);
    if (res.ok && res.data?.ok) {
      const msg = res.data.message || t('creds.status_online');
      setFeedback({ ok: true, text: msg });
      onNotify(msg);
    } else {
      const msg = res.data?.error || res.data?.message || res.error || t('status.action_error');
      setFeedback({ ok: false, text: msg });
      onNotify(msg, true);
    }
  };

  const handleClear = async (section: 'router' | 'pihole' | 'services') => {
    if (editLocked) {
      onNotify(t('creds.locked_error_toast'), true);
      return;
    }
    setBusyKey(`clear_${section}`);
    setFeedback(null);
    const res = await apiFetchJson<SystemCredentialsResponse>('/api/settings/credentials', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action: 'clear_section', section }),
    });
    setBusyKey(null);
    if (res.ok && res.data) {
      applyServerStatus(res.data);
      if (section === 'router') setRouterPass('');
      if (section === 'pihole') setPiholePass('');
      if (section === 'services') {
        setGeminiKey('');
        setImmichKey('');
        setDuckdnsToken('');
        setTelegramToken('');
      }
      const msg = res.data.message || t('creds.saved_toast');
      setFeedback({ ok: true, text: msg });
      onNotify(msg);
      onRefreshMetrics?.();
    } else {
      const msg = res.data?.error || res.error || t('status.action_error');
      setFeedback({ ok: false, text: msg });
      onNotify(msg, true);
    }
  };

  const statusPill = (ok: boolean, labelOk: string, labelOff: string) => (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 font-mono text-[10.5px] font-semibold ${
        ok ? 'cockpit-pill-emerald' : 'cockpit-pill-amber'
      }`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${ok ? 'bg-emerald-500' : 'bg-amber-500'}`} />
      <span>{ok ? labelOk : labelOff}</span>
    </span>
  );

  if (loading && !status) {
    return (
      <div className="cockpit-bento p-8 text-center text-xs text-[var(--text-muted)]">
        <RefreshCw className="mx-auto mb-2 h-5 w-5 animate-spin" />
        <span>{t('common.loading', undefined, 'Cargando...')}</span>
      </div>
    );
  }

  return (
    <div className="space-y-4" data-testid="credentials-settings-panel">
      {/* Cabecera y barra de bloqueo de edición */}
      <section className="cockpit-bento p-5 space-y-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <KeyRound className="h-4.5 w-4.5 text-[var(--accent)]" />
              <h2 className="font-display text-base font-semibold text-[var(--text-primary)]">
                {t('creds.title')}
              </h2>
              {status?.encrypted && (
                <span className="cockpit-pill-emerald inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 font-mono text-[10px] font-semibold">
                  <ShieldCheck className="h-3 w-3" />
                  <span>{t('creds.vault_encrypted_badge')}</span>
                </span>
              )}
            </div>
            <p className="mt-1 text-xs text-[var(--text-muted)]">
              {t('creds.subtitle')}
            </p>
          </div>
          <button
            type="button"
            onClick={() => void loadCredentials()}
            className="cockpit-subtile inline-flex min-h-[38px] shrink-0 items-center gap-1.5 px-3 py-1.5 text-xs font-semibold text-[var(--text-primary)] cursor-pointer"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            <span>{t('network.refresh')}</span>
          </button>
        </div>

        {/* Banner de Bloqueo de Edición */}
        <div
          data-testid="credentials-lock-banner"
          className={`flex flex-col gap-3 rounded-xl border p-3.5 sm:flex-row sm:items-center sm:justify-between ${
            editLocked
              ? 'border-amber-500/35 bg-amber-500/[0.08] text-amber-900 dark:text-amber-200'
              : 'border-emerald-500/30 bg-emerald-500/[0.06] text-emerald-950 dark:text-emerald-200'
          }`}
        >
          <div className="flex items-start gap-2.5 min-w-0">
            {editLocked ? (
              <Lock className="mt-0.5 h-4 w-4 shrink-0" />
            ) : (
              <Unlock className="mt-0.5 h-4 w-4 shrink-0" />
            )}
            <div className="min-w-0">
              <p className="text-xs font-semibold">
                {editLocked ? t('creds.lock_banner_locked_title') : t('creds.lock_banner_unlocked_title')}
              </p>
              <p className="mt-0.5 text-[11px] opacity-85">
                {editLocked ? t('creds.lock_banner_locked_desc') : t('creds.lock_banner_unlocked_desc')}
                {editLocked && status?.edit_locked_by ? ` · ${status.edit_locked_by}` : ''}
                {editLocked && status?.edit_locked_at && status.edit_locked_at > 0
                  ? ` · ${new Date(status.edit_locked_at * 1000).toLocaleString()}`
                  : ''}
              </p>
            </div>
          </div>

          {editLocked ? (
            <button
              type="button"
              data-testid="credentials-unlock-btn"
              disabled={busyKey !== null}
              onClick={() => {
                setUnlockError('');
                setUnlockMasterKey('');
                setUnlockModalOpen(true);
              }}
              className="cockpit-btn-accent inline-flex min-h-[38px] shrink-0 items-center gap-1.5 rounded-xl px-4 text-xs font-semibold cursor-pointer"
            >
              <Unlock className="h-3.5 w-3.5" />
              <span>{t('creds.btn_unlock')}</span>
            </button>
          ) : (
            <button
              type="button"
              data-testid="credentials-lock-btn"
              disabled={busyKey !== null}
              onClick={() => setConfirmLockOpen(true)}
              className="cockpit-subtile inline-flex min-h-[38px] shrink-0 items-center gap-1.5 rounded-xl border border-amber-500/35 px-4 text-xs font-semibold text-amber-800 hover:bg-amber-500/10 dark:text-amber-200 cursor-pointer"
            >
              <Lock className="h-3.5 w-3.5" />
              <span>{t('creds.btn_lock')}</span>
            </button>
          )}
        </div>

        {feedback && (
          <div
            className={`flex items-center gap-2 rounded-xl border px-3 py-2 text-xs ${
              feedback.ok
                ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-800 dark:text-emerald-200'
                : 'border-rose-500/30 bg-rose-500/10 text-rose-700 dark:text-rose-300'
            }`}
          >
            {feedback.ok && <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />}
            <span>{feedback.text}</span>
          </div>
        )}
      </section>

      {/* Sección 1: Router Asus (SSH) */}
      <section className="cockpit-bento p-5 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <Router className="h-4 w-4 text-[var(--accent)]" />
              <h3 className="font-display text-sm font-semibold text-[var(--text-primary)]">
                {t('creds.section_router_title')}
              </h3>
              {statusPill(
                Boolean(status?.router?.online),
                `${t('creds.status_online')}${status?.router?.model ? ` · ${status.router.model}` : ''}`,
                t('creds.status_offline')
              )}
            </div>
            <p className="mt-0.5 text-xs text-[var(--text-muted)]">
              {t('creds.section_router_desc')}
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-4 text-xs">
          <label className="block">
            <span className="text-[11px] text-[var(--text-muted)]">{t('creds.router_ip')}</span>
            <input
              type="text"
              disabled={editLocked}
              value={routerIp}
              onChange={(e) => setRouterIp(e.target.value)}
              placeholder="192.168.1.1"
              className="cockpit-subtile mt-1 min-h-[38px] w-full px-3 font-mono text-xs disabled:opacity-60"
            />
          </label>
          <label className="block">
            <span className="text-[11px] text-[var(--text-muted)]">{t('creds.router_port')}</span>
            <input
              type="number"
              min={1}
              max={65535}
              disabled={editLocked}
              value={routerPort}
              onChange={(e) => setRouterPort(e.target.value)}
              className="cockpit-subtile mt-1 min-h-[38px] w-full px-3 font-mono text-xs tabular-nums disabled:opacity-60"
            />
          </label>
          <label className="block">
            <span className="text-[11px] text-[var(--text-muted)]">{t('creds.router_user')}</span>
            <input
              type="text"
              disabled={editLocked}
              value={routerUser}
              onChange={(e) => setRouterUser(e.target.value)}
              placeholder="admin"
              className="cockpit-subtile mt-1 min-h-[38px] w-full px-3 font-mono text-xs disabled:opacity-60"
            />
          </label>
          <label className="block">
            <span className="text-[11px] text-[var(--text-muted)]">{t('creds.router_pass')}</span>
            <div className="relative mt-1">
              <input
                type={showRouterPass ? 'text' : 'password'}
                disabled={editLocked}
                value={routerPass}
                onChange={(e) => setRouterPass(e.target.value)}
                placeholder={
                  status?.router?.has_router_pass
                    ? t('creds.router_pass_saved_placeholder')
                    : ''
                }
                autoComplete="new-password"
                className="cockpit-subtile min-h-[38px] w-full pl-3 pr-9 font-mono text-xs disabled:opacity-60"
              />
              <button
                type="button"
                onClick={() => setShowRouterPass((v) => !v)}
                className="absolute right-2 top-1/2 -translate-y-1/2 text-[var(--text-muted)] cursor-pointer"
              >
                {showRouterPass ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
              </button>
            </div>
          </label>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={busyKey !== null}
              onClick={() => void handleTest('router')}
              className="cockpit-subtile inline-flex min-h-[38px] items-center gap-1.5 px-3.5 text-xs font-semibold cursor-pointer disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${busyKey === 'test_router' ? 'animate-spin' : ''}`} />
              <span>{t('creds.btn_test')}</span>
            </button>
            <button
              type="button"
              disabled={editLocked || busyKey !== null}
              onClick={() => void handleSave('router', false)}
              className="cockpit-btn-accent inline-flex min-h-[38px] items-center gap-1.5 rounded-xl px-4 text-xs font-semibold cursor-pointer disabled:opacity-50"
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              <span>{t('creds.btn_save')}</span>
            </button>
            <button
              type="button"
              disabled={editLocked || busyKey !== null}
              onClick={() => void handleSave('router', true)}
              className="cockpit-subtile inline-flex min-h-[38px] items-center gap-1.5 px-3.5 text-xs font-semibold cursor-pointer disabled:opacity-50"
            >
              <Lock className="h-3.5 w-3.5" />
              <span>{t('creds.btn_save_and_lock')}</span>
            </button>
          </div>
          <button
            type="button"
            disabled={editLocked || busyKey !== null}
            onClick={() => void handleClear('router')}
            className="cockpit-subtile inline-flex min-h-[38px] items-center gap-1.5 px-3 text-xs font-semibold text-rose-600 dark:text-rose-400 cursor-pointer disabled:opacity-50"
          >
            <Trash2 className="h-3.5 w-3.5" />
            <span>{t('creds.btn_clear')}</span>
          </button>
        </div>
      </section>

      {/* Sección 2: Pi-hole */}
      <section className="cockpit-bento p-5 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <Database className="h-4 w-4 text-[var(--accent)]" />
              <h3 className="font-display text-sm font-semibold text-[var(--text-primary)]">
                {t('creds.section_pihole_title')}
              </h3>
              {statusPill(
                Boolean(status?.pihole?.online),
                `${t('creds.status_online')} · ${status?.pihole?.devices_count ?? 0}`,
                t('creds.status_offline')
              )}
            </div>
            <p className="mt-0.5 text-xs text-[var(--text-muted)]">
              {t('creds.section_pihole_desc')}
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4 text-xs">
          <label className="block">
            <span className="text-[11px] text-[var(--text-muted)]">{t('creds.pihole_mode')}</span>
            <select
              disabled={editLocked}
              value={piholeMode}
              onChange={(e) =>
                setPiholeMode(
                  e.target.value === 'remote_api' || e.target.value === 'hybrid'
                    ? e.target.value
                    : 'local_db'
                )
              }
              className="cockpit-subtile mt-1 min-h-[38px] w-full px-3 text-xs disabled:opacity-60"
            >
              <option value="local_db">{t('creds.pihole_mode_local')}</option>
              <option value="remote_api">{t('creds.pihole_mode_remote')}</option>
              <option value="hybrid">{t('creds.pihole_mode_hybrid')}</option>
            </select>
          </label>
          <label className="block">
            <span className="text-[11px] text-[var(--text-muted)]">{t('creds.pihole_db_path')}</span>
            <input
              type="text"
              disabled={editLocked}
              value={piholeDbPath}
              onChange={(e) => setPiholeDbPath(e.target.value)}
              placeholder="/etc/pihole/pihole-FTL.db"
              className="cockpit-subtile mt-1 min-h-[38px] w-full px-3 font-mono text-xs disabled:opacity-60"
            />
          </label>
          <label className="block">
            <span className="text-[11px] text-[var(--text-muted)]">{t('creds.pihole_url')}</span>
            <input
              type="text"
              disabled={editLocked}
              value={piholeUrl}
              onChange={(e) => setPiholeUrl(e.target.value)}
              placeholder="http://127.0.0.1"
              className="cockpit-subtile mt-1 min-h-[38px] w-full px-3 font-mono text-xs disabled:opacity-60"
            />
          </label>
          <label className="block">
            <span className="text-[11px] text-[var(--text-muted)]">{t('creds.pihole_password')}</span>
            <div className="relative mt-1">
              <input
                type={showPiholePass ? 'text' : 'password'}
                disabled={editLocked}
                value={piholePass}
                onChange={(e) => setPiholePass(e.target.value)}
                placeholder={
                  status?.pihole?.has_password
                    ? t('creds.router_pass_saved_placeholder')
                    : ''
                }
                autoComplete="new-password"
                className="cockpit-subtile min-h-[38px] w-full pl-3 pr-9 font-mono text-xs disabled:opacity-60"
              />
              <button
                type="button"
                onClick={() => setShowPiholePass((v) => !v)}
                className="absolute right-2 top-1/2 -translate-y-1/2 text-[var(--text-muted)] cursor-pointer"
              >
                {showPiholePass ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
              </button>
            </div>
          </label>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={busyKey !== null}
              onClick={() => void handleTest('pihole')}
              className="cockpit-subtile inline-flex min-h-[38px] items-center gap-1.5 px-3.5 text-xs font-semibold cursor-pointer disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${busyKey === 'test_pihole' ? 'animate-spin' : ''}`} />
              <span>{t('creds.btn_test')}</span>
            </button>
            <button
              type="button"
              disabled={editLocked || busyKey !== null}
              onClick={() => void handleSave('pihole', false)}
              className="cockpit-btn-accent inline-flex min-h-[38px] items-center gap-1.5 rounded-xl px-4 text-xs font-semibold cursor-pointer disabled:opacity-50"
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              <span>{t('creds.btn_save')}</span>
            </button>
          </div>
          <button
            type="button"
            disabled={editLocked || busyKey !== null}
            onClick={() => void handleClear('pihole')}
            className="cockpit-subtile inline-flex min-h-[38px] items-center gap-1.5 px-3 text-xs font-semibold text-rose-600 dark:text-rose-400 cursor-pointer disabled:opacity-50"
          >
            <Trash2 className="h-3.5 w-3.5" />
            <span>{t('creds.btn_clear')}</span>
          </button>
        </div>
      </section>

      {/* Sección 3: Servicios del ecosistema e IA */}
      <section className="cockpit-bento p-5 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <Sparkles className="h-4 w-4 text-[var(--accent)]" />
              <h3 className="font-display text-sm font-semibold text-[var(--text-primary)]">
                {t('creds.section_services_title')}
              </h3>
            </div>
            <p className="mt-0.5 text-xs text-[var(--text-muted)]">
              {t('creds.section_services_desc')}
            </p>
          </div>
          <button
            type="button"
            onClick={() => setShowServiceSecrets((v) => !v)}
            className="cockpit-subtile inline-flex h-8 w-8 items-center justify-center rounded-lg text-[var(--text-muted)] cursor-pointer"
          >
            {showServiceSecrets ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
          </button>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 text-xs">
          <label className="block">
            <span className="flex items-center justify-between text-[11px] text-[var(--text-muted)]">
              <span>{t('creds.gemini_api_key')}</span>
              <span>{status?.services?.has_gemini_api_key ? t('creds.status_configured') : t('creds.status_missing')}</span>
            </span>
            <input
              type={showServiceSecrets ? 'text' : 'password'}
              disabled={editLocked}
              value={geminiKey}
              onChange={(e) => setGeminiKey(e.target.value)}
              placeholder={status?.services?.has_gemini_api_key ? t('creds.router_pass_saved_placeholder') : 'AIza...'}
              autoComplete="new-password"
              className="cockpit-subtile mt-1 min-h-[38px] w-full px-3 font-mono text-xs disabled:opacity-60"
            />
          </label>
          <label className="block">
            <span className="text-[11px] text-[var(--text-muted)]">{t('creds.immich_url')}</span>
            <input
              type="text"
              disabled={editLocked}
              value={immichUrl}
              onChange={(e) => setImmichUrl(e.target.value)}
              placeholder="http://127.0.0.1:2283"
              className="cockpit-subtile mt-1 min-h-[38px] w-full px-3 font-mono text-xs disabled:opacity-60"
            />
          </label>
          <label className="block">
            <span className="flex items-center justify-between text-[11px] text-[var(--text-muted)]">
              <span>{t('creds.immich_api_key')}</span>
              <span>{status?.services?.has_immich_api_key ? t('creds.status_configured') : t('creds.status_missing')}</span>
            </span>
            <input
              type={showServiceSecrets ? 'text' : 'password'}
              disabled={editLocked}
              value={immichKey}
              onChange={(e) => setImmichKey(e.target.value)}
              placeholder={status?.services?.has_immich_api_key ? t('creds.router_pass_saved_placeholder') : ''}
              autoComplete="new-password"
              className="cockpit-subtile mt-1 min-h-[38px] w-full px-3 font-mono text-xs disabled:opacity-60"
            />
          </label>
          <label className="block">
            <span className="text-[11px] text-[var(--text-muted)]">{t('creds.duckdns_domain')}</span>
            <input
              type="text"
              disabled={editLocked}
              value={duckdnsDomain}
              onChange={(e) => setDuckdnsDomain(e.target.value)}
              placeholder="mi-dominio"
              className="cockpit-subtile mt-1 min-h-[38px] w-full px-3 font-mono text-xs disabled:opacity-60"
            />
          </label>
          <label className="block">
            <span className="flex items-center justify-between text-[11px] text-[var(--text-muted)]">
              <span>{t('creds.duckdns_token')}</span>
              <span>{status?.services?.has_duckdns_token ? t('creds.status_configured') : t('creds.status_missing')}</span>
            </span>
            <input
              type={showServiceSecrets ? 'text' : 'password'}
              disabled={editLocked}
              value={duckdnsToken}
              onChange={(e) => setDuckdnsToken(e.target.value)}
              placeholder={status?.services?.has_duckdns_token ? t('creds.router_pass_saved_placeholder') : ''}
              autoComplete="new-password"
              className="cockpit-subtile mt-1 min-h-[38px] w-full px-3 font-mono text-xs disabled:opacity-60"
            />
          </label>
          <label className="block">
            <span className="flex items-center justify-between text-[11px] text-[var(--text-muted)]">
              <span>{t('creds.telegram_bot_token')}</span>
              <span>{status?.services?.has_telegram_bot_token ? t('creds.status_configured') : t('creds.status_missing')}</span>
            </span>
            <input
              type={showServiceSecrets ? 'text' : 'password'}
              disabled={editLocked}
              value={telegramToken}
              onChange={(e) => setTelegramToken(e.target.value)}
              placeholder={status?.services?.has_telegram_bot_token ? t('creds.router_pass_saved_placeholder') : ''}
              autoComplete="new-password"
              className="cockpit-subtile mt-1 min-h-[38px] w-full px-3 font-mono text-xs disabled:opacity-60"
            />
          </label>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
          <button
            type="button"
            disabled={editLocked || busyKey !== null}
            onClick={() => void handleSave('services', false)}
            className="cockpit-btn-accent inline-flex min-h-[38px] items-center gap-1.5 rounded-xl px-4 text-xs font-semibold cursor-pointer disabled:opacity-50"
          >
            <ShieldCheck className="h-3.5 w-3.5" />
            <span>{t('creds.btn_save')}</span>
          </button>
          <button
            type="button"
            disabled={editLocked || busyKey !== null}
            onClick={() => void handleClear('services')}
            className="cockpit-subtile inline-flex min-h-[38px] items-center gap-1.5 px-3 text-xs font-semibold text-rose-600 dark:text-rose-400 cursor-pointer disabled:opacity-50"
          >
            <Trash2 className="h-3.5 w-3.5" />
            <span>{t('creds.btn_clear')}</span>
          </button>
        </div>
      </section>

      {/* Modal para desbloquear edición con contraseña maestra */}
      {unlockModalOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/55 p-4 backdrop-blur-sm"
          onClick={() => setUnlockModalOpen(false)}
        >
          <form
            onSubmit={handleUnlockSubmit}
            onClick={(e) => e.stopPropagation()}
            className="cockpit-bento w-full max-w-md max-h-[92dvh] overflow-y-auto overscroll-contain p-5 space-y-4"
            data-testid="credentials-unlock-modal"
          >
            <div className="flex items-start justify-between gap-2">
              <div>
                <h3 className="font-display text-sm font-semibold text-[var(--text-primary)]">
                  {t('creds.unlock_modal_title')}
                </h3>
                <p className="mt-1 text-xs text-[var(--text-muted)]">
                  {t('creds.unlock_modal_desc')}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setUnlockModalOpen(false)}
                className="cockpit-subtile inline-flex h-8 w-8 items-center justify-center rounded-lg cursor-pointer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <label className="block text-xs">
              <span className="text-[11px] text-[var(--text-muted)]">
                {t('creds.unlock_master_key_label')}
              </span>
              <input
                type="password"
                autoFocus
                value={unlockMasterKey}
                onChange={(e) => setUnlockMasterKey(e.target.value)}
                placeholder={t('creds.unlock_master_key_placeholder')}
                className="cockpit-subtile mt-1 min-h-[40px] w-full px-3 font-mono text-xs"
              />
            </label>
            {unlockError && (
              <p className="text-xs font-medium text-rose-600 dark:text-rose-400">{unlockError}</p>
            )}
            <div className="flex items-center justify-end gap-2">
              <button
                type="button"
                onClick={() => setUnlockModalOpen(false)}
                className="cockpit-subtile inline-flex min-h-[38px] items-center px-3.5 text-xs font-semibold cursor-pointer"
              >
                {t('common.cancel')}
              </button>
              <button
                type="submit"
                disabled={busyKey === 'unlock' || !unlockMasterKey.trim()}
                className="cockpit-btn-accent inline-flex min-h-[38px] items-center gap-1.5 rounded-xl px-4 text-xs font-semibold cursor-pointer disabled:opacity-50"
              >
                <Unlock className="h-3.5 w-3.5" />
                <span>{t('creds.unlock_confirm_btn')}</span>
              </button>
            </div>
          </form>
        </div>
      )}
      {/* Modal de confirmación explícita para bloquear edición */}
      {confirmLockOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/55 p-4 backdrop-blur-sm"
          onClick={() => setConfirmLockOpen(false)}
        >
          <div
            onClick={(e) => e.stopPropagation()}
            className="cockpit-bento w-full max-w-md max-h-[92dvh] overflow-y-auto overscroll-contain p-5 space-y-4"
            data-testid="credentials-lock-confirm-modal"
          >
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-start gap-2.5">
                <Lock className="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-300" />
                <div>
                  <h3 className="font-display text-sm font-semibold text-[var(--text-primary)]">
                    {t('creds.lock_confirm_title')}
                  </h3>
                  <p className="mt-1 text-xs text-[var(--text-muted)]">
                    {t('creds.lock_confirm_desc')}
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setConfirmLockOpen(false)}
                className="cockpit-subtile inline-flex h-8 w-8 items-center justify-center rounded-lg cursor-pointer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="flex items-center justify-end gap-2">
              <button
                type="button"
                onClick={() => setConfirmLockOpen(false)}
                className="cockpit-subtile inline-flex min-h-[38px] items-center px-3.5 text-xs font-semibold cursor-pointer"
              >
                {t('common.cancel')}
              </button>
              <button
                type="button"
                data-testid="credentials-lock-confirm-btn"
                disabled={busyKey === 'lock'}
                onClick={() => void handleLock()}
                className="inline-flex min-h-[38px] items-center gap-1.5 rounded-xl border border-amber-500/40 bg-amber-500/15 px-4 text-xs font-semibold text-amber-900 hover:bg-amber-500/25 dark:text-amber-200 cursor-pointer disabled:opacity-50"
              >
                <Lock className="h-3.5 w-3.5" />
                <span>{t('creds.lock_confirm_btn')}</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
