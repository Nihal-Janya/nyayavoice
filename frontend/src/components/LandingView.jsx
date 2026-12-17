import React, { useState } from 'react';
import { motion, useReducedMotion } from 'motion/react';
import { ArrowRight, CheckCircle2, Clock, Lock, Mic, Scale, ShieldCheck } from 'lucide-react';
import { LANGUAGES } from '../utils/statutes';
import MagneticButton from './motion/MagneticButton';

const NARRATIVE_STEPS = [
  {
    id: 'speak',
    num: '01',
    title: 'Speak in Six Languages',
    summary:
      'Report an incident naturally by voice in English, Hindi, Kannada, Tamil, Telugu, or Malayalam—without navigating legal jargon or station jurisdiction.',
    statute: 'Zero FIR · BNSS Sec. 173(1)',
    previewTitle: 'Voice Capture & Legal Translation',
    previewLine: '“ಹಾಸ್ಟೆಲ್ ರೂಮ್ 204 ರಲ್ಲಿ ಹಿರಿಯ ವಿದ್ಯಾರ್ಥಿಗಳು…” → Translated & classified automatically',
  },
  {
    id: 'seal',
    num: '02',
    title: 'Cryptographic Seal (BSA Sec. 63)',
    summary:
      'Before transcription or redaction, the raw audio recording is hashed with SHA-256 and stamped with UTC metadata for admissibility under Bharatiya Sakshya Adhiniyam, 2023.',
    statute: 'BSA Sec. 63(4)(c) · POSH Sec. 16',
    previewTitle: 'Tamper-Evident Audio Certificate',
    previewLine: 'SHA-256 9f86d081…4b2e · Personal identifiers masked for workplace & campus privacy',
  },
  {
    id: 'accountability',
    num: '03',
    title: 'Statutory Accountability',
    summary:
      'Deadlines begin automatically: 24-hour UGC anti-ragging police FIR, 72-hour e-FIR signature verification, 14-day DSP enquiry, and automatic SP escalation upon refusal.',
    statute: 'BNSS Sec. 173(3)–(4) · POSH · UGC 2009',
    previewTitle: 'Deterministic Escalation Ledger',
    previewLine: '24h Ragging SLA · 72h Signature Window · 90d POSH Inquiry Cap · Immutable Audit Trail',
  },
];

