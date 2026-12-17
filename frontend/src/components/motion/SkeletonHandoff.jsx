import React from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';

export function SkeletonBlock({ className = 'h-4 w-full' }) {
  return <div aria-hidden="true" className={`rounded-md nv-shimmer ${className}`} />;
}

export default function SkeletonHandoff({
  loading = false,
  contentKey,
  skeleton,
  children,
  minHeightClass = '',
}) {
  const shouldReduceMotion = useReducedMotion();
  const activeKey = loading ? 'skeleton' : String(contentKey || 'content');

  return (
    <div className={`relative ${minHeightClass}`}>
      <AnimatePresence mode="popLayout" initial={false}>
        <motion.div
          key={activeKey}
          initial={
            shouldReduceMotion
              ? { opacity: 0 }
              : { opacity: 0, scale: 0.985 }
          }
          animate={
            shouldReduceMotion
              ? { opacity: 1 }
              : { opacity: 1, scale: 1 }
          }
          exit={
            shouldReduceMotion
              ? { opacity: 0 }
              : { opacity: 0, scale: 0.985 }
          }
          transition={{ duration: 0.22, ease: [0.23, 1, 0.32, 1] }}
        >
          {loading ? skeleton : children}
        </motion.div>
      </AnimatePresence>
    </div>
  );
}
