import React, { useEffect, useRef, useState } from 'react';
import { motion, useReducedMotion } from 'motion/react';
import { Check } from 'lucide-react';

const HOLD_DURATION_MS = 900;

export default function HoldToConfirmButton({
  label = 'Hold to Confirm',
  holdingLabel = 'Keep holding…',
  confirmedLabel = 'Confirmed',
  onConfirm,
  disabled = false,
  variant = 'primary', // 'primary' | 'danger'
  icon: Icon = null,
  className = '',
}) {
  const shouldReduceMotion = useReducedMotion();
  const [holding, setHolding] = useState(false);
  const [progress, setProgress] = useState(0);
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);

  const rafRef = useRef(null);
  const startTimeRef = useRef(0);
  const triggeredRef = useRef(false);
  const keyboardHoldingRef = useRef(false);

  useEffect(() => {
    return () => {
      if (rafRef.current) cancelAnimationFrame(rafRef.current);
    };
  }, []);

  const triggerConfirm = async () => {
    if (triggeredRef.current) return;
    triggeredRef.current = true;
    setHolding(false);
    setProgress(1);
    setBusy(true);
    try {
      await onConfirm?.();
      setConfirmed(true);
      setTimeout(() => {
        setConfirmed(false);
        setProgress(0);
        triggeredRef.current = false;
      }, 1500);
    } catch {
      setConfirmed(false);
      setProgress(0);
      triggeredRef.current = false;
    } finally {
      setBusy(false);
    }
  };

  const startHold = () => {
    if (disabled || busy || confirmed) return;
    triggeredRef.current = false;
    setHolding(true);
    startTimeRef.current = performance.now();

    const step = (now) => {
      const elapsed = now - startTimeRef.current;
      const pct = Math.min(1, elapsed / HOLD_DURATION_MS);
      setProgress(pct);
      if (pct >= 1) {
        triggerConfirm();
      } else {
        rafRef.current = requestAnimationFrame(step);
      }
    };
    rafRef.current = requestAnimationFrame(step);
  };

  const cancelHold = () => {
    if (rafRef.current) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    keyboardHoldingRef.current = false;
    if (!triggeredRef.current) {
      setHolding(false);
      setProgress(0);
    }
  };

  const handleKeyDown = (e) => {
    if (e.code === 'Space' || e.key === ' ') {
      e.preventDefault();
      if (!e.repeat && !keyboardHoldingRef.current) {
        keyboardHoldingRef.current = true;
        startHold();
      }
    }
  };

  const handleKeyUp = (e) => {
    if (e.code === 'Space' || e.key === ' ') {
      e.preventDefault();
      cancelHold();
    }
  };

  const nearCompleteShake =
    !shouldReduceMotion && holding && progress >= 0.7 && progress < 1
      ? Math.sin(progress * 90) * 1.8
      : 0;

  const baseBg =
    variant === 'danger'
      ? 'bg-red-50 text-statute-crimson border-red-300'
      : 'bg-cobalt-soft text-cobalt border-cobalt/35';

  const fillBg =
    variant === 'danger'
      ? 'bg-statute-crimson text-white'
      : 'bg-cobalt text-white';

  const clipPercent = Math.round((1 - progress) * 100);

  return (
    <motion.button
      type="button"
      disabled={disabled || busy}
      onPointerDown={startHold}
      onPointerUp={cancelHold}
      onPointerLeave={cancelHold}
      onPointerCancel={cancelHold}
      onKeyDown={handleKeyDown}
      onKeyUp={handleKeyUp}
      animate={{
        scale: holding && !shouldReduceMotion ? 0.97 : 1,
        x: nearCompleteShake,
      }}
      transition={{ type: 'spring', stiffness: 480, damping: 30 }}
      aria-label={`${label}. Hold pointer or Space key for 0.9 seconds to confirm.`}
      className={`relative overflow-hidden select-none h-11 px-5 rounded-lg border text-xs sm:text-sm font-semibold disabled:opacity-50 inline-flex items-center justify-center gap-2 ${baseBg} ${className}`}
    >
      {/* Base idle label */}
      <span className="relative z-10 inline-flex items-center gap-2">
        {confirmed ? (
          <>
            <Check className="w-4 h-4" aria-hidden="true" />
            <span>{confirmedLabel}</span>
          </>
        ) : (
          <>
            {Icon && <Icon className="w-4 h-4" aria-hidden="true" />}
            <span>{busy ? 'Processing…' : holding ? holdingLabel : label}</span>
          </>
        )}
      </span>

      {/* Clipped deliberate fill layer: linear during hold, fast ease-out rollback */}
      <div
        aria-hidden="true"
        style={{
          clipPath: `inset(0 ${confirmed ? 0 : clipPercent}% 0 0)`,
          transition: holding
            ? 'none'
            : 'clip-path 200ms cubic-bezier(0.23, 1, 0.32, 1)',
        }}
        className={`absolute inset-0 z-20 flex items-center justify-center gap-2 pointer-events-none ${fillBg}`}
      >
        {confirmed ? (
          <>
            <Check className="w-4 h-4" />
            <span>{confirmedLabel}</span>
          </>
        ) : (
          <>
            {Icon && <Icon className="w-4 h-4" />}
            <span>{busy ? 'Processing…' : holding ? holdingLabel : label}</span>
          </>
        )}
      </div>
    </motion.button>
  );
}
