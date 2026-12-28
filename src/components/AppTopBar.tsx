import React, { useEffect, useId, useRef, useState } from 'react';
import {
  Activity,
  ChevronDown,
  Cpu,
  HardDrive,
  KeyRound,
  Laptop,
  Languages,
  LayoutGrid,
  Menu,
  Monitor,
  Moon,
  RefreshCw,
  ScanFace,
  ScrollText,
  Search,
  Server,
  Shield,
  Sun,
  Terminal,
  Wifi,
  X,
} from 'lucide-react';
import type { MainTabId } from '../types/telemetry';
import type { ConnectionState } from '../sync/telemetrySync';
import type { ColorSchemePreference } from '../utils/colorScheme';
import { useI18n } from '../i18n';

interface MenuEntry {
  id: string;
  label: string;
  tab: MainTabId;
  subTab?: string;
  icon: React.ReactNode;
  badge?: number;
}

interface AppTopBarProps {
  activeTab: MainTabId;
  activeSubTab?: string;
  hostname: string;
  connectionState: ConnectionState;
  seq?: number;
  alertsCount: number;
  displayVersion: string;
  updateAvailable: boolean;
  colorPref: ColorSchemePreference;
  onChangeColorPref: (next: ColorSchemePreference) => void;
  onNavigate: (tab: MainTabId, subTab?: string) => void;
  onOpenSearch: () => void;
  onRefresh: () => void;
  isUbuntuNative?: boolean;
}

