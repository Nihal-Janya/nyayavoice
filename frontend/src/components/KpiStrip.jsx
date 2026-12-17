import React from 'react';
import { AlertTriangle, CheckCircle2, FileText, Globe2 } from 'lucide-react';
import { LANGUAGE_MAP, STATUS_META } from '../utils/statutes';
import RollingNumber from './motion/RollingNumber';

export default function KpiStrip({ complaints = [], loading = false }) {
  const totalCases = complaints.length;

  const activeWithinSla = complaints.filter(
    (c) => STATUS_META[c.status]?.category === 'active'
  ).length;

  const escalatedBreached = complaints.filter(
    (c) => STATUS_META[c.status]?.category === 'breached'
  ).length;

  const uniqueLanguages = Array.from(
    new Set(complaints.map((c) => c.detected_language).filter(Boolean))
  );

  return (
    <section
      aria-label="Authority case metrics"
      className="grid grid-cols-2 lg:grid-cols-4 gap-3"
    >
      <div className="bg-surface border border-black/12 rounded-xl px-4 py-3.5">
        <div className="flex items-center justify-between text-xs font-medium text-muted">
          <span>Total Cases</span>
          <FileText className="w-3.5 h-3.5 text-cobalt" aria-hidden="true" />
        </div>
        <div className="mt-1.5 flex items-baseline justify-between">
          <span className="font-serif text-2xl font-semibold text-ink tabular-nums">
            {loading && totalCases === 0 ? '—' : <RollingNumber value={totalCases} />}
          </span>
          <span className="text-[11px] text-muted">All tracks</span>
        </div>
      </div>

      <div className="bg-surface border border-black/12 rounded-xl px-4 py-3.5">
        <div className="flex items-center justify-between text-xs font-medium text-muted">
          <span>Active Within SLA</span>
          <CheckCircle2 className="w-3.5 h-3.5 text-statute-emerald" aria-hidden="true" />
        </div>
        <div className="mt-1.5 flex items-baseline justify-between">
          <span className="font-serif text-2xl font-semibold text-statute-emerald tabular-nums">
            {loading && totalCases === 0 ? '—' : <RollingNumber value={activeWithinSla} />}
          </span>
          <span className="text-[11px] text-muted">On schedule</span>
        </div>
      </div>

      <div className="bg-surface border border-black/12 rounded-xl px-4 py-3.5">
        <div className="flex items-center justify-between text-xs font-medium text-muted">
          <span>Escalated / Breached</span>
          <AlertTriangle
            className={`w-3.5 h-3.5 ${escalatedBreached > 0 ? 'text-statute-crimson' : 'text-muted'}`}
            aria-hidden="true"
          />
        </div>
        <div className="mt-1.5 flex items-baseline justify-between">
          <span
            className={`font-serif text-2xl font-semibold tabular-nums ${
              escalatedBreached > 0 ? 'text-statute-crimson' : 'text-ink'
            }`}
          >
            {loading && totalCases === 0 ? '—' : <RollingNumber value={escalatedBreached} />}
          </span>
          <span className="text-[11px] text-muted">Needs action</span>
        </div>
      </div>

      <div className="bg-surface border border-black/12 rounded-xl px-4 py-3.5">
        <div className="flex items-center justify-between text-xs font-medium text-muted">
          <span>Languages Processed</span>
          <Globe2 className="w-3.5 h-3.5 text-cobalt" aria-hidden="true" />
        </div>
        <div className="mt-1.5 flex items-baseline justify-between gap-2">
          <span className="font-serif text-2xl font-semibold text-ink tabular-nums">
            {loading && totalCases === 0 ? '—' : <RollingNumber value={uniqueLanguages.length} />}
          </span>
          <div className="flex flex-wrap justify-end gap-1">
            {uniqueLanguages.map((code) => (
              <span
                key={code}
                title={LANGUAGE_MAP[code]?.label || code}
                className="px-1.5 py-0.5 text-[10px] font-mono font-medium rounded bg-stone border border-black/10 text-ink"
              >
                {(LANGUAGE_MAP[code]?.short || code).toUpperCase()}
              </span>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
