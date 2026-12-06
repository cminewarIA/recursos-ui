/**
 * Universal scroll-boundary ("edge") elastic jelly physics + strict modal/popover
 * scroll containment for the entire Cockpit application.
 *
 * Covers:
 * - Main viewport scrolling, wheel, touch, keyboard, and window scrollbar boundary bounce (top/bottom/left/right edges only)
 * - Every scrollable inner panel/table/dropdown/modal/Leaflet popup at scroll boundaries (vertical & horizontal)
 * - Strict overscroll containment on modals & popovers (never leaks to background page)
 * - Zero hover, tap, press, or mid-scroll wobble (per user preference: jelly strictly on scroll boundaries)
 */

interface JellyState {
  anim: Animation | null;
  lastAt: number;
}

const jellyMap = new WeakMap<HTMLElement, JellyState>();

function prefersReducedMotion(): boolean {
  if (typeof window === 'undefined') return true;
  if (document.documentElement.getAttribute('data-paused') === 'true') return true;
  return Boolean(window.matchMedia?.('(prefers-reduced-motion: reduce)').matches);
}

function getMainStage(): HTMLElement | null {
  return (
    (document.querySelector('[data-cockpit-jelly-stage="true"]') as HTMLElement | null) ??
    (document.querySelector('main') as HTMLElement | null)
  );
}

function cancelExistingAnim(prev: JellyState | undefined): void {
  if (prev?.anim && prev.anim.playState === 'running') {
    try {
      prev.anim.cancel();
    } catch {
      // Ignore Web Animations cancellation errors
    }
  }
}

function resolveScrollJellyTarget(rawEl: HTMLElement | null): HTMLElement | null {
  if (!rawEl) return null;
  if (
    rawEl === document.body ||
    rawEl === document.documentElement ||
    rawEl.hasAttribute('data-cockpit-jelly-stage')
  ) {
    return getMainStage();
  }
  const modal = rawEl.closest('[aria-modal="true"]') as HTMLElement | null;
  if (modal) return modal;
  const containCard = rawEl.closest(
    '[data-cockpit-scroll-contain="true"].cockpit-bento'
  ) as HTMLElement | null;
  if (containCard) return containCard;
  const leafletPopup = rawEl.closest('.leaflet-popup-content-wrapper') as HTMLElement | null;
  if (leafletPopup) return leafletPopup;
  return rawEl;
}

function runStageCompanionDockJelly(direction: 'up' | 'down'): void {
  const dock = document.querySelector('.cockpit-dock') as HTMLElement | null;
  if (!dock || typeof dock.animate !== 'function') return;
  const now = performance.now();
  const prev = jellyMap.get(dock);
  if (prev) {
    if (now - prev.lastAt < 200) return;
    cancelExistingAnim(prev);
  }
  const dir = direction === 'down' ? 1 : -1;
  const shift = 6;
  const anim = dock.animate(
    [
      { translate: '0 0', scale: '1 1', easing: 'cubic-bezier(0.22, 1, 0.36, 1)' },
      { translate: `0 ${dir * shift}px`, scale: '1.032 0.935', offset: 0.25, easing: 'ease-in-out' },
      { translate: `0 ${dir * -shift * 0.45}px`, scale: '0.986 1.022', offset: 0.56, easing: 'ease-in-out' },
      { translate: '0 0', scale: '1 1' },
    ],
    {
      id: 'cockpit-dock-jelly',
      duration: 420,
      easing: 'linear',
      fill: 'none',
    }
  );
  jellyMap.set(dock, { anim, lastAt: now });
}

