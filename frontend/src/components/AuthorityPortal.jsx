import React, { useMemo, useState } from 'react';
import {
  AlertOctagon,
  CheckCircle2,
  ChevronDown,
  Clock,
  Download,
  FileSignature,
  FileText,
  Gavel,
  History,
  KeyRound,
  Languages,
  Lock,
  RefreshCw,
  ShieldAlert,
  Unlock,
  Workflow,
} from 'lucide-react';
import { toast } from 'sonner';
import {
  clearAuthoritySessionPasscode,
  setAuthoritySessionPasscode,
  transitionComplaint,
} from '../api/client';
import {
  buildEscalationDossier,
  computeSlaCountdown,
  formatActionLabel,
  formatActorLabel,
  formatReadableDate,
  formatTranslationProviderLabel,
  formatUtcTimestamp,
  getBreachNotice,
  highlightRedactions,
  STATUS_META,
  TRACK_META,
} from '../utils/statutes';
import BsaSealCard from './BsaSealCard';
import KpiStrip from './KpiStrip';
import StatuteMatchesCard from './StatuteMatchesCard';
import OriginMenu from './motion/OriginMenu';
import PillTabs from './motion/PillTabs';
import RollingNumber from './motion/RollingNumber';
import SearchExpand from './motion/SearchExpand';
import SkeletonHandoff, { SkeletonBlock } from './motion/SkeletonHandoff';
import { LanguagePill, StatusBadge, TrackBadge } from './StatusBadge';

