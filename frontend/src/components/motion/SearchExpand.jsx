import React, { useEffect, useRef, useState } from 'react';
import { motion, useReducedMotion } from 'motion/react';
import { Search, X } from 'lucide-react';

/**
 * Compact 40px icon pill that expands to 240-260px input with focus handoff
 * and smooth collapse on Escape or empty blur.
 */
export default function SearchExpand({
  value = '',
  onChange,
  onSubmit,
  placeholder = 'Track Case ID…',
  ariaLabel = 'Search or track case',
  expandedWidth = 256,
  compactLabel = '',
}) {
  const shouldReduceMotion = useReducedMotion();
  const [expanded, setExpanded] = useState(Boolean(value));
  const inputRef = useRef(null);

  useEffect(() => {
    if (expanded) {
      const id = requestAnimationFrame(() => inputRef.current?.focus());
      return () => cancelAnimationFrame(id);
    }
  }, [expanded]);

  const handleCollapseIfEmpty = () => {
    if (!value || !value.trim()) {
      setExpanded(false);
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Escape') {
      e.preventDefault();
      onChange?.('');
      setExpanded(false);
    }
  };

  const handleFormSubmit = (e) => {
    e.preventDefault();
    if (!expanded) {
      setExpanded(true);
      return;
    }
    onSubmit?.(value);
  };

  return (
    <motion.form
      onSubmit={handleFormSubmit}
      initial={false}
      animate={{
        width: expanded ? expandedWidth : compactLabel ? 'auto' : 40,
      }}
      transition={
        shouldReduceMotion
          ? { duration: 0.1 }
          : { type: 'spring', stiffness: 420, damping: 34 }
      }
      className="relative flex items-center h-9 rounded-lg border border-black/15 bg-paper overflow-hidden focus-within:border-cobalt"
    >
      <button
        type="button"
        onClick={() => {
          if (expanded && value?.trim()) {
            onSubmit?.(value);
          } else {
            setExpanded(true);
          }
        }}
        aria-label={ariaLabel}
        className={`h-9 shrink-0 flex items-center justify-center text-muted hover:text-ink transition-colors ${
          !expanded && compactLabel ? 'px-3 gap-1.5' : 'w-9'
        }`}
      >
        <Search className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
        {!expanded && compactLabel && (
          <span className="text-xs font-medium text-ink whitespace-nowrap">
            {compactLabel}
          </span>
        )}
      </button>

      {expanded && (
        <>
          <input
            ref={inputRef}
            type="text"
            value={value}
            onChange={(e) => onChange?.(e.target.value)}
            onBlur={handleCollapseIfEmpty}
            onKeyDown={handleKeyDown}
            placeholder={placeholder}
            aria-label={ariaLabel}
            spellCheck={false}
            autoComplete="off"
            className="flex-1 min-w-0 h-full bg-transparent pr-7 text-xs font-mono text-ink placeholder:font-sans placeholder:text-muted focus:outline-none"
          />
          {value && (
            <button
              type="button"
              onClick={() => {
                onChange?.('');
                inputRef.current?.focus();
              }}
              aria-label="Clear search"
              className="absolute right-1.5 p-1 rounded text-muted hover:text-ink"
            >
              <X className="w-3 h-3" aria-hidden="true" />
            </button>
          )}
        </>
      )}
    </motion.form>
  );
}
