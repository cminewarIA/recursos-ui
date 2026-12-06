import React, { useEffect, useRef } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';

export const COCKPIT_SPRING = {
  type: 'spring' as const,
  stiffness: 330,
  damping: 18,
  mass: 0.85,
};

export const COCKPIT_PILL_SPRING = {
  type: 'spring' as const,
  stiffness: 420,
  damping: 20,
  mass: 0.74,
};

export const COCKPIT_EASE = [0.34, 1.48, 0.64, 1] as const;

interface MorphPillProps {
  layoutId: string;
  className?: string;
}

/**
 * Cápsula activa animada mediante layoutId compartido (Framer Motion / motion v12).
 * Se desliza con física de resorte real entre pestañas y barras segmentadas.
 */
export const MorphPill: React.FC<MorphPillProps> = ({ layoutId, className = '' }) => {
  return (
    <motion.span
      layoutId={layoutId}
      transition={COCKPIT_PILL_SPRING}
      aria-hidden="true"
      className={`cockpit-tab-active pointer-events-none absolute inset-0 -z-0 ${className}`}
    />
  );
};

interface AnimatedMetricValueProps {
  value: number;
  decimals?: number;
  prefix?: string;
  suffix?: string;
  className?: string;
  formatFn?: (val: number) => string;
}

/**
 * Contador numérico animado de alto rendimiento (60 FPS sin re-renderizados React por cuadro).
 */
export const AnimatedMetricValue: React.FC<AnimatedMetricValueProps> = ({
  value,
  decimals = 1,
  prefix = '',
  suffix = '',
  className = '',
  formatFn,
}) => {
  const prefersReduced = useReducedMotion();
  const safeVal = Number.isFinite(value) ? value : 0;
  const spanRef = useRef<HTMLSpanElement | null>(null);
  const currentRef = useRef<number>(safeVal);
  const lastTextRef = useRef<string>('');

  useEffect(() => {
    const el = spanRef.current;
    if (!el) return;

    const renderNum = (v: number) => {
      if (formatFn) return `${prefix}${formatFn(v)}${suffix}`;
      return `${prefix}${v.toFixed(decimals)}${suffix}`;
    };

    const setTextSafe = (txt: string) => {
      if (lastTextRef.current !== txt) {
        lastTextRef.current = txt;
        el.textContent = txt;
      }
    };

    const targetText = renderNum(safeVal);
    if (prefersReduced || Math.abs(safeVal - currentRef.current) < 0.0005 || targetText === lastTextRef.current) {
      currentRef.current = safeVal;
      setTextSafe(targetText);
      return;
    }

    const startVal = currentRef.current;
    const delta = safeVal - startVal;
    const startTime = performance.now();
    const duration = 520;
    let rafId = 0;

    const step = (now: number) => {
      const elapsed = now - startTime;
      const t = Math.min(1, elapsed / duration);
      const eased = 1 - Math.pow(1 - t, 3);
      const next = startVal + delta * eased;
      currentRef.current = next;
      setTextSafe(renderNum(next));
      if (t < 1) {
        rafId = requestAnimationFrame(step);
      } else {
        currentRef.current = safeVal;
        setTextSafe(targetText);
      }
    };

    rafId = requestAnimationFrame(step);
    return () => cancelAnimationFrame(rafId);
  }, [safeVal, decimals, prefix, suffix, prefersReduced, formatFn]);

  return (
    <span ref={spanRef} className={`tabular-nums ${className}`}>
      {formatFn ? `${prefix}${formatFn(safeVal)}${suffix}` : `${prefix}${safeVal.toFixed(decimals)}${suffix}`}
    </span>
  );
};

interface ViewStageProps {
  tabKey: string;
  children: React.ReactNode;
}

/**
 * Escenario animado para transiciones fluidas entre vistas principales y subpestañas.
 */
export const ViewStage: React.FC<ViewStageProps> = ({ tabKey, children }) => {
  const prefersReduced = useReducedMotion();
  return (
    <div className="relative overflow-x-clip">
      <AnimatePresence mode="popLayout" initial={false}>
        <motion.div
          key={tabKey}
          initial={prefersReduced ? false : { opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          exit={
            prefersReduced
              ? undefined
              : { opacity: 0, y: -6, transition: { duration: 0.16, ease: 'easeOut' } }
          }
          transition={prefersReduced ? { duration: 0.01 } : COCKPIT_SPRING}
          className="w-full"
        >
          {children}
        </motion.div>
      </AnimatePresence>
    </div>
  );
};

interface AccordionBodyProps {
  open: boolean;
  children: React.ReactNode;
  className?: string;
}

/**
 * Contenedor colapsable con transición limpia de altura + opacidad.
 */
export const AccordionBody: React.FC<AccordionBodyProps> = ({ open, children, className = '' }) => {
  const prefersReduced = useReducedMotion();
  return (
    <AnimatePresence initial={false}>
      {open && (
        <motion.div
          initial={prefersReduced ? false : { opacity: 0, height: 0, y: -4 }}
          animate={{ opacity: 1, height: 'auto', y: 0 }}
          exit={prefersReduced ? undefined : { opacity: 0, height: 0, y: -4 }}
          transition={
            prefersReduced
              ? { duration: 0.01 }
              : {
                  height: { duration: 0.24, ease: [0.22, 1, 0.36, 1] },
                  opacity: { duration: 0.2 },
                  y: COCKPIT_SPRING,
                }
          }
          className={`overflow-hidden ${className}`}
        >
          {children}
        </motion.div>
      )}
    </AnimatePresence>
  );
};