export default function AuthorityPortal({
  unlocked = false,
  demoMode = false,
  onUnlock,
  onLock,
  complaints = [],
  selectedId,
  detail,
  loadingList,
  loadingDetail,
  apiError,
  onSelectComplaint,
  onRefresh,
  onOpenSignModal,
}) {
  const [passcodeInput, setPasscodeInput] = useState('');
  const [passcodeError, setPasscodeError] = useState('');

  const [searchQuery, setSearchQuery] = useState('');
  const [trackFilter, setTrackFilter] = useState('');
  const [transcriptTab, setTranscriptTab] = useState('masked');
  const [busyAction, setBusyAction] = useState(false);

  const filtered = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return complaints.filter((c) => {
      if (trackFilter && c.statutory_track !== trackFilter) return false;
      if (q) {
        const hay = `${c.id} ${c.masked_text} ${c.statutory_track} ${c.status} ${c.detected_language}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [complaints, trackFilter, searchQuery]);

  const handlePasscodeSubmit = (e) => {
    e.preventDefault();
    setPasscodeError('');
    const cleanPasscode = passcodeInput.trim();
    if (cleanPasscode === 'auth@3241') {
      setAuthoritySessionPasscode(cleanPasscode);
      setPasscodeInput('');
      onUnlock?.();
      toast.success('Authority Portal unlocked');
    } else {
      setPasscodeError('Incorrect officer passcode. Please verify and try again.');
    }
  };

  if (!unlocked) {
    return (
      <div className="max-w-md mx-auto py-16 px-4">
        <div className="bg-surface border border-black/15 rounded-2xl p-6 sm:p-8 shadow-sm space-y-5">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-cobalt-soft text-cobalt flex items-center justify-center shrink-0">
              <KeyRound className="w-5 h-5" aria-hidden="true" />
            </div>
            <div>
              <h1 className="font-serif text-2xl font-medium text-ink">
                Authority Access Gate
              </h1>
              <p className="text-xs text-muted">
                Officer verification is required to inspect confidential case records.
              </p>
            </div>
          </div>

          <form onSubmit={handlePasscodeSubmit} className="space-y-4">
            <div>
              <label
                htmlFor="officer-passcode"
                className="block text-xs font-medium text-ink mb-1.5"
              >
                Officer Passcode
              </label>
              <input
                id="officer-passcode"
                type="password"
                inputMode="numeric"
                autoComplete="off"
                value={passcodeInput}
                onChange={(e) => setPasscodeInput(e.target.value)}
                placeholder="Enter passcode…"
                className="w-full h-11 px-3.5 rounded-lg border border-black/20 bg-paper font-mono text-sm text-ink focus:border-cobalt focus:outline-none"
              />
            </div>

            {demoMode && (
              <div className="rounded-lg border border-cobalt/25 bg-cobalt-soft/50 px-3 py-2 text-xs text-cobalt font-medium">
                Demo Officer Passcode: <span className="font-mono font-semibold">1234</span>
              </div>
            )}

            {passcodeError && (
              <div
                role="alert"
                className="rounded-lg border border-red-300 bg-red-50 px-3 py-2 text-xs text-statute-crimson"
              >
                {passcodeError}
              </div>
            )}

            <button
              type="submit"
              className="nv-btn w-full h-11 rounded-lg bg-cobalt text-white text-sm font-semibold hover:bg-cobalt-hover inline-flex items-center justify-center gap-2"
            >
              <Unlock className="w-4 h-4" aria-hidden="true" />
              Unlock Authority Portal
            </button>
          </form>
        </div>
      </div>
    );
  }

  const summary = detail?.complaint || complaints.find((c) => c.id === selectedId) || null;
  const breachNotice = getBreachNotice(summary);
  const slaCountdown = computeSlaCountdown(summary);
  const trackMeta = summary ? TRACK_META[summary.statutory_track] : null;
  const workflowEventId = detail?.workflow_event_id ?? summary?.workflow_event_id ?? null;
  const translationProvider =
    detail?.translation_provider ?? summary?.translation_provider ?? null;
  const translationProviderLabel = formatTranslationProviderLabel(translationProvider);
  const matchedStatutes = detail?.matched_statutes || summary?.matched_statutes || [];
  const isTerminal =
    summary?.status === 'RESOLVED' || summary?.status === 'SIGNATURE_EXPIRED';

  const runAction = async (config, closeMenu) => {
    if (!summary) return;
    closeMenu?.();
    setBusyAction(true);
    try {
      const res = await transitionComplaint(summary.id, config);
      toast.success(`${res.id} updated to ${res.status}`);
      await onRefresh(summary.id);
    } catch (err) {
      toast.error(err.message || 'Officer action could not be completed');
    } finally {
      setBusyAction(false);
    }
  };

  const handleDownloadDossier = (format) => {
    if (!summary || !detail) return;
    const content = buildEscalationDossier(summary, detail, format);
    const mime = format === 'md' ? 'text/markdown;charset=utf-8' : 'text/plain;charset=utf-8';
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${summary.id}_escalation_dossier.${format}`;
    a.click();
    URL.revokeObjectURL(url);
    toast.success(`Escalation dossier downloaded (.${format})`);
  };

  const redactedParts = highlightRedactions(summary?.masked_text || '');

  const detailSkeleton = (
    <div className="space-y-4">
      <div className="bg-surface border border-black/12 rounded-xl p-5 space-y-4">
        <div className="flex justify-between items-start border-b border-black/10 pb-4">
          <div className="space-y-2">
            <SkeletonBlock className="h-5 w-48" />
            <SkeletonBlock className="h-3.5 w-64" />
          </div>
          <SkeletonBlock className="h-9 w-32 rounded-lg" />
        </div>
        <SkeletonBlock className="h-16 w-full rounded-lg" />
      </div>
      <div className="bg-surface border border-black/12 rounded-xl p-5 space-y-3">
        <SkeletonBlock className="h-5 w-40" />
        <SkeletonBlock className="h-24 w-full rounded-lg" />
      </div>
    </div>
  );

  return (
    <div className="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-5 pb-24">
      <div className="flex items-center justify-between gap-3">
        <h1 className="font-serif text-2xl font-medium text-ink">
          Authority Operations
        </h1>
        <button
          type="button"
          onClick={() => {
            clearAuthoritySessionPasscode();
            onLock?.();
            toast.info('Authority Portal locked');
          }}
          className="nv-btn h-9 px-3 rounded-lg border border-black/15 bg-surface text-xs font-medium text-ink hover:bg-stone inline-flex items-center gap-1.5"
        >
          <Lock className="w-3.5 h-3.5 text-muted" aria-hidden="true" />
          Lock
        </button>
      </div>

      {/* Compact 4-Metric KPI Strip with RollingNumber (ONLY on Authority View) */}
      <KpiStrip complaints={complaints} loading={loadingList} />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* LEFT INBOX PANEL */}
        <aside className="lg:col-span-5 xl:col-span-4 bg-surface border border-black/12 rounded-xl overflow-hidden flex flex-col">
          <div className="p-3.5 border-b border-black/10 space-y-3 bg-paper/60">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-xs font-semibold uppercase tracking-wide text-muted">
                Inbox (<RollingNumber value={filtered.length} />)
              </h2>
              <div className="flex items-center gap-1.5">
                <SearchExpand
                  value={searchQuery}
                  onChange={setSearchQuery}
                  onSubmit={() => {}}
                  placeholder="Filter ID or text…"
                  ariaLabel="Filter complaint inbox"
                  expandedWidth={190}
                />
                <button
                  type="button"
                  onClick={() => onRefresh(selectedId)}
                  disabled={loadingList}
                  aria-label="Refresh complaint inbox"
                  className="h-9 w-9 rounded-lg border border-black/15 bg-surface text-ink hover:bg-stone inline-flex items-center justify-center"
                >
                  <RefreshCw
                    className={`w-3.5 h-3.5 text-cobalt ${loadingList ? 'animate-spin' : ''}`}
                    aria-hidden="true"
                  />
                </button>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <label htmlFor="authority-track-filter" className="sr-only">
                Filter by protection track
              </label>
              <select
                id="authority-track-filter"
                value={trackFilter}
                onChange={(e) => setTrackFilter(e.target.value)}
                className="w-full h-9 px-2.5 rounded-lg border border-black/15 bg-surface text-xs text-ink focus:border-cobalt focus:outline-none"
              >
                <option value="">All Statutory Tracks</option>
                <option value="BNSS_EFIR">BNSS Zero FIR</option>
                <option value="POSH">POSH Act 2013</option>
                <option value="RAGGING">UGC Anti-Ragging</option>
              </select>
            </div>
          </div>

          <div className="divide-y divide-black/8 max-h-[680px] overflow-y-auto overflow-x-hidden">
            {loadingList && complaints.length === 0 ? (
              <div className="p-4 space-y-3">
                <SkeletonBlock className="h-16 w-full rounded-lg" />
                <SkeletonBlock className="h-16 w-full rounded-lg" />
                <SkeletonBlock className="h-16 w-full rounded-lg" />
              </div>
            ) : filtered.length === 0 ? (
              <div className="p-8 text-center text-xs text-muted">
                {apiError ? 'Cases unavailable while offline.' : 'No complaints match your filter.'}
              </div>
            ) : (
              filtered.map((c) => {
                const isSelected = c.id === summary?.id;
                const cSla = computeSlaCountdown(c);
                const dotClass = cSla.breached
                  ? 'bg-statute-crimson'
                  : STATUS_META[c.status]?.dotClass || 'bg-cobalt';

                return (
                  <button
                    key={c.id}
                    type="button"
                    onClick={() => onSelectComplaint(c.id)}
                    className={`w-full text-left px-4 py-3.5 transition-colors flex flex-col gap-1.5 overflow-hidden ${
                      isSelected
                        ? 'bg-cobalt-soft/60 border-l-2 border-l-cobalt'
                        : 'hover:bg-paper'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 min-w-0">
                      <div className="flex items-center gap-2 min-w-0">
                        <span
                          className={`w-2 h-2 rounded-full shrink-0 ${dotClass}`}
                          title={cSla.label}
                        />
                        <span translate="no" className="font-mono text-xs font-semibold text-ink truncate">
                          {c.id}
                        </span>
                        <LanguagePill code={c.detected_language} />
                      </div>
                      <span
                        className={`font-mono text-[11px] font-medium shrink-0 tabular-nums ${
                          cSla.breached ? 'text-statute-crimson' : 'text-muted'
                        }`}
                      >
                        {cSla.label}
                      </span>
                    </div>

                    <p className="text-xs text-ink/90 line-clamp-2 leading-relaxed break-words [overflow-wrap:anywhere]">
                      {c.masked_text}
                    </p>

                    <div className="flex items-center justify-between gap-2 pt-0.5">
                      <span className="text-[11px] font-medium text-muted">
                        {TRACK_META[c.statutory_track]?.shortLabel || c.statutory_track}
                      </span>
                      <span className="text-[11px] text-muted">
                        {STATUS_META[c.status]?.label || c.status}
                      </span>
                    </div>
                  </button>
                );
              })
            )}
          </div>
        </aside>

        {/* RIGHT DETAIL PANE */}
        <section className="lg:col-span-7 xl:col-span-8 min-w-0">
          {!summary && !loadingList ? (
            <div className="bg-surface border border-black/12 rounded-xl p-10 text-center space-y-2">
              <FileText className="w-6 h-6 mx-auto text-muted" aria-hidden="true" />
              <h3 className="font-serif text-xl font-medium text-ink">
                {apiError
                  ? 'Unable to connect to the case registry'
                  : 'No complaints selected'}
              </h3>
              <p className="text-xs text-muted max-w-md mx-auto break-words">
                {apiError
                  ? apiError
                  : 'Submit a voice report or select an entry from the inbox to inspect its masked transcript, SLA deadline, and audit timeline.'}
              </p>
            </div>
          ) : (
            <SkeletonHandoff
              loading={(loadingList && !summary) || (loadingDetail && detail?.complaint?.id !== selectedId)}
              contentKey={summary?.id || 'empty'}
              skeleton={detailSkeleton}
            >
              {summary && (
                <div className="space-y-4">
                  {/* Statutory Breach Alert + Downloadable Escalation Dossier */}
                  {breachNotice && (
                    <div
                      role="alert"
                      className="rounded-xl border-2 border-statute-crimson/70 bg-red-50 p-4 sm:p-5 space-y-3 overflow-hidden"
                    >
                      <div className="flex items-start gap-3">
                        <div className="w-9 h-9 rounded-lg bg-statute-crimson text-white flex items-center justify-center shrink-0">
                          <AlertOctagon className="w-5 h-5" aria-hidden="true" />
                        </div>
                        <div className="space-y-1 flex-1 min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="px-2 py-0.5 rounded bg-statute-crimson text-white font-mono text-[11px] font-semibold">
                              {breachNotice.section}
                            </span>
                            <span className="text-xs font-semibold uppercase tracking-wide text-statute-crimson">
                              Escalation Triggered
                            </span>
                          </div>
                          <h3 className="font-serif text-lg font-semibold text-ink">
                            {breachNotice.title}
                          </h3>
                          <p className="text-xs text-red-950/90 leading-relaxed break-words [overflow-wrap:anywhere]">
                            {breachNotice.detail}
                          </p>
                        </div>
                      </div>
                      <div className="flex flex-wrap items-center gap-2 pl-12">
                        <button
                          type="button"
                          disabled={!detail}
                          onClick={() => handleDownloadDossier('md')}
                          className="nv-btn h-8 px-3 rounded-md bg-statute-crimson text-white text-xs font-semibold inline-flex items-center gap-1.5"
                        >
                          <Download className="w-3.5 h-3.5" aria-hidden="true" />
                          Download Escalation Dossier (.md)
                        </button>
                        <button
                          type="button"
                          disabled={!detail}
                          onClick={() => handleDownloadDossier('txt')}
                          className="nv-btn h-8 px-3 rounded-md border border-red-300 bg-surface text-xs font-medium text-statute-crimson hover:bg-red-100 inline-flex items-center gap-1.5"
                        >
                          <Download className="w-3.5 h-3.5" aria-hidden="true" />
                          Download .txt
                        </button>
                      </div>
                    </div>
                  )}

                  {/* Case Header + SLA Deadline + OriginMenu Officer Actions */}
                  <div className="bg-surface border border-black/12 rounded-xl p-5 space-y-4">
                    <div className="flex flex-wrap items-start justify-between gap-3 border-b border-black/10 pb-4">
                      <div className="space-y-1.5 min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <h2 translate="no" className="font-mono text-base font-semibold text-ink">
                            {summary.id}
                          </h2>
                          <LanguagePill code={summary.detected_language} />
                          <TrackBadge track={summary.statutory_track} />
                          <StatusBadge status={summary.status} />
                        </div>
                        <p className="text-xs text-muted">
                          {trackMeta?.fullStatute} · Filed {formatReadableDate(summary.created_at)}
                        </p>
                        <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
                          <span
                            title={
                              workflowEventId
                                ? `Durable SLA Event ID: ${workflowEventId}`
                                : 'Using local simulated SLA clock'
                            }
                            className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full border text-[11px] font-medium ${
                              workflowEventId
                                ? 'border-emerald-300/80 bg-emerald-50 text-statute-emerald'
                                : 'border-black/12 bg-stone text-muted'
                            }`}
                          >
                            <Workflow className="w-3 h-3 shrink-0" aria-hidden="true" />
                            <span>
                              Durable SLA Engine:{' '}
                              <span className="font-semibold">
                                {workflowEventId ? 'Inngest Event Queued' : 'Local Time-Warp Active'}
                              </span>
                            </span>
                          </span>
                          {translationProviderLabel && (
                            <span
                              title={`Raw provider: ${translationProvider}`}
                              className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full border border-cobalt/25 bg-cobalt-soft/60 text-cobalt text-[11px] font-medium"
                            >
                              <Languages className="w-3 h-3 shrink-0" aria-hidden="true" />
                              <span>
                                Translation:{' '}
                                <span className="font-semibold">{translationProviderLabel}</span>
                              </span>
                            </span>
                          )}
                        </div>
                      </div>

                      <div className="flex flex-wrap items-center gap-2">
                        {detail && !breachNotice && (
                          <button
                            type="button"
                            onClick={() => handleDownloadDossier('md')}
                            className="nv-btn h-9 px-3 rounded-lg border border-black/15 bg-paper text-xs font-medium text-ink hover:bg-stone inline-flex items-center gap-1.5"
                          >
                            <Download className="w-3.5 h-3.5 text-cobalt" aria-hidden="true" />
                            Export Dossier
                          </button>
                        )}

                        {summary.status === 'DRAFT_UNSIGNED' &&
                          summary.statutory_track === 'BNSS_EFIR' && (
                            <button
                              type="button"
                              disabled={busyAction}
                              onClick={() => onOpenSignModal(summary)}
                              className="nv-btn h-9 px-3.5 rounded-lg bg-cobalt text-white text-xs font-semibold hover:bg-cobalt-hover inline-flex items-center gap-1.5"
                            >
                              <FileSignature className="w-3.5 h-3.5" aria-hidden="true" />
                              Sign e-FIR
                            </button>
                          )}

                        {!isTerminal && summary.status !== 'DRAFT_UNSIGNED' && (
                          <OriginMenu
                            origin="top right"
                            align="right"
                            widthClass="w-60"
                            trigger={({ open, toggle }) => (
                              <button
                                type="button"
                                aria-haspopup="menu"
                                aria-expanded={open}
                                disabled={busyAction}
                                onClick={toggle}
                                className="nv-btn h-9 px-3.5 rounded-lg bg-cobalt text-white text-xs font-semibold hover:bg-cobalt-hover disabled:opacity-60 inline-flex items-center gap-1.5"
                              >
                                <span>{busyAction ? 'Updating…' : 'Officer Actions'}</span>
                                <ChevronDown className="w-3.5 h-3.5" aria-hidden="true" />
                              </button>
                            )}
                          >
                            {({ close }) => (
                              <div className="space-y-0.5 text-xs">
                                <button
                                  type="button"
                                  role="menuitem"
                                  onClick={() =>
                                    runAction(
                                      {
                                        targetStatus: summary.status,
                                        actor: 'authority_officer',
                                        reason: 'Statutory complaint acknowledged by duty officer',
                                      },
                                      close
                                    )
                                  }
                                  className="w-full text-left px-3 py-2 rounded-lg hover:bg-stone text-ink font-medium flex items-center gap-2"
                                >
                                  <CheckCircle2 className="w-3.5 h-3.5 text-cobalt" aria-hidden="true" />
                                  Acknowledge Receipt
                                </button>

                                {summary.statutory_track === 'BNSS_EFIR' &&
                                  summary.status === 'REGISTERED' && (
                                    <button
                                      type="button"
                                      role="menuitem"
                                      onClick={() =>
                                        runAction(
                                          {
                                            targetStatus: 'PRELIM_ENQUIRY_14D',
                                            actor: 'dsp_authority',
                                            reason:
                                              'BNSS Sec. 173(3): 14-day DSP-approved preliminary enquiry initiated',
                                            dspApproved: true,
                                          },
                                          close
                                        )
                                      }
                                      className="w-full text-left px-3 py-2 rounded-lg hover:bg-stone text-ink font-medium flex items-center gap-2"
                                    >
                                      <Gavel className="w-3.5 h-3.5 text-cobalt" aria-hidden="true" />
                                      14-Day DSP Enquiry
                                    </button>
                                  )}

                                {summary.statutory_track === 'RAGGING' &&
                                  summary.status === 'REGISTERED' && (
                                    <button
                                      type="button"
                                      role="menuitem"
                                      onClick={() =>
                                        runAction(
                                          {
                                            targetStatus: 'RESOLVED',
                                            actor: 'head_of_institution',
                                            reason:
                                              'UGC Reg. 6.3 & 7: Mandatory Police FIR filed within 24h SLA',
                                          },
                                          close
                                        )
                                      }
                                      className="w-full text-left px-3 py-2 rounded-lg hover:bg-stone text-statute-emerald font-medium flex items-center gap-2"
                                    >
                                      <ShieldAlert className="w-3.5 h-3.5" aria-hidden="true" />
                                      File Police FIR (UGC 24h)
                                    </button>
                                  )}

                                <div className="border-t border-black/8 my-1" />

                                <button
                                  type="button"
                                  role="menuitem"
                                  onClick={() =>
                                    runAction(
                                      {
                                        targetStatus: 'RESOLVED',
                                        actor: 'statutory_authority',
                                        reason: 'Statutory proceedings completed and case resolved',
                                      },
                                      close
                                    )
                                  }
                                  className="w-full text-left px-3 py-2 rounded-lg hover:bg-stone text-ink font-medium flex items-center gap-2"
                                >
                                  <CheckCircle2 className="w-3.5 h-3.5 text-statute-emerald" aria-hidden="true" />
                                  Mark Resolved
                                </button>
                              </div>
                            )}
                          </OriginMenu>
                        )}
                      </div>
                    </div>

                    {/* SLA Deadline Progress Bar (GPU scaleX) */}
                    <div className="rounded-lg border border-black/10 bg-paper p-3.5 space-y-2">
                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                        <span className="font-medium text-ink inline-flex items-center gap-1.5">
                          <Clock className="w-3.5 h-3.5 text-cobalt" aria-hidden="true" />
                          Statutory Deadline:{' '}
                          <span className="font-mono text-muted tabular-nums">
                            {formatUtcTimestamp(
                              summary.status === 'DRAFT_UNSIGNED'
                                ? summary.signature_deadline_at
                                : summary.sla_deadline_at
                            )}
                          </span>
                        </span>
                        <div className="flex items-center gap-3">
                          {summary.simulated_hours_elapsed > 0 && (
                            <span className="font-mono text-xs font-semibold text-cobalt tabular-nums">
                              Sim +
                              <RollingNumber
                                value={Math.round(summary.simulated_hours_elapsed)}
                              />
                              h
                            </span>
                          )}
                          <span
                            className={`font-mono font-semibold tabular-nums ${
                              slaCountdown.breached ? 'text-statute-crimson' : 'text-statute-emerald'
                            }`}
                          >
                            {slaCountdown.label}
                          </span>
                        </div>
                      </div>
                      <div className="w-full h-1.5 rounded-full bg-black/10 overflow-hidden">
                        <div
                          className={`h-full w-full transition-transform duration-300 ease-out ${
                            slaCountdown.breached
                              ? 'bg-statute-crimson'
                              : summary.status === 'RESOLVED'
                              ? 'bg-statute-slate'
                              : 'bg-cobalt'
                          }`}
                          style={{
                            transform: `scaleX(${slaCountdown.ratio})`,
                            transformOrigin: 'left center',
                          }}
                        />
                      </div>
                    </div>
                  </div>

                  {/* Statement & Privacy Redaction */}
                  <div className="bg-surface border border-black/12 rounded-xl p-5 space-y-4 overflow-hidden">
                    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-black/10 pb-3">
                      <h3 className="font-serif text-lg font-semibold text-ink">
                        Statement &amp; Privacy Redaction
                      </h3>
                      <PillTabs
                        layoutGroupId="authority-transcript-tabs"
                        size="sm"
                        ariaLabel="Transcript version"
                        activeId={transcriptTab}
                        onChange={setTranscriptTab}
                        tabs={[
                          { id: 'masked', label: 'Masked View' },
                          { id: 'english', label: 'English' },
                          { id: 'native', label: 'Native' },
                        ]}
                      />
                    </div>

                    <div className="rounded-lg border border-black/10 bg-paper p-4 text-sm text-ink leading-relaxed break-words [overflow-wrap:anywhere] overflow-hidden">
                      {transcriptTab === 'masked' &&
                        redactedParts.map((part, idx) =>
                          part.redacted ? (
                            <span
                              key={idx}
                              className="inline-block mx-0.5 px-1.5 py-0.5 rounded bg-amber-100 border border-amber-300 font-mono text-xs font-semibold text-statute-amber"
                            >
                              {part.text}
                            </span>
                          ) : (
                            <span key={idx}>{part.text}</span>
                          )
                        )}
                      {transcriptTab === 'english' &&
                        (detail?.translated_text || summary.masked_text || '—')}
                      {transcriptTab === 'native' &&
                        (detail?.raw_transcript || summary.masked_text || '—')}
                    </div>

                    {detail?.matched_sections?.length > 0 && (
                      <div className="flex flex-wrap gap-1.5 pt-1">
                        {detail.matched_sections.map((sec) => (
                          <span
                            key={sec}
                            className="px-2.5 py-1 rounded-md border border-black/12 bg-paper text-xs text-ink"
                          >
                            {sec}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>

                  {/* Applicable Criminal & Statutory Provisions (BNS 2023 + Legacy IPC) */}
                  <StatuteMatchesCard matches={matchedStatutes} />

                  {/* BSA Evidence Seal */}
                  <BsaSealCard
                    complaintId={summary.id}
                    sha256={summary.audio_sha256}
                    certificate={detail?.bsa_certificate}
                  />

                  {/* Vertical Audit Trail Timeline */}
                  <div className="bg-surface border border-black/12 rounded-xl p-5 space-y-4 overflow-hidden">
                    <div className="flex items-center justify-between border-b border-black/10 pb-3">
                      <div className="flex items-center gap-2">
                        <History className="w-4 h-4 text-cobalt" aria-hidden="true" />
                        <h3 className="font-serif text-lg font-semibold text-ink">
                          Audit Timeline
                        </h3>
                      </div>
                      <span className="text-xs text-muted tabular-nums">
                        {detail?.audit_logs?.length || 0} recorded events
                      </span>
                    </div>

                    {!detail?.audit_logs || detail.audit_logs.length === 0 ? (
                      <p className="text-xs text-muted">No audit events recorded yet.</p>
                    ) : (
                      <ol className="relative border-l border-black/15 ml-2.5 space-y-4 pl-5">
                        {detail.audit_logs.map((entry) => {
                          const isEscalation =
                            entry.to_status === 'ESCALATED_L2' ||
                            entry.to_status === 'ESCALATED_SP' ||
                            entry.to_status === 'SIGNATURE_EXPIRED';
                          return (
                            <li key={entry.id} className="relative">
                              <span
                                className={`absolute -left-[25px] top-1.5 w-2.5 h-2.5 rounded-full border-2 border-surface ${
                                  isEscalation
                                    ? 'bg-statute-crimson'
                                    : entry.to_status === 'REGISTERED' ||
                                      entry.to_status === 'RESOLVED'
                                    ? 'bg-statute-emerald'
                                    : 'bg-cobalt'
                                }`}
                              />
                              <div className="rounded-lg border border-black/10 bg-paper px-3.5 py-2.5 space-y-1">
                                <div className="flex flex-wrap items-center justify-between gap-2">
                                  <span className="text-xs font-semibold text-ink">
                                    {formatActionLabel(entry.action)}
                                  </span>
                                  <span className="font-mono text-[11px] text-muted tabular-nums">
                                    {formatUtcTimestamp(entry.timestamp)}
                                  </span>
                                </div>

                                <div className="flex flex-wrap items-center gap-2 text-[11px] text-muted">
                                  <span>{formatActorLabel(entry.actor)}</span>
                                  {(entry.from_status || entry.to_status) && (
                                    <span className="font-mono inline-flex items-center gap-1">
                                      <span>{entry.from_status || 'NEW'}</span>
                                      <span>→</span>
                                      <span
                                        className={`font-semibold ${
                                          isEscalation ? 'text-statute-crimson' : 'text-cobalt'
                                        }`}
                                      >
                                        {entry.to_status}
                                      </span>
                                    </span>
                                  )}
                                </div>

                                {entry.details?.reason && (
                                  <p className="text-xs text-ink/80 pt-0.5 break-words [overflow-wrap:anywhere]">
                                    {entry.details.reason}
                                  </p>
                                )}
                              </div>
                            </li>
                          );
                        })}
                      </ol>
                    )}
                  </div>
                </div>
              )}
            </SkeletonHandoff>
          )}
        </section>
      </div>
    </div>
  );
}
