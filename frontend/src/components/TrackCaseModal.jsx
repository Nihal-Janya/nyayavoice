import React, { useEffect, useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import { AlertTriangle, Check, Loader2, Search, Trash2, X } from 'lucide-react';
import { fetchPublicCaseStatus } from '../api/client';
import {
  clearSavedDeviceCases,
  formatReadableDate,
  getCitizenCaseSteps,
  getSavedDeviceCases,
} from '../utils/statutes';
import { StatusBadge, TrackBadge } from './StatusBadge';

export default function TrackCaseModal({
  isOpen,
  initialCaseId = '',
  onClose,
}) {
  const shouldReduceMotion = useReducedMotion();
  const [queryId, setQueryId] = useState(initialCaseId);
  const [savedCases, setSavedCases] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [publicStatus, setPublicStatus] = useState(null);

  useEffect(() => {
    if (!isOpen) return;
    setError('');
    setSavedCases(getSavedDeviceCases());
    if (initialCaseId) {
      setQueryId(initialCaseId);
      lookupCase(initialCaseId);
    } else {
      setPublicStatus(null);
      setQueryId('');
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isOpen, initialCaseId]);

  useEffect(() => {
    if (!isOpen) return;
    const onKeyDown = (e) => {
      if (e.key === 'Escape') onClose?.();
    };
    document.addEventListener('keydown', onKeyDown);
    return () => document.removeEventListener('keydown', onKeyDown);
  }, [isOpen, onClose]);

  const lookupCase = async (idToFind) => {
    const clean = (idToFind || '').trim();
    if (!clean) {
      setError('Enter your Case Reference ID to check its progress.');
      return;
    }
    setLoading(true);
    setError('');
    try {
      const statusData = await fetchPublicCaseStatus(clean);
      setPublicStatus(statusData);
    } catch (err) {
      setPublicStatus(null);
      setError(err.message || `No case found matching “${clean}”.`);
    } finally {
      setLoading(false);
    }
  };

  const handleClearSaved = () => {
    clearSavedDeviceCases();
    setSavedCases([]);
  };

  const summary = publicStatus;
  const progress = summary ? getCitizenCaseSteps(summary.status) : null;
  const relevantDeadline = summary
    ? summary.status === 'DRAFT_UNSIGNED'
      ? summary.signature_deadline_at
      : summary.status === 'RESOLVED' || summary.status === 'SIGNATURE_EXPIRED'
      ? null
      : summary.sla_deadline_at
    : null;

  return (
    <AnimatePresence>
      {isOpen && (
        <motion.div
          role="dialog"
          aria-modal="true"
          aria-labelledby="track-case-title"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.2, ease: [0.23, 1, 0.32, 1] }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 px-4 py-6 nv-overscroll-contain"
        >
          <motion.div
            style={{ transformOrigin: 'center' }}
            initial={shouldReduceMotion ? { opacity: 0 } : { opacity: 0, scale: 0.96 }}
            animate={shouldReduceMotion ? { opacity: 1 } : { opacity: 1, scale: 1 }}
            exit={
              shouldReduceMotion
                ? { opacity: 0 }
                : { opacity: 0, scale: 0.96, transition: { duration: 0.16 } }
            }
            transition={{ duration: 0.22, ease: [0.23, 1, 0.32, 1] }}
            className="bg-surface border border-black/20 rounded-2xl max-w-xl w-full p-6 shadow-xl space-y-5 max-h-[90vh] overflow-y-auto overflow-x-hidden nv-overscroll-contain"
          >
            <div className="flex items-start justify-between gap-4 border-b border-black/10 pb-4">
              <div className="min-w-0">
                <h2 id="track-case-title" className="font-serif text-xl font-semibold text-ink">
                  Track My Case
                </h2>
                <p className="text-xs text-muted mt-0.5">
                  Enter the Case Reference ID from your submission receipt.
                </p>
              </div>
              <button
                type="button"
                onClick={onClose}
                aria-label="Close tracker"
                className="p-1.5 rounded-md text-muted hover:text-ink hover:bg-stone shrink-0"
              >
                <X className="w-4 h-4" aria-hidden="true" />
              </button>
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                lookupCase(queryId);
              }}
              className="flex gap-2"
            >
              <input
                type="text"
                value={queryId}
                onChange={(e) => setQueryId(e.target.value)}
                placeholder="Enter your Case Reference ID…"
                aria-label="Case Reference ID"
                spellCheck={false}
                autoComplete="off"
                className="flex-1 min-w-0 h-11 px-3.5 rounded-lg border border-black/20 bg-paper font-mono text-sm text-ink focus:border-cobalt focus:outline-none"
              />
              <button
                type="submit"
                disabled={loading}
                className="nv-btn h-11 px-4 rounded-lg bg-cobalt text-white text-xs font-semibold hover:bg-cobalt-hover disabled:opacity-60 inline-flex items-center gap-1.5 shrink-0"
              >
                {loading ? (
                  <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
                ) : (
                  <Search className="w-4 h-4" aria-hidden="true" />
                )}
                Check
              </button>
            </form>

            {/* Strictly private browser-local saved IDs only */}
            <div className="space-y-1.5">
              <div className="flex items-center justify-between gap-2">
                <span className="block text-[11px] font-medium text-muted">
                  Saved on this device
                </span>
                {savedCases.length > 0 && (
                  <button
                    type="button"
                    onClick={handleClearSaved}
                    className="inline-flex items-center gap-1 text-[11px] text-muted hover:text-statute-crimson transition-colors"
                  >
                    <Trash2 className="w-3 h-3" aria-hidden="true" />
                    Clear history
                  </button>
                )}
              </div>

              {savedCases.length === 0 ? (
                <p className="text-xs text-muted bg-paper border border-black/10 rounded-lg px-3 py-2">
                  Reports submitted from this browser will appear here for quick lookup.
                </p>
              ) : (
                <div className="flex flex-wrap gap-1.5">
                  {savedCases.map((c) => (
                    <button
                      key={c.id}
                      type="button"
                      onClick={() => {
                        setQueryId(c.id);
                        lookupCase(c.id);
                      }}
                      className={`px-2.5 py-1 rounded-md border text-[11px] font-mono transition-colors ${
                        summary?.id === c.id
                          ? 'border-cobalt bg-cobalt-soft text-cobalt font-semibold'
                          : 'border-black/12 bg-paper text-ink hover:bg-stone'
                      }`}
                    >
                      {c.id}
                    </button>
                  ))}
                </div>
              )}
            </div>

            {error && (
              <div
                role="alert"
                className="rounded-lg border border-red-300 bg-red-50 px-3.5 py-2.5 text-xs text-statute-crimson break-words [overflow-wrap:anywhere] overflow-hidden"
              >
                {error}
              </div>
            )}

            {summary && progress && (
              <div className="rounded-xl border border-black/12 bg-paper p-5 space-y-4 overflow-hidden">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="space-y-0.5 min-w-0">
                    <span translate="no" className="font-mono text-sm font-semibold text-ink break-words">
                      {summary.id}
                    </span>
                    <p className="text-[11px] text-muted">
                      Submitted {formatReadableDate(summary.created_at)}
                      {relevantDeadline && (
                        <>
                          {' '}·{' '}
                          {summary.status === 'DRAFT_UNSIGNED'
                            ? `Sign by ${formatReadableDate(relevantDeadline)}`
                            : `Target deadline ${formatReadableDate(relevantDeadline)}`}
                        </>
                      )}
                      {Number(summary.simulated_hours_elapsed) > 0 && (
                        <> · Elapsed {Math.round(Number(summary.simulated_hours_elapsed))}h</>
                      )}
                    </p>
                  </div>
                  <TrackBadge track={summary.statutory_track} plain />
                </div>

                <div>
                  <StatusBadge
                    status={summary.status}
                    track={summary.statutory_track}
                    plain
                  />
                </div>

                <ol className="grid grid-cols-5 gap-1.5 pt-2">
                  {progress.steps.map((step, idx) => {
                    const isCompleted = idx < progress.activeIndex;
                    const isCurrent = idx === progress.activeIndex;
                    const isAlertStep = isCurrent && progress.isAlert;

                    return (
                      <li key={step.key} className="flex flex-col items-center text-center gap-1.5 min-w-0">
                        <div
                          className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-semibold border ${
                            isAlertStep
                              ? 'bg-statute-crimson text-white border-statute-crimson'
                              : isCompleted
                              ? 'bg-statute-emerald text-white border-statute-emerald'
                              : isCurrent
                              ? 'bg-cobalt text-white border-cobalt'
                              : 'bg-surface text-muted border-black/15'
                          }`}
                        >
                          {isAlertStep ? (
                            <AlertTriangle className="w-3.5 h-3.5" aria-hidden="true" />
                          ) : isCompleted ? (
                            <Check className="w-3.5 h-3.5" aria-hidden="true" />
                          ) : (
                            idx + 1
                          )}
                        </div>
                        <span
                          className={`text-[11px] leading-tight break-words ${
                            isAlertStep
                              ? 'font-semibold text-statute-crimson'
                              : isCurrent
                              ? 'font-semibold text-ink'
                              : 'text-muted'
                          }`}
                        >
                          {step.label}
                        </span>
                      </li>
                    );
                  })}
                </ol>

                <p
                  className={`text-xs rounded-lg px-3.5 py-2.5 leading-relaxed border break-words [overflow-wrap:anywhere] overflow-hidden ${
                    progress.isAlert
                      ? 'bg-red-50 border-red-300 text-statute-crimson font-medium'
                      : 'bg-surface border-black/10 text-ink'
                  }`}
                >
                  {progress.note}
                </p>
              </div>
            )}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