export function triggerScrollJelly(
  rawEl: HTMLElement | null,
  direction: 'up' | 'down' | 'left' | 'right',
  axis: 'y' | 'x' = 'y'
): void {
  if (prefersReducedMotion()) return;
  const el = resolveScrollJellyTarget(rawEl);
  if (!el || typeof el.animate !== 'function') return;

  const isMainStage = el.hasAttribute('data-cockpit-jelly-stage') || el.tagName === 'MAIN';
  const now = performance.now();
  const prev = jellyMap.get(el);

  if (prev) {
    if (now - prev.lastAt < 190) return;
    cancelExistingAnim(prev);
  }

  const dir = direction === 'down' || direction === 'right' ? 1 : -1;

  if (axis === 'x') {
    el.style.transformOrigin = direction === 'right' ? '86% 50%' : '14% 50%';
    const shift = isMainStage ? 9 : 13;
    const keyframes: Keyframe[] = [
      { translate: '0 0', scale: '1 1', easing: 'cubic-bezier(0.22, 1, 0.36, 1)' },
      { translate: `${dir * shift}px 0`, scale: '0.962 1.024', offset: 0.24, easing: 'ease-in-out' },
      { translate: `${dir * -shift * 0.48}px 0`, scale: '1.018 0.988', offset: 0.52, easing: 'ease-in-out' },
      { translate: `${dir * shift * 0.22}px 0`, scale: '0.993 1.006', offset: 0.76, easing: 'ease-in-out' },
      { translate: '0 0', scale: '1 1' },
    ];
    const anim = el.animate(keyframes, {
      id: 'cockpit-scroll-jelly',
      duration: 460,
      easing: 'linear',
      fill: 'none',
    });
    jellyMap.set(el, { anim, lastAt: now });
    return;
  }

  el.style.transformOrigin = direction === 'down' ? '50% 84%' : '50% 16%';
  // For the full-width main stage, keep horizontal scale <= 1.009 so it never induces horizontal overflow
  const shift = isMainStage ? 12 : 15;
  const sx1 = isMainStage ? 1.009 : 1.028;
  const sy1 = isMainStage ? 0.976 : 0.952;
  const sx2 = isMainStage ? 0.995 : 0.985;
  const sy2 = isMainStage ? 1.014 : 1.024;

  const keyframes: Keyframe[] = [
    {
      translate: '0 0',
      scale: '1 1',
      easing: 'cubic-bezier(0.22, 1, 0.36, 1)',
    },
    {
      translate: `0 ${dir * shift}px`,
      scale: `${sx1} ${sy1}`,
      offset: 0.22,
      easing: 'ease-in-out',
    },
    {
      translate: `0 ${dir * -shift * 0.5}px`,
      scale: `${sx2} ${sy2}`,
      offset: 0.48,
      easing: 'ease-in-out',
    },
    {
      translate: `0 ${dir * shift * 0.24}px`,
      scale: `${isMainStage ? 1.003 : 1.009} ${isMainStage ? 0.995 : 0.99}`,
      offset: 0.72,
      easing: 'ease-in-out',
    },
    {
      translate: `0 ${dir * -1}px`,
      scale: '0.998 1.003',
      offset: 0.88,
      easing: 'ease-out',
    },
    { translate: '0 0', scale: '1 1' },
  ];

  const anim = el.animate(keyframes, {
    id: 'cockpit-scroll-jelly',
    duration: 480,
    easing: 'linear',
    fill: 'none',
  });

  jellyMap.set(el, { anim, lastAt: now });

  if (isMainStage) {
    runStageCompanionDockJelly(direction === 'down' ? 'down' : 'up');
  }
}

function isScrollContainerY(el: HTMLElement): boolean {
  if (el === document.body || el === document.documentElement) return false;
  if (el.clientHeight <= 0 || el.scrollHeight <= el.clientHeight + 4) return false;
  const oy = window.getComputedStyle(el).overflowY;
  return oy === 'auto' || oy === 'scroll' || oy === 'overlay';
}

function isScrollContainerX(el: HTMLElement): boolean {
  if (el === document.body || el === document.documentElement) return false;
  if (el.clientWidth <= 0 || el.scrollWidth <= el.clientWidth + 4) return false;
  const ox = window.getComputedStyle(el).overflowX;
  return ox === 'auto' || ox === 'scroll' || ox === 'overlay';
}