export const AppTopBar: React.FC<AppTopBarProps> = ({
  activeTab,
  activeSubTab,
  hostname,
  connectionState,
  seq,
  alertsCount,
  displayVersion,
  updateAvailable,
  colorPref,
  onChangeColorPref,
  onNavigate,
  onOpenSearch,
  onRefresh,
  isUbuntuNative = false,
}) => {
  const { t } = useI18n();
  const [openMenu, setOpenMenu] = useState<string | null>(null);
  const [mobileOpen, setMobileOpen] = useState(false);
  const barRef = useRef<HTMLElement | null>(null);
  const baseId = useId();

  useEffect(() => {
    const onDocClick = (ev: MouseEvent) => {
      if (barRef.current && !barRef.current.contains(ev.target as Node)) {
        setOpenMenu(null);
        setMobileOpen(false);
      }
    };
    const onKey = (ev: KeyboardEvent) => {
      if (ev.key === 'Escape') {
        setOpenMenu(null);
        setMobileOpen(false);
      }
    };
    document.addEventListener('mousedown', onDocClick);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDocClick);
      document.removeEventListener('keydown', onKey);
    };
  }, []);

  const hardwareItems: MenuEntry[] = [
    { id: 'cpu', label: t('hardware.cpu.title'), tab: 'equipo', subTab: 'cpu', icon: <Cpu className="h-3.5 w-3.5" /> },
    { id: 'ram', label: t('hardware.ram.short_title'), tab: 'equipo', subTab: 'ram', icon: <Activity className="h-3.5 w-3.5" /> },
    { id: 'gpu', label: t('hardware.gpu.short_title'), tab: 'equipo', subTab: 'gpu', icon: <Monitor className="h-3.5 w-3.5" /> },
    { id: 'storage', label: t('hardware.storage.title'), tab: 'equipo', subTab: 'storage', icon: <HardDrive className="h-3.5 w-3.5" /> },
  ];

  const networkItems: MenuEntry[] = [
    { id: 'home', label: t('network.subtabs.home'), tab: 'red', subTab: 'home', icon: <Wifi className="h-3.5 w-3.5" /> },
    { id: 'traffic', label: t('network.subtabs.traffic'), tab: 'red', subTab: 'traffic', icon: <Activity className="h-3.5 w-3.5" /> },
    { id: 'map', label: t('network.subtabs.map'), tab: 'red', subTab: 'map', icon: <Server className="h-3.5 w-3.5" /> },
    { id: 'speedtest', label: t('network.subtabs.speedtest'), tab: 'red', subTab: 'speedtest', icon: <RefreshCw className="h-3.5 w-3.5" /> },
    { id: 'security', label: t('network.subtabs.security'), tab: 'red', subTab: 'security', icon: <Shield className="h-3.5 w-3.5" /> },
    { id: 'dns', label: t('network.subtabs.dns'), tab: 'red', subTab: 'dns', icon: <Server className="h-3.5 w-3.5" /> },
  ];

  const programItems: MenuEntry[] = [
    { id: 'processes', label: t('apps.subtabs.processes'), tab: 'programas', subTab: 'processes', icon: <Activity className="h-3.5 w-3.5" /> },
    { id: 'containers', label: t('apps.subtabs.containers'), tab: 'programas', subTab: 'containers', icon: <LayoutGrid className="h-3.5 w-3.5" /> },
    { id: 'services', label: t('apps.subtabs.services'), tab: 'programas', subTab: 'services', icon: <Server className="h-3.5 w-3.5" /> },
    { id: 'media', label: t('apps.subtabs.media'), tab: 'programas', subTab: 'media', icon: <Monitor className="h-3.5 w-3.5" /> },
    { id: 'videoface', label: t('apps.subtabs.videoface'), tab: 'programas', subTab: 'videoface', icon: <ScanFace className="h-3.5 w-3.5" /> },
    { id: 'dubbing', label: t('apps.subtabs.dubbing'), tab: 'programas', subTab: 'dubbing', icon: <Languages className="h-3.5 w-3.5" /> },
    { id: 'bots', label: t('apps.subtabs.bots'), tab: 'programas', subTab: 'bots', icon: <Terminal className="h-3.5 w-3.5" /> },
  ];

  const systemItems: MenuEntry[] = [
    { id: 'console', label: t('more.subtabs.console'), tab: 'mas', subTab: 'console', icon: <Terminal className="h-3.5 w-3.5" />, badge: alertsCount > 0 ? alertsCount : undefined },
    { id: 'native-logs', label: t('more.subtabs.native_logs', undefined, 'Logs nativos'), tab: 'mas', subTab: 'native-logs', icon: <ScrollText className="h-3.5 w-3.5" /> },
    { id: 'devices', label: t('more.subtabs.devices'), tab: 'mas', subTab: 'devices', icon: <Shield className="h-3.5 w-3.5" /> },
    { id: 'credentials', label: t('more.subtabs.credentials'), tab: 'mas', subTab: 'credentials', icon: <KeyRound className="h-3.5 w-3.5" /> },
    { id: 'updates', label: t('more.subtabs.updates'), tab: 'mas', subTab: 'updates', icon: <RefreshCw className="h-3.5 w-3.5" /> },
    { id: 'manual', label: t('more.subtabs.manual'), tab: 'mas', subTab: 'manual', icon: <Activity className="h-3.5 w-3.5" /> },
    ...(isUbuntuNative
      ? [
          { id: 'dex', label: t('more.subtabs.dex', undefined, 'DeX USB'), tab: 'mas' as MainTabId, subTab: 'dex', icon: <Monitor className="h-3.5 w-3.5" /> },
          { id: 'ubuntu', label: 'Ubuntu', tab: 'mas' as MainTabId, subTab: 'ubuntu', icon: <Laptop className="h-3.5 w-3.5" /> },
        ]
      : []),
  ];

  const groups: Array<{ id: string; label: string; tab: MainTabId; items: MenuEntry[] }> = [
    { id: 'equipo', label: t('nav.equipo'), tab: 'equipo', items: hardwareItems },
    { id: 'red', label: t('nav.red'), tab: 'red', items: networkItems },
    { id: 'programas', label: t('nav.programas'), tab: 'programas', items: programItems },
    { id: 'mas', label: t('nav.mas'), tab: 'mas', items: systemItems },
  ];

  const handleSelect = (tab: MainTabId, subTab?: string) => {
    setOpenMenu(null);
    setMobileOpen(false);
    onNavigate(tab, subTab);
  };

  const stateDotClass =
    connectionState === 'live'
      ? 'bg-[var(--ok)]'
      : connectionState === 'stale'
        ? 'bg-[var(--warn)]'
        : 'bg-[var(--danger)]';

  const stateLabel =
    connectionState === 'live' ? 'LIVE' : connectionState === 'stale' ? 'STALE' : 'OFFLINE';

  return (
    <header ref={barRef} className="ui-topbar sticky top-0 z-40 border-b border-[var(--border)] bg-[var(--bg-header)]">
      <div className="mx-auto flex h-12 max-w-[1600px] items-center justify-between gap-2 px-3 sm:px-4">
        {/* Host + Status */}
        <div className="flex min-w-0 items-center gap-2.5">
          <button
            type="button"
            onClick={() => handleSelect('inicio')}
            className="flex min-w-0 items-center gap-2 rounded-md px-1.5 py-1 text-left transition-colors hover:bg-[var(--bg-hover)] cursor-pointer"
          >
            <span className={`h-2 w-2 shrink-0 rounded-full ${stateDotClass}`} aria-hidden="true" />
            <span className="truncate text-[13px] font-semibold tracking-tight text-[var(--text-primary)]">
              {hostname || t('app.brand')}
            </span>
            <span className="hidden sm:inline font-mono text-[10px] font-medium uppercase tracking-wider text-[var(--text-muted)] tabular-nums">
              {stateLabel}
              {typeof seq === 'number' && seq > 0 ? ` #${seq}` : ''}
            </span>
          </button>

          {/* Desktop hierarchical dropdown menus */}
          <nav aria-label={t('nav.bottom_aria')} className="hidden md:flex items-center gap-0.5 pl-2 border-l border-[var(--border)]">
            <button
              type="button"
              onClick={() => handleSelect('inicio')}
              aria-current={activeTab === 'inicio' ? 'page' : undefined}
              className={`ui-nav-trigger ${activeTab === 'inicio' ? 'ui-nav-trigger-active' : ''}`}
            >
              {t('nav.inicio')}
            </button>

            {groups.map((grp) => {
              const isOpen = openMenu === grp.id;
              const isActive = activeTab === grp.tab;
              const menuId = `${baseId}-${grp.id}`;
              return (
                <div key={grp.id} className="relative">
                  <button
                    type="button"
                    aria-haspopup="menu"
                    aria-expanded={isOpen}
                    aria-controls={menuId}
                    onClick={() => setOpenMenu((cur) => (cur === grp.id ? null : grp.id))}
                    className={`ui-nav-trigger ${isActive ? 'ui-nav-trigger-active' : ''}`}
                  >
                    <span>{grp.label}</span>
                    {grp.id === 'mas' && alertsCount > 0 && (
                      <span className="ml-0.5 rounded bg-[var(--danger)] px-1 font-mono text-[10px] font-semibold text-white tabular-nums">
                        {alertsCount}
                      </span>
                    )}
                    <ChevronDown className={`h-3 w-3 opacity-60 transition-transform ${isOpen ? 'rotate-180' : ''}`} />
                  </button>

                  {isOpen && (
                    <div
                      id={menuId}
                      role="menu"
                      className={`ui-dropdown-panel ${grp.id === 'mas' || grp.id === 'programas' ? 'ui-dropdown-panel-end' : ''}`}
                    >
                      {grp.items.map((item) => {
                        const selected = activeTab === item.tab && activeSubTab === item.subTab;
                        return (
                          <button
                            key={item.id}
                            type="button"
                            role="menuitem"
                            onClick={() => handleSelect(item.tab, item.subTab)}
                            className={`ui-dropdown-item ${selected ? 'ui-dropdown-item-active' : ''}`}
                          >
                            <span className="opacity-70">{item.icon}</span>
                            <span className="truncate">{item.label}</span>
                            {typeof item.badge === 'number' && item.badge > 0 && (
                              <span className="ml-auto rounded bg-[var(--danger)] px-1.5 font-mono text-[10px] font-semibold text-white tabular-nums">
                                {item.badge}
                              </span>
                            )}
                          </button>
                        );
                      })}

                      {grp.id === 'mas' && (
                        <>
                          <hr className="my-1 border-[var(--border)]" aria-hidden="true" />
                          <div className="px-2 py-1.5">
                            <p className="mb-1 text-[10px] font-medium uppercase tracking-wider text-[var(--text-muted)]">
                              {t('more.themes.color_mode', undefined, 'Apariencia')}
                            </p>
                            <div className="grid grid-cols-3 gap-1">
                              {(
                                [
                                  ['system', t('themes.mode_system', undefined, 'Auto'), Monitor],
                                  ['light', t('more.theme_light', undefined, 'Claro'), Sun],
                                  ['dark', t('more.theme_dark', undefined, 'Oscuro'), Moon],
                                ] as const
                              ).map(([val, lbl, IconComp]) => (
                                <button
                                  key={val}
                                  type="button"
                                  role="menuitemradio"
                                  aria-checked={colorPref === val}
                                  onClick={() => onChangeColorPref(val)}
                                  className={`flex items-center justify-center gap-1 rounded px-1.5 py-1 text-[11px] font-medium transition-colors cursor-pointer ${
                                    colorPref === val
                                      ? 'bg-[var(--bg-active)] text-[var(--text-primary)] ring-1 ring-[var(--border-strong)]'
                                      : 'text-[var(--text-muted)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]'
                                  }`}
                                >
                                  <IconComp className="h-3 w-3" />
                                  <span>{lbl}</span>
                                </button>
                              ))}
                            </div>
                          </div>
                        </>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </nav>
        </div>

        {/* Right utility controls */}
        <div className="flex items-center gap-1 shrink-0">
          <button
            type="button"
            onClick={onOpenSearch}
            aria-label={t('search.quick_search')}
            className="flex h-8 items-center gap-2 rounded-md border border-[var(--border)] bg-[var(--bg-subtle)] px-2.5 text-xs text-[var(--text-muted)] transition-colors hover:border-[var(--border-strong)] hover:text-[var(--text-primary)] cursor-pointer"
          >
            <Search className="h-3.5 w-3.5 shrink-0" />
            <span className="hidden lg:inline">{t('search.quick_search')}</span>
            <kbd className="hidden lg:inline font-mono text-[10px] opacity-70">⌘K</kbd>
          </button>

          <button
            type="button"
            onClick={onRefresh}
            aria-label={t('network.refresh')}
            title={t('network.refresh')}
            className="flex h-8 w-8 items-center justify-center rounded-md text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)] cursor-pointer"
          >
            <RefreshCw className="h-3.5 w-3.5" />
          </button>

          <button
            type="button"
            onClick={() => handleSelect('mas', 'updates')}
            className={`hidden sm:inline-flex h-8 items-center gap-1 rounded-md px-2 font-mono text-[11px] font-medium tabular-nums transition-colors cursor-pointer ${
              updateAvailable
                ? 'bg-[var(--accent-soft)] text-[var(--accent)] ring-1 ring-[var(--accent)]/30'
                : 'text-[var(--text-muted)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]'
            }`}
          >
            <span>v{displayVersion}</span>
          </button>

          {/* Mobile dropdown trigger */}
          <button
            type="button"
            aria-expanded={mobileOpen}
            aria-label={t('nav.bottom_aria')}
            onClick={() => setMobileOpen((v) => !v)}
            className="flex md:hidden h-8 w-8 items-center justify-center rounded-md border border-[var(--border)] text-[var(--text-primary)] hover:bg-[var(--bg-hover)] cursor-pointer"
          >
            {mobileOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
          </button>
        </div>
      </div>

      {/* Mobile unified collapsible menu */}
      {mobileOpen && (
        <div className="md:hidden border-t border-[var(--border)] bg-[var(--bg-surface)] max-h-[calc(100dvh-3.5rem)] overflow-y-auto overscroll-contain px-3 py-2">
          <button
            type="button"
            onClick={() => handleSelect('inicio')}
            className={`ui-dropdown-item mb-1 ${activeTab === 'inicio' ? 'ui-dropdown-item-active' : ''}`}
          >
            <Activity className="h-3.5 w-3.5 opacity-70" />
            <span className="truncate">{t('nav.inicio')}</span>
          </button>
          {groups.map((grp) => (
            <details key={grp.id} open={activeTab === grp.tab} className="ui-mobile-group">
              <summary className="flex items-center justify-between py-2 px-2 text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] cursor-pointer">
                <span className="flex items-center gap-1.5 min-w-0 truncate">
                  <span className="truncate">{grp.label}</span>
                  {grp.id === 'mas' && alertsCount > 0 && (
                    <span className="rounded bg-[var(--danger)] px-1 font-mono text-[10px] font-semibold text-white tabular-nums">
                      {alertsCount}
                    </span>
                  )}
                </span>
                <ChevronDown className="h-3.5 w-3.5 shrink-0" />
              </summary>
              <div className="pb-1 pl-2 space-y-0.5">
                {grp.items.map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => handleSelect(item.tab, item.subTab)}
                    className={`ui-dropdown-item ${activeTab === item.tab && activeSubTab === item.subTab ? 'ui-dropdown-item-active' : ''}`}
                  >
                    <span className="opacity-70 shrink-0">{item.icon}</span>
                    <span className="truncate">{item.label}</span>
                    {typeof item.badge === 'number' && item.badge > 0 && (
                      <span className="ml-auto rounded bg-[var(--danger)] px-1.5 font-mono text-[10px] font-semibold text-white tabular-nums shrink-0">
                        {item.badge}
                      </span>
                    )}
                  </button>
                ))}
              </div>
            </details>
          ))}
          <hr className="my-2 border-[var(--border)]" aria-hidden="true" />
          <div className="grid grid-cols-3 gap-1 pb-1">
            {(
              [
                ['system', t('themes.mode_system', undefined, 'Auto'), Monitor],
                ['light', t('more.theme_light', undefined, 'Claro'), Sun],
                ['dark', t('more.theme_dark', undefined, 'Oscuro'), Moon],
              ] as const
            ).map(([val, lbl, IconComp]) => (
              <button
                key={val}
                type="button"
                onClick={() => onChangeColorPref(val)}
                className={`flex items-center justify-center gap-1 rounded px-2 py-1.5 text-xs font-medium cursor-pointer ${
                  colorPref === val
                    ? 'bg-[var(--bg-active)] text-[var(--text-primary)] ring-1 ring-[var(--border-strong)]'
                    : 'text-[var(--text-muted)] hover:bg-[var(--bg-hover)]'
                }`}
              >
                <IconComp className="h-3.5 w-3.5" />
                <span>{lbl}</span>
              </button>
            ))}
          </div>
        </div>
      )}
    </header>
  );
};
