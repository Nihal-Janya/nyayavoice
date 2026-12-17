import React, { useId } from 'react';
import { motion, useReducedMotion } from 'motion/react';

export default function PillTabs({
  tabs = [],
  activeId,
  onChange,
  ariaLabel = 'Tabs',
  layoutGroupId,
  size = 'md', // 'sm' | 'md'
  className = '',
  variant = 'stone', // 'stone' | 'cobalt'
}) {
  const autoId = useId();
  const groupId = layoutGroupId || `pill-tabs-${autoId}`;
  const shouldReduceMotion = useReducedMotion();

  const handleKeyDown = (e, idx) => {
    if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
    e.preventDefault();
    const nextIdx =
      e.key === 'ArrowRight'
        ? (idx + 1) % tabs.length
        : (idx - 1 + tabs.length) % tabs.length;
    onChange?.(tabs[nextIdx].id);
  };

  return (
    <div
      role="tablist"
      aria-label={ariaLabel}
      className={`inline-flex flex-wrap items-center gap-1 rounded-xl border border-black/12 bg-stone p-1 ${className}`}
    >
      {tabs.map((tab, idx) => {
        const isActive = tab.id === activeId;
        const Icon = tab.icon;
        return (
          <motion.button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={isActive}
            tabIndex={isActive ? 0 : -1}
            onClick={() => onChange?.(tab.id)}
            onKeyDown={(e) => handleKeyDown(e, idx)}
            whileTap={shouldReduceMotion ? undefined : { scale: 0.97 }}
            className={`relative rounded-lg font-medium transition-colors duration-150 inline-flex items-center gap-1.5 select-none ${
              size === 'sm' ? 'px-2.5 py-1 text-xs' : 'px-3.5 py-1.5 text-xs sm:text-sm'
            } ${
              isActive
                ? variant === 'cobalt'
                  ? 'text-white'
                  : 'text-ink'
                : 'text-muted hover:text-ink'
            }`}
          >
            {isActive && (
              <motion.div
                layoutId={groupId}
                transition={
                  shouldReduceMotion
                    ? { duration: 0.1 }
                    : { type: 'spring', stiffness: 420, damping: 32 }
                }
                className={`absolute inset-0 rounded-lg ${
                  variant === 'cobalt'
                    ? 'bg-cobalt shadow-sm'
                    : 'bg-surface shadow-sm border border-black/10'
                }`}
              />
            )}
            <span className="relative z-10 inline-flex items-center gap-1.5">
              {Icon && <Icon className="w-3.5 h-3.5" aria-hidden="true" />}
              <span>{tab.label}</span>
              {tab.badge !== undefined && tab.badge !== null && (
                <span
                  className={`px-1.5 py-0.5 rounded font-mono text-[10px] tabular-nums ${
                    isActive && variant === 'cobalt'
                      ? 'bg-white/20 text-white'
                      : 'bg-paper border border-black/10 text-ink'
                  }`}
                >
                  {tab.badge}
                </span>
              )}
            </span>
          </motion.button>
        );
      })}
    </div>
  );
}
