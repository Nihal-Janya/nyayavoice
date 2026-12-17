import React, { useEffect, useRef, useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';

/**
 * Origin-aware popover / action menu.
 * Dynamically scales from its trigger anchor (e.g. 'top right', 'bottom left').
 */
export default function OriginMenu({
  trigger,
  children,
  origin = 'top right',
  align = 'right', // 'left' | 'right'
  placement = 'bottom', // 'bottom' | 'top'
  open: controlledOpen,
  onOpenChange,
  widthClass = 'w-64',
}) {
  const shouldReduceMotion = useReducedMotion();
  const [internalOpen, setInternalOpen] = useState(false);
  const isOpen = controlledOpen !== undefined ? controlledOpen : internalOpen;

  const setOpen = (next) => {
    if (controlledOpen === undefined) setInternalOpen(next);
    onOpenChange?.(next);
  };

  const containerRef = useRef(null);
  const triggerRef = useRef(null);
  const setOpenRef = useRef(setOpen);
  setOpenRef.current = setOpen;

  useEffect(() => {
    if (!isOpen) return;
    const onPointerDown = (e) => {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setOpenRef.current(false);
      }
    };
    const onKeyDown = (e) => {
      if (e.key === 'Escape') {
        e.stopPropagation();
        setOpenRef.current(false);
        const focusable = triggerRef.current?.querySelector('button, [tabindex]');
        focusable?.focus();
      }
    };
    document.addEventListener('pointerdown', onPointerDown);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('pointerdown', onPointerDown);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, [isOpen]);

  const posClass = `${placement === 'top' ? 'bottom-full mb-2' : 'top-full mt-2'} ${
    align === 'left' ? 'left-0' : 'right-0'
  }`;

  return (
    <div ref={containerRef} className="relative inline-block">
      <div ref={triggerRef}>
        {trigger({
          open: isOpen,
          toggle: () => setOpen(!isOpen),
          close: () => setOpen(false),
        })}
      </div>

      <AnimatePresence>
        {isOpen && (
          <motion.div
            role="menu"
            style={{ transformOrigin: origin }}
            initial={
              shouldReduceMotion
                ? { opacity: 0 }
                : { opacity: 0, scale: 0.94 }
            }
            animate={
              shouldReduceMotion
                ? { opacity: 1 }
                : { opacity: 1, scale: 1 }
            }
            exit={
              shouldReduceMotion
                ? { opacity: 0 }
                : {
                    opacity: 0,
                    scale: 0.94,
                    transition: { duration: 0.12, ease: [0.23, 1, 0.32, 1] },
                  }
            }
            transition={{ duration: 0.18, ease: [0.23, 1, 0.32, 1] }}
            className={`absolute z-50 ${posClass} ${widthClass} rounded-xl border border-black/15 bg-surface shadow-lg p-1.5`}
          >
            {typeof children === 'function'
              ? children({ close: () => setOpen(false) })
              : children}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