function isContainedPopupRoot(el: HTMLElement): boolean {
  const obY = window.getComputedStyle(el).overscrollBehaviorY;
  return (
    el.hasAttribute('data-cockpit-scroll-contain') ||
    el.getAttribute('aria-modal') === 'true' ||
    el.classList.contains('leaflet-popup-content-wrapper') ||
    el.classList.contains('overscroll-contain') ||
    obY === 'contain' ||
    obY === 'none'
  );
}

function findScrollableContext(target: HTMLElement | null) {
  const anyOpenModal = document.querySelector('[aria-modal="true"]') as HTMLElement | null;
  const hasOpenModal = Boolean(anyOpenModal);
  const modalEl = target ? (target.closest('[aria-modal="true"]') as HTMLElement | null) : null;
  const containRoot = target
    ? (target.closest(
        '[data-cockpit-scroll-contain="true"], [aria-modal="true"], .leaflet-popup-content-wrapper'
      ) as HTMLElement | null)
    : null;

  let cur: HTMLElement | null = target;
  let scrollableAncestor: HTMLElement | null = null;
  let scrollableXAncestor: HTMLElement | null = null;
  while (cur && cur !== document.body && cur !== document.documentElement) {
    if (!scrollableAncestor && isScrollContainerY(cur)) {
      scrollableAncestor = cur;
    }
    if (!scrollableXAncestor && isScrollContainerX(cur)) {
      scrollableXAncestor = cur;
    }
    if (cur === containRoot) break;
    cur = cur.parentElement;
  }

  return {
    anyOpenModal,
    hasOpenModal,
    modalEl,
    containRoot,
    scrollableAncestor,
    scrollableXAncestor,
  };
}

