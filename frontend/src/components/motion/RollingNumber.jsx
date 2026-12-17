import React from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';

/**
 * Vertical tabular-nums digit roller with zero horizontal jitter.
 */
export default function RollingNumber({
  value = 0,
  format = (n) => new Intl.NumberFormat().format(n),
  className = '',
}) {
  const shouldReduceMotion = useReducedMotion();
  const formatted = format(value);
  const chars = String(formatted).split('');

  return (
    <span
      className={`inline-flex items-baseline tabular-nums overflow-hidden ${className}`}
      aria-label={String(formatted)}
    >
      {chars.map((char, idx) => {
        const isDigit = /\d/.test(char);
        if (!isDigit) {
          return (
            <span key={`sep-${idx}`} aria-hidden="true">
              {char}
            </span>
          );
        }
        return (
          <span
            key={`pos-${chars.length - idx}`}
            aria-hidden="true"
            className="relative inline-block overflow-hidden"
            style={{ lineHeight: '1.15em', height: '1.15em' }}
          >
            <AnimatePresence mode="popLayout" initial={false}>
              <motion.span
                key={char}
                initial={
                  shouldReduceMotion
                    ? { opacity: 0 }
                    : { y: '45%', opacity: 0 }
                }
                animate={
                  shouldReduceMotion
                    ? { opacity: 1 }
                    : { y: '0%', opacity: 1 }
                }
                exit={
                  shouldReduceMotion
                    ? { opacity: 0 }
                    : { y: '-45%', opacity: 0 }
                }
                transition={{ duration: 0.2, ease: [0.23, 1, 0.32, 1] }}
                className="inline-block"
              >
                {char}
              </motion.span>
            </AnimatePresence>
          </span>
        );
      })}
    </span>
  );
}
