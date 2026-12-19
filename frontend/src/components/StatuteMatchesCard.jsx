import React, { useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import { BookOpen, ChevronDown, ChevronUp, ShieldCheck } from 'lucide-react';

function clampPercent(score) {
  const numeric = Number(score);
  if (!Number.isFinite(numeric)) return 0;
  return Math.round(Math.min(1, Math.max(0, numeric)) * 100);
}

function getScoreBarClass(percent) {
  if (percent >= 75) return 'bg-statute-emerald';
  if (percent >= 50) return 'bg-cobalt';
  return 'bg-statute-amber';
}

function getScoreTextClass(percent) {
  if (percent >= 75) return 'text-statute-emerald';
  if (percent >= 50) return 'text-cobalt';
  return 'text-statute-amber';
}

export default function StatuteMatchesCard({ matches = [], compact = false }) {
  const shouldReduceMotion = useReducedMotion();
  const [expanded, setExpanded] = useState(true);

  if (!Array.isArray(matches) || matches.length === 0) {
    return null;
  }

  const visibleMatches = compact ? matches.slice(0, 3) : matches;

  const renderMatchRow = (match, idx) => {
    const pct = clampPercent(match.score);
    const barClass = getScoreBarClass(pct);
    const textClass = getScoreTextClass(pct);

    return (
      <article
        key={`${match.code || 'statute'}-${idx}`}
        className={`rounded-xl border border-black/10 bg-paper space-y-2.5 overflow-hidden ${
          compact ? 'p-3.5' : 'p-4'
        }`}
      >
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5 min-w-0">
            <span
              translate="no"
              className="inline-flex items-center px-2.5 py-0.5 rounded-md border border-cobalt/25 bg-cobalt-soft text-cobalt font-mono text-xs font-semibold"
            >
              {match.code}
            </span>
            {match.legacy_ipc && (
              <span
                translate="no"
                className="inline-flex items-center px-2 py-0.5 rounded-md border border-black/12 bg-surface text-muted font-mono text-[11px] font-medium"
              >
                {match.legacy_ipc}
              </span>
            )}
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <div
              className="w-16 sm:w-20 h-1.5 rounded-full bg-black/10 overflow-hidden"
              role="progressbar"
              aria-valuenow={pct}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-label={`${pct}% statutory match`}
            >
              <motion.div
                initial={shouldReduceMotion ? { scaleX: pct / 100 } : { scaleX: 0 }}
                animate={{ scaleX: pct / 100 }}
                transition={{ duration: 0.45, ease: [0.23, 1, 0.32, 1], delay: idx * 0.05 }}
                style={{ transformOrigin: 'left center' }}
                className={`h-full w-full ${barClass}`}
              />
            </div>
            <span className={`font-mono text-[11px] font-semibold tabular-nums ${textClass}`}>
              {pct}% match
            </span>
          </div>
        </div>

        <div className="space-y-1 min-w-0">
          <h4
            className={`font-serif font-semibold text-ink leading-snug break-words ${
              compact ? 'text-sm' : 'text-[15px]'
            }`}
          >
            {match.title}
          </h4>
          {!compact && match.summary && (
            <p className="text-xs text-ink/80 leading-relaxed break-words [overflow-wrap:anywhere]">
              {match.summary}
            </p>
          )}
        </div>

        {match.punishment && (
          <p className="text-xs text-muted leading-relaxed break-words">
            <span className="font-medium text-ink/80">Punishment:</span> {match.punishment}
          </p>
        )}

        <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
          {typeof match.cognizable === 'boolean' && (
            <span
              className={`inline-flex items-center px-2 py-0.5 rounded-full border text-[11px] font-medium ${
                match.cognizable
                  ? 'border-red-300/80 bg-red-50 text-statute-crimson'
                  : 'border-slate-300 bg-slate-100 text-statute-slate'
              }`}
            >
              {match.cognizable ? 'Cognizable' : 'Non-Cognizable'}
            </span>
          )}

          {typeof match.bailable === 'boolean' && (
            <span
              className={`inline-flex items-center px-2 py-0.5 rounded-full border text-[11px] font-medium ${
                match.bailable
                  ? 'border-emerald-300/80 bg-emerald-50 text-statute-emerald'
                  : 'border-amber-300/80 bg-amber-50 text-statute-amber'
              }`}
            >
              {match.bailable ? 'Bailable' : 'Non-Bailable'}
            </span>
          )}

          {match.prelim_enquiry_eligible && (
            <span className="inline-flex items-center px-2 py-0.5 rounded-full border border-cobalt/25 bg-cobalt-soft text-cobalt text-[11px] font-medium">
              14d Prelim Eligible
            </span>
          )}

          {match.woman_officer_required && (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full border border-amber-300 bg-amber-50 text-statute-amber text-[11px] font-semibold">
              <ShieldCheck className="w-3 h-3 shrink-0" aria-hidden="true" />
              Woman Officer Required
            </span>
          )}
        </div>
      </article>
    );
  };

  if (compact) {
    return (
      <div className="border-t border-black/10 pt-4 space-y-3">
        <button
          type="button"
          aria-expanded={expanded}
          onClick={() => setExpanded((prev) => !prev)}
          className="w-full flex items-center justify-between gap-3 py-1 text-left group"
        >
          <span className="inline-flex items-center gap-2 min-w-0">
            <BookOpen className="w-3.5 h-3.5 text-cobalt shrink-0" aria-hidden="true" />
            <span className="text-xs font-semibold text-ink group-hover:text-cobalt transition-colors truncate">
              Applicable Legal Provisions (BNS 2023 + Legacy IPC)
            </span>
            <span className="inline-flex items-center px-1.5 py-0.5 rounded-full bg-stone border border-black/10 font-mono text-[10px] font-semibold text-muted shrink-0 tabular-nums">
              {visibleMatches.length}
            </span>
          </span>
          {expanded ? (
            <ChevronUp className="w-4 h-4 text-muted shrink-0" aria-hidden="true" />
          ) : (
            <ChevronDown className="w-4 h-4 text-muted shrink-0" aria-hidden="true" />
          )}
        </button>

        <AnimatePresence initial={false}>
          {expanded && (
            <motion.div
              initial={shouldReduceMotion ? { opacity: 0 } : { opacity: 0, y: -4 }}
              animate={shouldReduceMotion ? { opacity: 1 } : { opacity: 1, y: 0 }}
              exit={shouldReduceMotion ? { opacity: 0 } : { opacity: 0, y: -4 }}
              transition={{ duration: 0.18, ease: [0.23, 1, 0.32, 1] }}
              className="space-y-2.5"
            >
              {visibleMatches.map(renderMatchRow)}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    );
  }

  return (
    <div className="bg-surface border border-black/12 rounded-xl p-5 space-y-4 overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-black/10 pb-3">
        <div className="flex items-center gap-2 min-w-0">
          <BookOpen className="w-4 h-4 text-cobalt shrink-0" aria-hidden="true" />
          <h3 className="font-serif text-lg font-semibold text-ink leading-snug">
            Applicable Criminal &amp; Statutory Provisions
          </h3>
        </div>
        <span className="inline-flex items-center px-2.5 py-0.5 rounded-full border border-black/12 bg-paper font-mono text-[11px] font-medium text-muted shrink-0">
          BNS 2023 + Legacy IPC
        </span>
      </div>

      <div className="space-y-3">{visibleMatches.map(renderMatchRow)}</div>
    </div>
  );
}
