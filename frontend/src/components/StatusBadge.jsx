import React from 'react';
import {
  getCitizenStatusLabel,
  LANGUAGE_MAP,
  STATUS_META,
  TRACK_META,
} from '../utils/statutes';

export function TrackBadge({ track, plain = false }) {
  const meta = TRACK_META[track] || {
    label: track,
    shortLabel: track,
    badgeClass: 'bg-stone text-ink border-black/15',
  };
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 text-xs font-medium rounded-full border ${meta.badgeClass}`}
    >
      {plain ? meta.label : meta.shortLabel}
    </span>
  );
}

export function StatusBadge({ status, track = '', plain = false }) {
  const meta = STATUS_META[status] || {
    label: status,
    badgeClass: 'bg-stone text-ink border-black/15',
  };
  const label = plain ? getCitizenStatusLabel(status, track) : meta.label;
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 text-xs font-medium rounded-full border ${meta.badgeClass}`}
    >
      {label}
    </span>
  );
}

export function LanguagePill({ code }) {
  const info = LANGUAGE_MAP[code];
  const short = info ? info.short : (code || 'EN').toUpperCase();
  const label = info ? `${info.label} (${info.native})` : code;
  return (
    <span
      title={label}
      translate="no"
      className="inline-flex items-center px-2 py-0.5 text-[11px] font-mono font-medium rounded border border-black/15 bg-stone text-ink"
    >
      {short}
    </span>
  );
}
