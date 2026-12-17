import React, { useState } from 'react';
import { motion, useReducedMotion } from 'motion/react';

export default function ToggleSquash({
  id,
  checked = false,
  onChange,
  label,
  description = '',
  disabled = false,
}) {
  const shouldReduceMotion = useReducedMotion();
  const [pressing, setPressing] = useState(false);

  const handleToggle = () => {
    if (disabled) return;
    onChange?.(!checked);
  };

  return (
    <div className="flex items-start justify-between gap-3">
      <div className="min-w-0">
        {label && (
          <label
            htmlFor={id}
            className={`block text-xs font-medium text-ink select-none ${
              disabled ? 'opacity-50' : 'cursor-pointer'
            }`}
          >
            {label}
          </label>
        )}
        {description && (
          <p className="text-[11px] text-muted mt-0.5 leading-snug">{description}</p>
        )}
      </div>

      <button
        id={id}
        type="button"
        role="switch"
        aria-checked={checked}
        disabled={disabled}
        onClick={handleToggle}
        onPointerDown={() => !disabled && setPressing(true)}
        onPointerUp={() => setPressing(false)}
        onPointerLeave={() => setPressing(false)}
        onPointerCancel={() => setPressing(false)}
        className={`relative inline-flex h-6 w-11 shrink-0 items-center rounded-full border p-0.5 transition-colors duration-150 disabled:opacity-50 ${
          checked
            ? 'bg-cobalt border-cobalt'
            : 'bg-stone border-black/15'
        }`}
      >
        <motion.span
          aria-hidden="true"
          animate={
            shouldReduceMotion
              ? {
                  x: checked ? 20 : 0,
                  scaleX: 1,
                  scaleY: 1,
                }
              : {
                  x: checked ? 20 : 0,
                  scaleX: pressing ? 1.24 : 1,
                  scaleY: pressing ? 0.88 : 1,
                }
          }
          transition={
            shouldReduceMotion
              ? { duration: 0.12 }
              : { type: 'spring', stiffness: 520, damping: 28, mass: 0.6 }
          }
          style={{ originX: checked ? 1 : 0 }}
          className="block h-[18px] w-[18px] rounded-full bg-white shadow-sm"
        />
      </button>
    </div>
  );
}