export default function LandingView({ onStartReport, onExploreAuthority }) {
  const shouldReduceMotion = useReducedMotion();
  const [activeStepId, setActiveStepId] = useState('speak');
  const [previewLang, setPreviewLang] = useState('kn');

  const activeStep = NARRATIVE_STEPS.find((s) => s.id === activeStepId) || NARRATIVE_STEPS[0];
  const showcaseLanguages = LANGUAGES.filter((l) => l.code !== 'auto');
  const activeLangObj = showcaseLanguages.find((l) => l.code === previewLang) || showcaseLanguages[0];

  const leadInitial = shouldReduceMotion ? { opacity: 0 } : { opacity: 0, y: 12 };
  const supportInitial = shouldReduceMotion ? { opacity: 0 } : { opacity: 0, y: 8 };

  return (
    <div>
      {/* BAND 1: Full-Viewport Editorial Hero */}
      <section className="min-h-[calc(100svh-64px)] flex items-center border-b border-black/10">
        <div className="max-w-[1280px] w-full mx-auto px-6 lg:px-12 py-12 lg:py-16 grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-center">
          {/* Left: Editorial Copy & Magnetic CTA */}
          <div className="lg:col-span-7 space-y-6">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ duration: 0.3, ease: [0.23, 1, 0.32, 1] }}
              className="inline-flex items-center gap-2 px-3 py-1 rounded-full border border-black/12 bg-surface text-xs font-medium text-muted"
            >
              <Scale className="w-3.5 h-3.5 text-cobalt" aria-hidden="true" />
              <span>6 Indic Languages · BSA Sec. 63(4)(c) Evidence Seal</span>
            </motion.div>

            <motion.h1
              initial={leadInitial}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.45, ease: [0.23, 1, 0.32, 1] }}
              className="font-serif text-4xl sm:text-5xl lg:text-[56px] font-medium tracking-tight text-ink leading-[1.08] text-balance"
            >
              Justice shouldn’t wait for fluency.
            </motion.h1>

            <motion.p
              initial={supportInitial}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.42, delay: 0.08, ease: [0.23, 1, 0.32, 1] }}
              className="text-base sm:text-lg text-muted leading-relaxed max-w-xl"
            >
              Speak your complaint in English, Hindi, Kannada, Tamil, Telugu, or Malayalam. Every recording is cryptographically sealed at intake, stripped of identifying details where the law demands privacy, and tracked on fixed statutory deadlines.
            </motion.p>

            <motion.div
              initial={supportInitial}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.4, delay: 0.14, ease: [0.23, 1, 0.32, 1] }}
              className="flex flex-wrap items-center gap-4 pt-2"
            >
              <MagneticButton
                onClick={() => onStartReport('auto')}
                className="h-12 px-6 rounded-xl bg-cobalt text-white text-sm font-semibold hover:bg-cobalt-hover shadow-sm inline-flex items-center gap-2.5"
              >
                <Mic className="w-4 h-4" aria-hidden="true" />
                <span>Speak Your Report</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </MagneticButton>

              <button
                type="button"
                onClick={onExploreAuthority}
                className="nv-btn h-12 px-5 rounded-xl border border-black/15 bg-surface text-sm font-medium text-ink hover:bg-stone inline-flex items-center gap-2"
              >
                <span>Explore Authority View</span>
              </button>
            </motion.div>
          </div>

          {/* Right: Live Statutory Intake Architecture Specimen (Real UI, not generic illustration) */}
          <motion.div
            initial={supportInitial}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.48, delay: 0.16, ease: [0.23, 1, 0.32, 1] }}
            className="lg:col-span-5"
          >
            <div className="bg-surface border border-black/12 rounded-2xl p-6 shadow-sm space-y-5">
              <div className="flex items-center justify-between border-b border-black/10 pb-3.5">
                <span className="text-xs font-semibold text-ink">Statutory Pipeline Specimen</span>
                <span className="px-2 py-0.5 rounded-full bg-emerald-50 border border-emerald-200 text-[11px] font-medium text-statute-emerald">
                  Sealed &amp; Tracked
                </span>
              </div>

              <div className="space-y-3">
                <div className="rounded-xl bg-paper border border-black/10 p-3.5 flex items-start gap-3">
                  <Mic className="w-4 h-4 text-cobalt shrink-0 mt-0.5" aria-hidden="true" />
                  <div className="min-w-0">
                    <p className="text-xs font-semibold text-ink">1. Voice Intake · ಕನ್ನಡ / हिन्दी / EN</p>
                    <p className="text-xs text-muted mt-0.5">
                      Natural speech translated into structured statutory statement
                    </p>
                  </div>
                </div>

                <div className="rounded-xl bg-paper border border-black/10 p-3.5 flex items-start gap-3">
                  <Lock className="w-4 h-4 text-statute-emerald shrink-0 mt-0.5" aria-hidden="true" />
                  <div className="min-w-0">
                    <p className="text-xs font-semibold text-ink">2. BSA Sec. 63(4)(c) Seal</p>
                    <p translate="no" className="font-mono text-[11px] text-muted mt-0.5 truncate">
                      SHA-256 · 4a7e91c2…88f10d3c · UTC Timestamped
                    </p>
                  </div>
                </div>

                <div className="rounded-xl bg-paper border border-black/10 p-3.5 flex items-start gap-3">
                  <Clock className="w-4 h-4 text-cobalt shrink-0 mt-0.5" aria-hidden="true" />
                  <div className="min-w-0">
                    <p className="text-xs font-semibold text-ink">3. Fixed Legal Deadlines</p>
                    <p className="text-xs text-muted mt-0.5">
                      24h UGC FIR · 72h e-FIR Sign · 14d DSP Enquiry · 90d POSH Cap
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </motion.div>
        </div>
      </section>

      {/* BAND 2: Interactive 3-Step Visual Narrative */}
      <section className="bg-surface border-b border-black/10 py-20 lg:py-24">
        <div className="max-w-[1280px] mx-auto px-6 lg:px-12 space-y-10">
          <div className="max-w-2xl space-y-2">
            <h2 className="font-serif text-3xl sm:text-4xl font-medium tracking-tight text-ink text-balance">
              From spoken testimony to enforceable legal record.
            </h2>
            <p className="text-sm sm:text-base text-muted leading-relaxed">
              Every step pairs multilingual intake with verifiable Indian statutory safeguards.
            </p>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
            {/* Step Selector Rail */}
            <div className="lg:col-span-6 divide-y divide-black/10 border-y border-black/10">
              {NARRATIVE_STEPS.map((step) => {
                const isSelected = step.id === activeStep.id;
                return (
                  <button
                    key={step.id}
                    type="button"
                    onClick={() => setActiveStepId(step.id)}
                    className={`w-full text-left py-5 px-4 transition-colors flex items-start gap-4 ${
                      isSelected ? 'bg-paper' : 'hover:bg-paper/60'
                    }`}
                  >
                    <span
                      className={`font-mono text-xs font-semibold mt-1 ${
                        isSelected ? 'text-cobalt' : 'text-muted'
                      }`}
                    >
                      {step.num}
                    </span>
                    <div className="space-y-1 min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-serif text-xl font-medium text-ink">
                          {step.title}
                        </span>
                      </div>
                      <p className="text-sm text-muted leading-relaxed">{step.summary}</p>
                    </div>
                  </button>
                );
              })}
            </div>

            {/* Active Narrative Detail Panel */}
            <motion.div
              key={activeStep.id}
              initial={shouldReduceMotion ? { opacity: 0 } : { opacity: 0, scale: 0.985 }}
              animate={shouldReduceMotion ? { opacity: 1 } : { opacity: 1, scale: 1 }}
              transition={{ duration: 0.22, ease: [0.23, 1, 0.32, 1] }}
              className="lg:col-span-6 rounded-2xl border border-black/12 bg-paper p-7 space-y-5"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="px-2.5 py-1 rounded-full border border-cobalt/25 bg-cobalt-soft text-xs font-medium text-cobalt">
                  {activeStep.statute}
                </span>
                <ShieldCheck className="w-5 h-5 text-cobalt" aria-hidden="true" />
              </div>

              <div className="space-y-2">
                <h3 className="font-serif text-2xl font-medium text-ink">
                  {activeStep.previewTitle}
                </h3>
                <p className="text-sm text-ink/90 leading-relaxed bg-surface border border-black/10 rounded-xl p-4 font-mono">
                  {activeStep.previewLine}
                </p>
              </div>

              <div className="flex items-center gap-2 text-xs text-muted pt-1">
                <CheckCircle2 className="w-4 h-4 text-statute-emerald shrink-0" aria-hidden="true" />
                <span>Automated audit trail logs every intake, signature, and escalation.</span>
              </div>
            </motion.div>
          </div>
        </div>
      </section>

      {/* BAND 3: Interactive Six-Language Showcase */}
      <section className="py-20 lg:py-24">
        <div className="max-w-[1280px] mx-auto px-6 lg:px-12 grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-5 space-y-3">
            <h2 className="font-serif text-3xl sm:text-4xl font-medium tracking-tight text-ink text-balance">
              Choose a language to start recording.
            </h2>
            <p className="text-sm sm:text-base text-muted leading-relaxed">
              Select any supported Indian language to preview how testimony is captured, or open the recorder pre-set to that language.
            </p>
          </div>

          <div className="lg:col-span-7 bg-surface border border-black/12 rounded-2xl p-6 sm:p-8 space-y-6">
            <div className="flex flex-wrap gap-2">
              {showcaseLanguages.map((lang) => {
                const isSelected = lang.code === activeLangObj.code;
                return (
                  <button
                    key={lang.code}
                    type="button"
                    onClick={() => setPreviewLang(lang.code)}
                    className={`nv-btn px-3.5 py-2 rounded-full text-xs sm:text-sm font-medium border transition-colors ${
                      isSelected
                        ? 'bg-cobalt text-white border-cobalt'
                        : 'bg-paper text-ink border-black/12 hover:bg-stone'
                    }`}
                  >
                    {lang.native} · {lang.label}
                  </button>
                );
              })}
            </div>

            <div className="rounded-xl border border-black/10 bg-paper p-5 space-y-3">
              <div className="flex items-center justify-between text-xs text-muted">
                <span className="font-medium text-ink">
                  {activeLangObj.label} ({activeLangObj.native})
                </span>
                <span className="font-mono">{activeLangObj.short}</span>
              </div>
              <p className="text-base text-ink leading-relaxed">
                {activeLangObj.sampleLine}
              </p>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3">
              <span className="text-xs text-muted">
                Zero FIR, POSH Act 2013, and UGC Anti-Ragging tracks supported.
              </span>
              <button
                type="button"
                onClick={() => onStartReport(activeLangObj.code)}
                className="nv-btn h-11 px-5 rounded-xl bg-cobalt text-white text-sm font-semibold hover:bg-cobalt-hover inline-flex items-center gap-2"
              >
                <Mic className="w-4 h-4" aria-hidden="true" />
                <span>Record in {activeLangObj.label}</span>
              </button>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