export function installCockpitScrollContainment(): () => void {
  let bodyLocked = false;
  let savedScrollY = 0;
  let prevBodyStyles: {
    position: string;
    top: string;
    left: string;
    right: string;
    width: string;
    overflowY: string;
    paddingRight: string;
    htmlOverflowY: string;
  } | null = null;

  const lockBodyScroll = () => {
    if (bodyLocked) return;
    bodyLocked = true;
    savedScrollY = window.scrollY || window.pageYOffset || document.documentElement.scrollTop || 0;
    const scrollbarGap = Math.max(0, window.innerWidth - document.documentElement.clientWidth);
    prevBodyStyles = {
      position: document.body.style.position,
      top: document.body.style.top,
      left: document.body.style.left,
      right: document.body.style.right,
      width: document.body.style.width,
      overflowY: document.body.style.overflowY,
      paddingRight: document.body.style.paddingRight,
      htmlOverflowY: document.documentElement.style.overflowY,
    };
    document.documentElement.setAttribute('data-cockpit-modal-open', 'true');
    document.documentElement.style.overflowY = 'hidden';
    document.body.style.position = 'fixed';
    document.body.style.top = `-${savedScrollY}px`;
    document.body.style.left = '0';
    document.body.style.right = '0';
    document.body.style.width = '100%';
    document.body.style.overflowY = 'hidden';
    if (scrollbarGap > 0) {
      document.body.style.paddingRight = `${scrollbarGap}px`;
    }
  };

  const unlockBodyScroll = () => {
    if (!bodyLocked) return;
    bodyLocked = false;
    document.documentElement.removeAttribute('data-cockpit-modal-open');
    if (prevBodyStyles) {
      document.documentElement.style.overflowY = prevBodyStyles.htmlOverflowY;
      document.body.style.position = prevBodyStyles.position;
      document.body.style.top = prevBodyStyles.top;
      document.body.style.left = prevBodyStyles.left;
      document.body.style.right = prevBodyStyles.right;
      document.body.style.width = prevBodyStyles.width;
      document.body.style.overflowY = prevBodyStyles.overflowY;
      document.body.style.paddingRight = prevBodyStyles.paddingRight;
      prevBodyStyles = null;
    }
    window.scrollTo({ top: savedScrollY, behavior: 'instant' as ScrollBehavior });
  };

  const syncModalState = () => {
    const hasModal = Boolean(document.querySelector('[aria-modal="true"]'));
    if (hasModal) {
      lockBodyScroll();
    } else {
      unlockBodyScroll();
    }
  };

  syncModalState();
  const observer = new MutationObserver(syncModalState);
  observer.observe(document.body, {
    childList: true,
    subtree: true,
    attributes: true,
    attributeFilter: ['aria-modal'],
  });

  const normalizeDelta = (ev: WheelEvent, axis: 'x' | 'y'): number => {
    const raw = axis === 'x' ? ev.deltaX : ev.deltaY;
    if (ev.deltaMode === 1) return raw * 16;
    if (ev.deltaMode === 2) return raw * (axis === 'x' ? window.innerWidth : window.innerHeight);
    return raw;
  };

  const triggerMainDocumentScrollEdgeJelly = (dy: number) => {
    if (dy === 0) return;
    const docEl = document.scrollingElement || document.documentElement;
    const curTop = window.scrollY || docEl.scrollTop || 0;
    const maxTop = Math.max(0, docEl.scrollHeight - window.innerHeight);
    const stage = getMainStage();
    if (!stage) return;
    if (maxTop <= 2) {
      triggerScrollJelly(stage, dy > 0 ? 'down' : 'up');
      return;
    }
    if (dy > 0) {
      const rem = maxTop - curTop;
      if (rem <= dy + 4) {
        triggerScrollJelly(stage, 'down');
      }
    } else {
      if (curTop <= Math.abs(dy) + 4) {
        triggerScrollJelly(stage, 'up');
      }
    }
  };

  const handleDirectionalDelta = (
    target: HTMLElement | null,
    dx: number,
    dy: number,
    prevent: () => void
  ): void => {
    // Allow Leaflet map zoom/pan smoothly without bouncing the page
    if (
      target?.closest('.leaflet-container') &&
      !target.closest('.leaflet-popup-content-wrapper')
    ) {
      return;
    }

    const {
      anyOpenModal,
      hasOpenModal,
      modalEl,
      containRoot,
      scrollableAncestor,
      scrollableXAncestor,
    } = findScrollableContext(target);

    if (hasOpenModal && !modalEl) {
      prevent();
      if (dy !== 0) {
        triggerScrollJelly(anyOpenModal, dy > 0 ? 'down' : 'up');
      }
      return;
    }

    // Horizontal gesture inside horizontally scrollable table/bar (bounce strictly at edges)
    if (Math.abs(dx) > Math.abs(dy) && scrollableXAncestor) {
      const maxLeft = scrollableXAncestor.scrollWidth - scrollableXAncestor.clientWidth;
      if (dx > 0) {
        const remR = maxLeft - scrollableXAncestor.scrollLeft;
        if (remR <= dx + 4) {
          triggerScrollJelly(scrollableXAncestor, 'right', 'x');
        }
      } else if (dx < 0) {
        if (scrollableXAncestor.scrollLeft <= Math.abs(dx) + 4) {
          triggerScrollJelly(scrollableXAncestor, 'left', 'x');
        }
      }
      if (Math.abs(dy) < 2) return;
    }

    if (!hasOpenModal && !containRoot && !scrollableAncestor) {
      triggerMainDocumentScrollEdgeJelly(dy);
      return;
    }

    if (dy === 0) {
      if (hasOpenModal) prevent();
      return;
    }

    const dir: 'up' | 'down' = dy > 0 ? 'down' : 'up';
    let checkEl: HTMLElement | null = scrollableAncestor ?? target;
    const stopAt = modalEl ?? containRoot ?? scrollableAncestor;

    while (checkEl && checkEl !== document.body && checkEl !== document.documentElement) {
      if (isScrollContainerY(checkEl)) {
        const shouldContain = checkEl === stopAt || isContainedPopupRoot(checkEl);
        if (dy > 0) {
          const remainingDown = checkEl.scrollHeight - checkEl.clientHeight - checkEl.scrollTop;
          if (remainingDown <= 2) {
            if (shouldContain) {
              prevent();
              triggerScrollJelly(checkEl, 'down');
              return;
            }
          } else if (remainingDown <= dy + 4) {
            if (shouldContain) prevent();
            checkEl.scrollTop = checkEl.scrollHeight - checkEl.clientHeight;
            triggerScrollJelly(checkEl, 'down');
            return;
          } else {
            return;
          }
        } else {
          const remainingUp = checkEl.scrollTop;
          if (remainingUp <= 2) {
            if (shouldContain) {
              prevent();
              triggerScrollJelly(checkEl, 'up');
              return;
            }
          } else if (remainingUp <= Math.abs(dy) + 4) {
            if (shouldContain) prevent();
            checkEl.scrollTop = 0;
            triggerScrollJelly(checkEl, 'up');
            return;
          } else {
            return;
          }
        }
      }
      if (checkEl === stopAt) break;
      checkEl = checkEl.parentElement;
    }

    if (hasOpenModal || containRoot) {
      prevent();
      triggerScrollJelly(modalEl ?? containRoot ?? anyOpenModal, dir);
    } else {
      triggerMainDocumentScrollEdgeJelly(dy);
    }
  };

  const handleWheel = (ev: WheelEvent) => {
    const target = ev.target instanceof Element ? (ev.target as HTMLElement) : null;
    const dx = normalizeDelta(ev, 'x');
    const dy = normalizeDelta(ev, 'y');
    handleDirectionalDelta(target, dx, dy, () => {
      ev.preventDefault();
      ev.stopPropagation();
    });
  };

  // Track native scrollbar drag on ANY scrollable container AND the main browser scrollbar
  let scrollbarDrag: {
    el: HTMLElement | 'window';
    lastY: number;
    pinnedWindowY: number;
  } | null = null;

  const findScrollbarHit = (target: HTMLElement, clientX: number): HTMLElement | 'window' | null => {
    let cur: HTMLElement | null = target;
    while (cur && cur !== document.body && cur !== document.documentElement) {
      if (isScrollContainerY(cur)) {
        const rect = cur.getBoundingClientRect();
        const barStart = Math.min(rect.left + cur.clientLeft + cur.clientWidth - 4, rect.right - 18);
        const inBarStrip = clientX >= barStart && clientX <= rect.right + 4;
        if (inBarStrip) return cur;
      }
      cur = cur.parentElement;
    }
    if (!bodyLocked && clientX >= window.innerWidth - 22) {
      const docEl = document.scrollingElement || document.documentElement;
      if (docEl.scrollHeight > window.innerHeight + 4) {
        return 'window';
      }
    }
    return null;
  };

  const startScrollbarDrag = (target: HTMLElement | null, clientX: number, clientY: number) => {
    if (!target) return false;
    const hit = findScrollbarHit(target, clientX);
    if (hit) {
      scrollbarDrag = {
        el: hit,
        lastY: clientY,
        pinnedWindowY:
          window.scrollY || window.pageYOffset || document.documentElement.scrollTop || 0,
      };
      return true;
    }
    return false;
  };

  const handleMouseDown = (ev: MouseEvent) => {
    if (ev.button !== 0) return;
    const target = ev.target instanceof Element ? (ev.target as HTMLElement) : null;
    startScrollbarDrag(target, ev.clientX, ev.clientY);
  };

  const handlePointerDown = (ev: PointerEvent) => {
    if (ev.button !== 0) return;
    const target = ev.target instanceof Element ? (ev.target as HTMLElement) : null;
    startScrollbarDrag(target, ev.clientX, ev.clientY);
  };

  const handlePointerOrMouseMove = (clientY: number, buttons: number) => {
    if (!scrollbarDrag) return;
    if ((buttons & 1) === 0) {
      scrollbarDrag = null;
      return;
    }

    const { el, lastY } = scrollbarDrag;
    const moveDy = clientY - lastY;
    scrollbarDrag.lastY = clientY;
    if (Math.abs(moveDy) < 1) return;

    if (el === 'window') {
      const docEl = document.scrollingElement || document.documentElement;
      const curTop = window.scrollY || docEl.scrollTop || 0;
      const maxTop = Math.max(0, docEl.scrollHeight - window.innerHeight);
      const stage = getMainStage();
      if (moveDy > 0 && maxTop - curTop <= 2) {
        triggerScrollJelly(stage, 'down');
      } else if (moveDy < 0 && curTop <= 2) {
        triggerScrollJelly(stage, 'up');
      }
      return;
    }

    if (!bodyLocked && isContainedPopupRoot(el)) {
      const curWinY =
        window.scrollY || window.pageYOffset || document.documentElement.scrollTop || 0;
      if (Math.abs(curWinY - scrollbarDrag.pinnedWindowY) > 0) {
        window.scrollTo({ top: scrollbarDrag.pinnedWindowY, behavior: 'instant' as ScrollBehavior });
      }
    }

    const remainingDown = el.scrollHeight - el.clientHeight - el.scrollTop;
    const remainingUp = el.scrollTop;
    if (moveDy > 0 && remainingDown <= 2) {
      triggerScrollJelly(el, 'down');
    } else if (moveDy < 0 && remainingUp <= 2) {
      triggerScrollJelly(el, 'up');
    }
  };

  const handleMouseMove = (ev: MouseEvent) => {
    handlePointerOrMouseMove(ev.clientY, ev.buttons);
  };

  const handlePointerMove = (ev: PointerEvent) => {
    handlePointerOrMouseMove(ev.clientY, ev.buttons);
  };

  const handleDragEnd = () => {
    if (scrollbarDrag) {
      scrollbarDrag = null;
    }
  };

  const handleSelectStart = (ev: Event) => {
    if (scrollbarDrag) {
      ev.preventDefault();
    }
  };

  // Detect hitting extremes during scroll gestures / thumb drags via scroll events
  // across ALL scrollable containers AND the main document window.
  const lastScrollTopMap = new WeakMap<HTMLElement, number>();
  const lastScrollLeftMap = new WeakMap<HTMLElement, number>();
  let lastWinScrollY =
    typeof window !== 'undefined'
      ? window.scrollY || window.pageYOffset || document.documentElement.scrollTop || 0
      : 0;

  const handleScroll = (ev: Event) => {
    const isWindowTarget =
      ev.target === document ||
      ev.target === document.documentElement ||
      ev.target === document.body ||
      ev.target === window;

    if (isWindowTarget) {
      if (scrollbarDrag && scrollbarDrag.el !== 'window' && !bodyLocked && isContainedPopupRoot(scrollbarDrag.el)) {
        const curWinY =
          window.scrollY || window.pageYOffset || document.documentElement.scrollTop || 0;
        if (Math.abs(curWinY - scrollbarDrag.pinnedWindowY) > 0) {
          window.scrollTo({ top: scrollbarDrag.pinnedWindowY, behavior: 'instant' as ScrollBehavior });
        }
        return;
      }

      if (bodyLocked) return;
      const docEl = document.scrollingElement || document.documentElement;
      const curTop = window.scrollY || docEl.scrollTop || 0;
      const maxTop = Math.max(0, docEl.scrollHeight - window.innerHeight);
      const prevTop = lastWinScrollY;
      lastWinScrollY = curTop;
      const stage = getMainStage();
      if (curTop > prevTop && maxTop - curTop <= 2 && maxTop - prevTop > 2) {
        triggerScrollJelly(stage, 'down');
      } else if (curTop < prevTop && curTop <= 2 && prevTop > 2) {
        triggerScrollJelly(stage, 'up');
      }
      return;
    }

    const target = ev.target instanceof Element ? (ev.target as HTMLElement) : null;
    if (!target) return;

    if (isScrollContainerY(target)) {
      const prevTop = lastScrollTopMap.get(target) ?? target.scrollTop;
      const curTop = target.scrollTop;
      lastScrollTopMap.set(target, curTop);
      const maxTop = target.scrollHeight - target.clientHeight;
      if (curTop > prevTop && maxTop - curTop <= 2 && maxTop - prevTop > 2) {
        triggerScrollJelly(target, 'down');
      } else if (curTop < prevTop && curTop <= 2 && prevTop > 2) {
        triggerScrollJelly(target, 'up');
      }
    }

    if (isScrollContainerX(target)) {
      const prevLeft = lastScrollLeftMap.get(target) ?? target.scrollLeft;
      const curLeft = target.scrollLeft;
      lastScrollLeftMap.set(target, curLeft);
      const maxLeft = target.scrollWidth - target.clientWidth;
      if (curLeft > prevLeft && maxLeft - curLeft <= 2 && maxLeft - prevLeft > 2) {
        triggerScrollJelly(target, 'right', 'x');
      } else if (curLeft < prevLeft && curLeft <= 2 && prevLeft > 2) {
        triggerScrollJelly(target, 'left', 'x');
      }
    }
  };

  // Touch overscroll prevention & scroll-boundary jelly bounce
  let lastTouchX: number | null = null;
  let lastTouchY: number | null = null;
  let lastTouchTarget: HTMLElement | null = null;

  const handleTouchStart = (ev: TouchEvent) => {
    if (ev.touches.length !== 1) return;
    lastTouchX = ev.touches[0].clientX;
    lastTouchY = ev.touches[0].clientY;
    lastTouchTarget = ev.target instanceof Element ? (ev.target as HTMLElement) : null;
  };

  const handleTouchMove = (ev: TouchEvent) => {
    if (ev.touches.length !== 1) return;
    const currentX = ev.touches[0].clientX;
    const currentY = ev.touches[0].clientY;
    const dx = lastTouchX !== null ? lastTouchX - currentX : 0;
    const dy = lastTouchY !== null ? lastTouchY - currentY : 0;
    lastTouchX = currentX;
    lastTouchY = currentY;
    const target =
      (ev.target instanceof Element ? (ev.target as HTMLElement) : null) ?? lastTouchTarget;
    handleDirectionalDelta(target, dx, dy, () => {
      ev.preventDefault();
      ev.stopPropagation();
    });
  };

  const handleTouchEnd = () => {
    lastTouchX = null;
    lastTouchY = null;
    lastTouchTarget = null;
  };

  // Keyboard boundary guard (modal & main document at scroll boundaries only)
  const handleKeyDown = (ev: KeyboardEvent) => {
    const active = document.activeElement as HTMLElement | null;
    if (active) {
      if (['INPUT', 'TEXTAREA', 'SELECT', 'VIDEO', 'AUDIO'].includes(active.tagName)) return;
      if (ev.key === ' ' && (active.isContentEditable || active.matches('button, a, [role="button"], [role="checkbox"], [role="switch"], [role="slider"]'))) {
        return;
      }
    }

    let dir: 'up' | 'down' | null = null;
    if (ev.key === 'ArrowDown' || ev.key === 'PageDown' || ev.key === 'End' || ev.key === ' ') {
      dir = 'down';
    } else if (ev.key === 'ArrowUp' || ev.key === 'PageUp' || ev.key === 'Home') {
      dir = 'up';
    }
    if (!dir) return;

    const modal = document.querySelector('[aria-modal="true"]') as HTMLElement | null;
    if (modal) {
      const targetNode = (ev.target as HTMLElement | null) && modal.contains(ev.target as Node)
        ? (ev.target as HTMLElement)
        : modal;
      const scrollEl = findScrollableContext(targetNode).scrollableAncestor || modal;
      if (scrollEl.scrollHeight <= scrollEl.clientHeight + 2) return;
      if (dir === 'down' && scrollEl.scrollHeight - scrollEl.clientHeight - scrollEl.scrollTop <= 2) {
        ev.preventDefault();
        triggerScrollJelly(scrollEl, 'down');
      } else if (dir === 'up' && scrollEl.scrollTop <= 2) {
        ev.preventDefault();
        triggerScrollJelly(scrollEl, 'up');
      }
      return;
    }

    const docEl = document.scrollingElement || document.documentElement;
    const curTop = window.scrollY || docEl.scrollTop || 0;
    const maxTop = Math.max(0, docEl.scrollHeight - window.innerHeight);
    const stage = getMainStage();
    if (dir === 'down' && maxTop - curTop <= 2) {
      triggerScrollJelly(stage, 'down');
    } else if (dir === 'up' && curTop <= 2) {
      triggerScrollJelly(stage, 'up');
    }
  };

  window.addEventListener('wheel', handleWheel, { passive: false, capture: true });
  window.addEventListener('mousedown', handleMouseDown, { capture: true });
  window.addEventListener('pointerdown', handlePointerDown, { capture: true });
  window.addEventListener('mousemove', handleMouseMove, { capture: true });
  window.addEventListener('pointermove', handlePointerMove, { capture: true });
  window.addEventListener('mouseup', handleDragEnd, { capture: true });
  window.addEventListener('pointerup', handleDragEnd, { capture: true });
  window.addEventListener('pointercancel', handleDragEnd, { capture: true });
  window.addEventListener('blur', handleDragEnd);
  window.addEventListener('selectstart', handleSelectStart, { capture: true });
  window.addEventListener('scroll', handleScroll, { capture: true, passive: true });
  window.addEventListener('touchstart', handleTouchStart, { passive: true, capture: true });
  window.addEventListener('touchmove', handleTouchMove, { passive: false, capture: true });
  window.addEventListener('touchend', handleTouchEnd, { passive: true, capture: true });
  window.addEventListener('touchcancel', handleTouchEnd, { passive: true, capture: true });
  window.addEventListener('keydown', handleKeyDown, { capture: true });

  return () => {
    observer.disconnect();
    window.removeEventListener('wheel', handleWheel, { capture: true });
    window.removeEventListener('mousedown', handleMouseDown, { capture: true });
    window.removeEventListener('pointerdown', handlePointerDown, { capture: true });
    window.removeEventListener('mousemove', handleMouseMove, { capture: true });
    window.removeEventListener('pointermove', handlePointerMove, { capture: true });
    window.removeEventListener('mouseup', handleDragEnd, { capture: true });
    window.removeEventListener('pointerup', handleDragEnd, { capture: true });
    window.removeEventListener('pointercancel', handleDragEnd, { capture: true });
    window.removeEventListener('blur', handleDragEnd);
    window.removeEventListener('selectstart', handleSelectStart, { capture: true });
    window.removeEventListener('scroll', handleScroll, { capture: true });
    window.removeEventListener('touchstart', handleTouchStart, { capture: true });
    window.removeEventListener('touchmove', handleTouchMove, { capture: true });
    window.removeEventListener('touchend', handleTouchEnd, { capture: true });
    window.removeEventListener('touchcancel', handleTouchEnd, { capture: true });
    window.removeEventListener('keydown', handleKeyDown, { capture: true });
    unlockBodyScroll();
  };
}
