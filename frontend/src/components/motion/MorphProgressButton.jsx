import React from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import { AlertCircle, Check, Loader2 } from 'lucide-react';

/**
 * Single-container morphing submit button:
 * idle -> loading (staged progress bar) -> success (check) -> error (gentle shake)
 */
export default function MorphProgressButton({
  state = 'idle', // 'idle' | 'loading' | 'success' | 'error'
  idleLabel = 'Submit Protected Complaint',
  loadingStageLabel = 'Sealing SHA-256…',
  progress = 0.35, // 0..1
  successLabel = 'Sealed',
  errorLabel = 'Retry Submission',
  disabled = false,
  type = 'submit',
  onClick,
  className = '',
}) {
  const shouldReduceMotion = useReducedMotion();

  const isError = state === 'error';
  const isSuccess = state === 'success';
  const isLoading = state === 'loading';

  const bgClass = isSuccess
    ? 'bg-statute-emerald text-white'
    : isError
    ? 'bg-statute-crimson text-white'
    : 'bg-cobalt hover:bg-cobalt-hover text-white';

  return (
    <motion.button
      type={type}
      disabled={disabled || isLoading}
      onClick={onClick}
      layout={!shouldReduceMotion}
      animate={
        isError && !shouldReduceMotion
          ? { x: [0, -6, 6, -4, 4, 0] }
          : { x: 0 }
      }
      transition={
        isError
          ? { duration: 0.35, ease: [0.23, 1, 0.32, 1] }
          : { layout: { type: 'spring', stiffness: 420, damping: 34 } }
      }
      whileTap={!isLoading && !disabled && !shouldReduceMotion ? { scale: 0.97 } : undefined}
      className={`relative overflow-hidden h-12 px-5 rounded-xl text-sm font-semibold transition-colors duration-150 disabled:opacity-70 inline-flex items-center justify-center gap-2 ${bgClass} ${className}`}
    >
      {/* Progress track during loading */}
      {isLoading && (
        <motion.span
          aria-hidden="true"
          initial={{ scaleX: 0 }}
          animate={{ scaleX: Math.max(0.12, Math.min(1, progress)) }}
          transition={{ duration: 0.25, ease: 'linear' }}
          style={{ transformOrigin: 'left center' }}
          className="absolute inset-0 bg-white/15 pointer-events-none"
        />
      )}

      <AnimatePresence mode="popLayout" initial={false}>
        <motion.span
          key={`${state}-${isLoading ? loadingStageLabel : ''}`}
          initial={shouldReduceMotion ? { opacity: 0 } : { opacity: 0, y: 6 }}
          animate={shouldReduceMotion ? { opacity: 1 } : { opacity: 1, y: 0 }}
          exit={shouldReduceMotion ? { opacity: 0 } : { opacity: 0, y: -6 }}
          transition={{ duration: 0.16, ease: [0.23, 1, 0.32, 1] }}
          className="relative z-10 inline-flex items-center gap-2"
        >
          {isLoading && <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />}
          {isSuccess && <Check className="w-4 h-4" aria-hidden="true" />}
          {isError && <AlertCircle className="w-4 h-4" aria-hidden="true" />}
          <span>
            {isLoading
              ? loadingStageLabel
              : isSuccess
              ? successLabel
              : isError
              ? errorLabel
              : idleLabel}
          </span>
        </motion.span>
      </AnimatePresence>
    </motion.button>
  );
}
