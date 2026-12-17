import React, { useEffect, useState } from 'react';
import { motion, useReducedMotion } from 'motion/react';
import {
  AlertTriangle,
  ChevronUp,
  FastForward,
  Loader2,
  Play,
  SlidersHorizontal,
  Volume2,
  X,
} from 'lucide-react';
import { toast } from 'sonner';
import {
  createComplaint,
  fetchSampleManifest,
  tickSla,
  transitionComplaint,
} from '../api/client';
import HoldToConfirmButton from './motion/HoldToConfirmButton';
import OriginMenu from './motion/OriginMenu';
import RollingNumber from './motion/RollingNumber';
import { LanguagePill } from './StatusBadge';

const TIMEWARP_PRESETS = [
  { id: 'now', label: 'Check Now', targetHours: 0 },
  { id: 'ugc24', label: '+25h UGC 24h', targetHours: 25 },
  { id: 'bnss72', label: '+73h BNSS 72h', targetHours: 73 },
  { id: 'bnss14d', label: '+15d BNSS 14d', targetHours: 15 * 24 },
  { id: 'posh90d', label: '+91d POSH 90d', targetHours: 91 * 24 },
];

export default function DemoSimulationBar({
  mode, // 'report' | 'authority'
  activeComplaint,
  onSampleLoadedIntoIntake,
  onCitizenSampleSubmitted,
  onAuthorityMutated,
  onClose,
}) {
  const shouldReduceMotion = useReducedMotion();
  const [samples, setSamples] = useState([]);
  const [samplesLoading, setSamplesLoading] = useState(false);
  const [selectedSample, setSelectedSample] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (mode !== 'report' || samples.length > 0) return;
    let cancelled = false;
    setSamplesLoading(true);
    fetchSampleManifest()
      .then((list) => {
        if (!cancelled) {
          setSamples(list);
          if (list.length > 0) setSelectedSample(list[0]);
        }
      })
      .catch(() => {
        if (!cancelled) setSamples([]);
      })
      .finally(() => {
        if (!cancelled) setSamplesLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [mode, samples.length]);

  const fetchSampleAsFile = async (sample) => {
    const resp = await fetch(sample.file_url);
    if (!resp.ok) throw new Error(`Could not load sample (${resp.status})`);
    const blob = await resp.blob();
    const filename = sample.file_url.split('/').pop() || `${sample.id}.mp3`;
    return new File([blob], filename, { type: blob.type || 'audio/mpeg' });
  };

  const handleLoadIntoIntake = async (sample, closeMenu) => {
    if (!sample) return;
    closeMenu?.();
    setSelectedSample(sample);
    setBusy(true);
    try {
      const file = await fetchSampleAsFile(sample);
      onSampleLoadedIntoIntake?.({ file, language: sample.language, label: sample.label, nonce: Date.now() });
      toast.success(`Loaded “${sample.label}” into recorder`);
    } catch (err) {
      toast.error(err.message || 'Could not load sample clip');
    } finally {
      setBusy(false);
    }
  };

  const handleSubmitSampleDirectly = async (sample) => {
    if (!sample) return;
    setBusy(true);
    try {
      const file = await fetchSampleAsFile(sample);
      const created = await createComplaint({
        audioFile: file,
        language: sample.language || 'auto',
        sourceDevice: 'demo-sample-audio',
        isWomanVictim: false,
        isEfirSigned: false,
      });
      toast.success(`Sample “${sample.label}” sealed & classified`);
      await onCitizenSampleSubmitted(created);
    } catch (err) {
      toast.error(err.message || 'Sample submission failed');
    } finally {
      setBusy(false);
    }
  };

  const handleTimeWarp = async (preset) => {
    if (!activeComplaint) return;
    setBusy(true);
    const currentHours = Number(activeComplaint.simulated_hours_elapsed || 0);
    const delta = Math.max(0, preset.targetHours - currentHours);
    try {
      const res = await tickSla({
        hoursElapsed: delta,
        complaintId: activeComplaint.id,
      });
      if (res.transitions?.length > 0) {
        const t = res.transitions[0];
        toast.warning(`${t.from_status} → ${t.to_status}: ${t.reason}`);
      } else if (res.checked_count === 0) {
        toast.info(`Case ${activeComplaint.id} is already in terminal status (${activeComplaint.status}).`);
      } else {
        toast.success(`Simulated clock advanced to +${Math.max(currentHours, preset.targetHours)}h`);
      }
      await onAuthorityMutated(activeComplaint.id);
    } catch (err) {
      toast.error(err.message || 'Simulation failed');
    } finally {
      setBusy(false);
    }
  };

  const handleOfficerRefusal = async () => {
    if (!activeComplaint) return;
    const res = await transitionComplaint(activeComplaint.id, {
      targetStatus: 'ESCALATED_SP',
      actor: 'sp_office',
      reason:
        'BNSS Sec. 173(4): Officer-in-Charge refused to record FIR; escalated to Superintendent of Police',
      dspApproved: false,
      officerRefused: true,
    });
    toast.warning(`${res.id} escalated to Superintendent of Police (BNSS Sec. 173(4))`);
    await onAuthorityMutated(activeComplaint.id);
  };

  return (
    <motion.div
      role="region"
      aria-label="Demo and simulation controls"
      initial={shouldReduceMotion ? { opacity: 0 } : { opacity: 0, y: 16 }}
      animate={shouldReduceMotion ? { opacity: 1 } : { opacity: 1, y: 0 }}
      exit={shouldReduceMotion ? { opacity: 0 } : { opacity: 0, y: 16 }}
      transition={{ duration: 0.22, ease: [0.23, 1, 0.32, 1] }}
      className="fixed bottom-4 left-1/2 -translate-x-1/2 z-40 w-[calc(100%-2rem)] max-w-4xl"
    >
      <div className="bg-ink text-white rounded-2xl shadow-2xl border border-white/15 px-4 py-3 space-y-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-xs font-semibold">
            <SlidersHorizontal className="w-3.5 h-3.5 text-amber-300" aria-hidden="true" />
            <span>
              {mode === 'report'
                ? 'Demo Mode · Sample Multilingual Voice Clips'
                : `Time-Warp Dock · ${activeComplaint ? activeComplaint.id : 'Select a case'}`}
            </span>
            {mode === 'authority' && activeComplaint && (
              <span className="font-mono text-[11px] text-white/80 tabular-nums">
                (+<RollingNumber value={Math.round(activeComplaint.simulated_hours_elapsed || 0)} />h)
              </span>
            )}
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Close demo bar"
            className="p-1 rounded hover:bg-white/10 text-white/75 hover:text-white"
          >
            <X className="w-3.5 h-3.5" aria-hidden="true" />
          </button>
        </div>

        {mode === 'report' ? (
          samplesLoading ? (
            <div className="flex items-center gap-2 text-xs text-white/75 py-1">
              <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
              Loading sample audio manifest…
            </div>
          ) : samples.length === 0 ? (
            <p className="text-xs text-white/75">
              No sample manifest found at <code className="font-mono">/sample_audio/manifest.json</code>.
            </p>
          ) : (
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2">
                <OriginMenu
                  origin="bottom left"
                  align="left"
                  placement="top"
                  widthClass="w-72"
                  trigger={({ open, toggle }) => (
                    <button
                      type="button"
                      aria-haspopup="menu"
                      aria-expanded={open}
                      onClick={toggle}
                      className="nv-btn h-9 px-3 rounded-lg bg-white/10 hover:bg-white/20 text-white text-xs font-medium inline-flex items-center gap-2"
                    >
                      <Volume2 className="w-3.5 h-3.5 text-amber-300" aria-hidden="true" />
                      <span className="truncate max-w-[180px]">
                        {selectedSample ? selectedSample.label : 'Choose Sample Clip'}
                      </span>
                      <ChevronUp className="w-3.5 h-3.5 text-white/75" aria-hidden="true" />
                    </button>
                  )}
                >
                  {({ close }) => (
                    <div className="space-y-0.5 text-xs max-h-64 overflow-y-auto">
                      {samples.map((s) => (
                        <button
                          key={s.id}
                          type="button"
                          role="menuitem"
                          onClick={() => handleLoadIntoIntake(s, close)}
                          className="w-full text-left px-3 py-2 rounded-lg hover:bg-stone text-ink flex items-center justify-between gap-2"
                        >
                          <span className="font-medium truncate">{s.label}</span>
                          <LanguagePill code={s.language} />
                        </button>
                      ))}
                    </div>
                  )}
                </OriginMenu>

                {selectedSample && (
                  <audio
                    controls
                    preload="none"
                    src={selectedSample.file_url}
                    className="h-8 max-w-[240px]"
                  />
                )}
              </div>

              {selectedSample && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => handleSubmitSampleDirectly(selectedSample)}
                  className="nv-btn h-9 px-3.5 rounded-lg bg-cobalt text-white text-xs font-semibold hover:bg-cobalt-hover disabled:opacity-60 inline-flex items-center gap-1.5"
                >
                  {busy ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                  ) : (
                    <Play className="w-3.5 h-3.5" aria-hidden="true" />
                  )}
                  Submit Sample Directly
                </button>
              )}
            </div>
          )
        ) : (
          <div className="flex flex-wrap items-center gap-1.5">
            {TIMEWARP_PRESETS.filter(
              (preset) =>
                preset.id !== 'now' ||
                (activeComplaint?.simulated_hours_elapsed || 0) <= 0
            ).map((preset) => (
              <button
                key={preset.id}
                type="button"
                disabled={busy || !activeComplaint}
                onClick={() => handleTimeWarp(preset)}
                className="nv-btn h-9 px-2.5 rounded-lg bg-white/10 hover:bg-white/20 text-white text-xs font-medium disabled:opacity-40 inline-flex items-center gap-1"
              >
                <FastForward className="w-3 h-3 text-amber-300" aria-hidden="true" />
                {preset.label}
              </button>
            ))}

            {activeComplaint?.statutory_track === 'BNSS_EFIR' &&
              activeComplaint.status !== 'RESOLVED' &&
              activeComplaint.status !== 'SIGNATURE_EXPIRED' &&
              activeComplaint.status !== 'ESCALATED_SP' && (
                <div className="ml-auto">
                  <HoldToConfirmButton
                    label="Simulate Officer Refusal"
                    holdingLabel="Escalating to SP…"
                    confirmedLabel="Escalated to SP"
                    variant="danger"
                    icon={AlertTriangle}
                    disabled={busy}
                    onConfirm={handleOfficerRefusal}
                    className="!h-9 !px-3"
                  />
                </div>
              )}
          </div>
        )}
      </div>
    </motion.div>
  );
}
