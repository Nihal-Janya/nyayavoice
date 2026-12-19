import React, { useEffect, useRef, useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import {
  AlertCircle,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Copy,
  FileAudio,
  FileSignature,
  Lock,
  Mic,
  RotateCcw,
  Search,
  ShieldCheck,
  Square,
  Type,
  Upload,
} from 'lucide-react';
import { toast } from 'sonner';
import { createComplaint } from '../api/client';
import {
  formatReadableDate,
  getCitizenNextSteps,
  highlightRedactions,
  LANGUAGES,
  saveDeviceCase,
  TRACK_META,
} from '../utils/statutes';
import BsaSealCard from './BsaSealCard';
import StatuteMatchesCard from './StatuteMatchesCard';
import HoldToConfirmButton from './motion/HoldToConfirmButton';
import MagneticButton from './motion/MagneticButton';
import MorphProgressButton from './motion/MorphProgressButton';
import PillTabs from './motion/PillTabs';
import SkeletonHandoff, { SkeletonBlock } from './motion/SkeletonHandoff';
import ToggleSquash from './motion/ToggleSquash';
import { LanguagePill, StatusBadge, TrackBadge } from './StatusBadge';

const SUBMIT_STAGES = [
  { label: 'Sealing SHA-256…', progress: 0.32 },
  { label: 'Transcribing…', progress: 0.65 },
  { label: 'Mapping Statutes…', progress: 0.9 },
];

export default function CitizenView({
  initialLanguage = 'auto',
  loadedSample = null,
  submittedDetail,
  onSubmitted,
  onResetSubmitted,
  onHoldSignComplaint,
  onOpenTrackModal,
}) {
  const shouldReduceMotion = useReducedMotion();
  const [language, setLanguage] = useState(initialLanguage || 'auto');
  const [textMode, setTextMode] = useState(false);
  const [textInput, setTextInput] = useState('');
  const [informantName, setInformantName] = useState('');
  const [protectIdentity, setProtectIdentity] = useState(true);
  const [isWomanVictim, setIsWomanVictim] = useState(false);

  // Audio recording & file state
  const [isRecording, setIsRecording] = useState(false);
  const [recordingSeconds, setRecordingSeconds] = useState(0);
  const [audioFile, setAudioFile] = useState(null);
  const [audioPreviewUrl, setAudioPreviewUrl] = useState('');
  const [micError, setMicError] = useState('');

  // MorphProgressButton state
  const [submitState, setSubmitState] = useState('idle');
  const [stageIndex, setStageIndex] = useState(0);
  const [submitError, setSubmitError] = useState('');
  const [handoffPending, setHandoffPending] = useState(false);

  // Step B review state
  const [transcriptTab, setTranscriptTab] = useState('native');
  const [sealExpanded, setSealExpanded] = useState(false);
  const [copiedId, setCopiedId] = useState(false);

  const canvasRef = useRef(null);
  const mediaRecorderRef = useRef(null);
  const audioChunksRef = useRef([]);
  const streamRef = useRef(null);
  const audioCtxRef = useRef(null);
  const analyserRef = useRef(null);
  const animFrameRef = useRef(null);
  const timerRef = useRef(null);
  const stageTimerRef = useRef(null);
  const fileInputRef = useRef(null);
  const audioPreviewUrlRef = useRef('');
  const timeoutIdsRef = useRef(new Set());

  const scheduleTimeout = (fn, ms) => {
    const id = setTimeout(() => {
      timeoutIdsRef.current.delete(id);
      fn();
    }, ms);
    timeoutIdsRef.current.add(id);
    return id;
  };

  useEffect(() => {
    audioPreviewUrlRef.current = audioPreviewUrl;
  }, [audioPreviewUrl]);

  useEffect(() => {
    if (initialLanguage) setLanguage(initialLanguage);
  }, [initialLanguage]);

  // Accept sample clip loaded from Floating Demo Bar and auto-clear any mic error
  useEffect(() => {
    if (!loadedSample || !loadedSample.file) return;
    setMicError('');
    setSubmitError('');
    if (loadedSample.language) setLanguage(loadedSample.language);
    if (audioPreviewUrlRef.current) URL.revokeObjectURL(audioPreviewUrlRef.current);
    setAudioFile(loadedSample.file);
    setAudioPreviewUrl(URL.createObjectURL(loadedSample.file));
    setTextMode(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [loadedSample?.nonce]);

  useEffect(() => {
    return () => {
      stopRecordingResources();
      if (stageTimerRef.current) clearInterval(stageTimerRef.current);
      timeoutIdsRef.current.forEach((id) => clearTimeout(id));
      timeoutIdsRef.current.clear();
      if (audioPreviewUrlRef.current) URL.revokeObjectURL(audioPreviewUrlRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (submittedDetail) {
      setSealExpanded(false);
      setTranscriptTab('native');
      setCopiedId(false);
    }
  }, [submittedDetail?.complaint?.id]);

  const stopRecordingResources = () => {
    if (animFrameRef.current) cancelAnimationFrame(animFrameRef.current);
    if (timerRef.current) clearInterval(timerRef.current);
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (audioCtxRef.current && audioCtxRef.current.state !== 'closed') {
      audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
    analyserRef.current = null;
  };

  const drawLiveWaveform = () => {
    const canvas = canvasRef.current;
    const analyser = analyserRef.current;
    if (!canvas || !analyser) return;

    const ctx = canvas.getContext('2d');
    const bufferLength = analyser.frequencyBinCount;
    const dataArray = new Uint8Array(bufferLength);

    const renderFrame = () => {
      if (!analyserRef.current || !canvasRef.current) return;
      animFrameRef.current = requestAnimationFrame(renderFrame);
      analyser.getByteTimeDomainData(dataArray);

      const { width, height } = canvasRef.current;
      ctx.fillStyle = '#F8F7F4';
      ctx.fillRect(0, 0, width, height);

      ctx.strokeStyle = 'rgba(20, 20, 19, 0.1)';
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(0, height / 2);
      ctx.lineTo(width, height / 2);
      ctx.stroke();

      ctx.lineWidth = 2.25;
      ctx.strokeStyle = '#1A4B84';
      ctx.beginPath();

      const sliceWidth = width / bufferLength;
      let x = 0;
      for (let i = 0; i < bufferLength; i += 1) {
        const v = dataArray[i] / 128.0;
        const y = (v * height) / 2;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
        x += sliceWidth;
      }
      ctx.lineTo(width, height / 2);
      ctx.stroke();
    };
    renderFrame();
  };

  const assignAudioFile = (file) => {
    if (audioPreviewUrlRef.current) URL.revokeObjectURL(audioPreviewUrlRef.current);
    setAudioFile(file);
    setAudioPreviewUrl(URL.createObjectURL(file));
    if (language === 'auto' && file?.name) {
      const lower = file.name.toLowerCase();
      const matched = ['en', 'hi', 'kn', 'ta', 'te', 'ml'].find((code) =>
        lower.startsWith(`${code}_`)
      );
      if (matched) setLanguage(matched);
    }
    setTextMode(false);
    setMicError('');
    setSubmitError('');
  };

  const clearAudio = () => {
    setAudioFile(null);
    if (audioPreviewUrlRef.current) URL.revokeObjectURL(audioPreviewUrlRef.current);
    setAudioPreviewUrl('');
  };

  const handleStartRecording = async () => {
    setMicError('');
    setSubmitError('');
    setTextMode(false);
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setMicError('Microphone access is unavailable here. Upload an audio file or type your statement below.');
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;

      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      const audioCtx = new AudioCtx();
      audioCtxRef.current = audioCtx;
      const source = audioCtx.createMediaStreamSource(stream);
      const analyser = audioCtx.createAnalyser();
      analyser.fftSize = 1024;
      source.connect(analyser);
      analyserRef.current = analyser;

      const mimeType = MediaRecorder.isTypeSupported('audio/webm') ? 'audio/webm' : '';
      const recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
      mediaRecorderRef.current = recorder;
      audioChunksRef.current = [];

      recorder.ondataavailable = (ev) => {
        if (ev.data && ev.data.size > 0) audioChunksRef.current.push(ev.data);
      };

      recorder.onstop = () => {
        const blobType = recorder.mimeType || 'audio/webm';
        const ext = blobType.includes('ogg') ? 'ogg' : blobType.includes('mp4') ? 'm4a' : 'webm';
        const blob = new Blob(audioChunksRef.current, { type: blobType });
        const langSuffix = language !== 'auto' ? `_${language}` : '';
        const file = new File([blob], `voice_complaint${langSuffix}.${ext}`, { type: blobType });
        assignAudioFile(file);
        stopRecordingResources();
        setIsRecording(false);
      };

      recorder.start(150);
      setRecordingSeconds(0);
      setIsRecording(true);
      timerRef.current = setInterval(() => {
        setRecordingSeconds((s) => s + 1);
      }, 1000);
      requestAnimationFrame(() => drawLiveWaveform());
    } catch (err) {
      stopRecordingResources();
      setIsRecording(false);
      setMicError(
        err?.name === 'NotAllowedError'
          ? 'Microphone permission was declined. You can upload an audio file or type your statement below.'
          : err?.message || 'Unable to access microphone.'
      );
    }
  };

  const handleStopRecording = () => {
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
      mediaRecorderRef.current.stop();
    }
  };

  const handleFileChange = (e) => {
    const file = e.target.files?.[0];
    if (file) {
      assignAudioFile(file);
    }
    e.target.value = '';
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitError('');

    if (!textMode && !audioFile) {
      setSubmitError('Record your voice, upload an audio file, or choose “Type statement”.');
      return;
    }
    if (textMode && !textInput.trim()) {
      setSubmitError('Enter your statement before submitting.');
      return;
    }

    setSubmitState('loading');
    setStageIndex(0);
    if (stageTimerRef.current) clearInterval(stageTimerRef.current);
    stageTimerRef.current = setInterval(() => {
      setStageIndex((prev) => (prev < SUBMIT_STAGES.length - 1 ? prev + 1 : prev));
    }, 380);

    try {
      const created = await createComplaint({
        audioFile: textMode ? null : audioFile,
        text: textMode ? textInput.trim() : '',
        language,
        sourceDevice: textMode ? 'citizen-web-text' : 'citizen-web-voice',
        informantName: protectIdentity ? 'Protected Informant' : informantName.trim(),
        isWomanVictim,
        isEfirSigned: false,
      });

      clearInterval(stageTimerRef.current);
      if (created?.complaint?.id) {
        saveDeviceCase({
          id: created.complaint.id,
          track: created.complaint.statutory_track,
        });
      }
      setSubmitState('success');
      toast.success('Report sealed and recorded');
      clearAudio();
      setTextInput('');

      scheduleTimeout(async () => {
        setHandoffPending(true);
        await onSubmitted(created);
        scheduleTimeout(() => {
          setHandoffPending(false);
          setSubmitState('idle');
        }, 220);
      }, 260);
    } catch (err) {
      clearInterval(stageTimerRef.current);
      setHandoffPending(false);
      setSubmitState('error');
      const msg = err.message || 'Unable to submit complaint. Please try again.';
      setSubmitError(msg);
      toast.error(msg);
      scheduleTimeout(() => setSubmitState('idle'), 1600);
    }
  };

  const handleCopyCaseId = async (id) => {
    if (!id) return;
    try {
      await navigator.clipboard.writeText(id);
      setCopiedId(true);
      toast.success('Case Reference ID copied');
      scheduleTimeout(() => setCopiedId(false), 1800);
    } catch {
      toast.error('Clipboard access is blocked in this browser');
    }
  };

  const handleStartNew = () => {
    clearAudio();
    setTextInput('');
    setSubmitError('');
    setMicError('');
    setTextMode(false);
    setSubmitState('idle');
    onResetSubmitted();
  };

  const langTabs = LANGUAGES.map((l) => ({ id: l.code, label: l.native }));
  const currentStage = SUBMIT_STAGES[stageIndex] || SUBMIT_STAGES[0];

  const reviewSkeleton = (
    <div className="bg-surface border border-black/12 rounded-2xl p-6 sm:p-8 space-y-6">
      <div className="flex justify-between items-start border-b border-black/10 pb-5">
        <div className="space-y-2 flex-1">
          <SkeletonBlock className="h-4 w-44" />
          <SkeletonBlock className="h-8 w-72" />
        </div>
        <SkeletonBlock className="h-6 w-28 rounded-full" />
      </div>
      <SkeletonBlock className="h-16 w-full rounded-xl" />
      <SkeletonBlock className="h-28 w-full rounded-xl" />
      <SkeletonBlock className="h-14 w-full rounded-xl" />
    </div>
  );

  const summary = submittedDetail?.complaint;
  const trackMeta = summary ? TRACK_META[summary.statutory_track] : null;
  const womanProviso = Boolean(
    submittedDetail &&
      (submittedDetail.is_woman_victim ||
        /woman\s+officer\s+proviso\s+triggered:\s*yes/i.test(submittedDetail.legal_draft || ''))
  );
  const needsSignature =
    summary?.status === 'DRAFT_UNSIGNED' && summary?.statutory_track === 'BNSS_EFIR';
  const redactedParts = highlightRedactions(summary?.masked_text || '');
  const nextSteps = summary ? getCitizenNextSteps(summary.status, summary.statutory_track) : [];

  return (
    <div className="max-w-2xl mx-auto py-8 sm:py-12 px-4">
      <SkeletonHandoff
        loading={handoffPending}
        contentKey={summary ? `review-${summary.id}` : 'capture'}
        skeleton={reviewSkeleton}
      >
        {submittedDetail && summary ? (
          /* ==========================================
             STEP B: REVIEW & HOLD-TO-SIGN
             ========================================== */
          <div className="bg-surface border border-black/12 rounded-2xl p-6 sm:p-8 shadow-sm space-y-6 overflow-hidden">
            <div className="flex flex-wrap items-start justify-between gap-4 border-b border-black/10 pb-5">
              <div className="space-y-2 min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
                  <span>Case Reference</span>
                  <span translate="no" className="font-mono font-semibold text-ink">
                    {summary.id}
                  </span>
                  <span aria-hidden="true">·</span>
                  <span>{formatReadableDate(summary.created_at)}</span>
                </div>
                <h1 className="font-serif text-2xl sm:text-3xl font-medium tracking-tight text-ink text-balance">
                  Your report is recorded and protected
                </h1>
              </div>
              <div className="shrink-0">
                <StatusBadge
                  status={summary.status}
                  track={summary.statutory_track}
                  plain
                />
              </div>
            </div>

            {/* Prominent Copy Case Reference ID Receipt */}
            <div className="rounded-xl bg-cobalt-soft/50 border border-cobalt/20 px-4 py-3 flex flex-wrap items-center justify-between gap-3">
              <div className="min-w-0">
                <span className="block text-[11px] font-medium text-muted">
                  Your Case Reference Receipt (saved on this device)
                </span>
                <span translate="no" className="font-mono text-sm font-semibold text-ink break-words">
                  {summary.id}
                </span>
              </div>
              <button
                type="button"
                onClick={() => handleCopyCaseId(summary.id)}
                className="nv-btn h-9 px-3.5 rounded-lg bg-surface border border-black/15 text-xs font-semibold text-cobalt hover:bg-stone inline-flex items-center gap-1.5 shrink-0"
              >
                {copiedId ? (
                  <Check className="w-3.5 h-3.5 text-statute-emerald" aria-hidden="true" />
                ) : (
                  <Copy className="w-3.5 h-3.5" aria-hidden="true" />
                )}
                <span>{copiedId ? 'Copied ID' : 'Copy Case Reference ID'}</span>
              </button>
            </div>

            {/* How You Are Protected */}
            <div className="rounded-xl bg-paper border border-black/10 p-4 flex flex-wrap items-center justify-between gap-3">
              <div className="space-y-1 min-w-0">
                <span className="block text-xs text-muted">How You Are Protected</span>
                <div className="flex flex-wrap items-center gap-2">
                  <TrackBadge track={summary.statutory_track} plain />
                  <span className="text-xs font-medium text-muted">{trackMeta?.statute}</span>
                </div>
              </div>
              <LanguagePill code={summary.detected_language} />
            </div>

            {womanProviso && (
              <div className="rounded-xl border border-amber-300 bg-amber-50 p-4 flex items-start gap-3">
                <ShieldCheck className="w-5 h-5 text-statute-amber shrink-0 mt-0.5" aria-hidden="true" />
                <div className="text-xs space-y-1 min-w-0">
                  <p className="font-semibold text-statute-amber">
                    Woman Officer Protection Active (BNSS Sec. 173(1) Proviso)
                  </p>
                  <p className="text-amber-900/90 leading-relaxed break-words">
                    Your statement is designated to be recorded and handled by a woman officer with strict confidentiality.
                  </p>
                </div>
              </div>
            )}

            {/* Your Recorded Statement */}
            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-semibold text-muted uppercase tracking-wide">
                  Your Recorded Statement
                </span>
                <PillTabs
                  layoutGroupId="citizen-transcript-tabs"
                  size="sm"
                  ariaLabel="Statement view"
                  activeId={transcriptTab}
                  onChange={setTranscriptTab}
                  tabs={[
                    { id: 'native', label: 'Original Language' },
                    { id: 'english', label: 'English' },
                    { id: 'masked', label: 'Private Copy (Details Hidden)' },
                  ]}
                />
              </div>

              <div className="rounded-xl border border-black/10 bg-paper p-4 text-[15px] text-ink leading-relaxed min-h-[96px] break-words [overflow-wrap:anywhere] overflow-hidden">
                {transcriptTab === 'native' && (submittedDetail.raw_transcript || '—')}
                {transcriptTab === 'english' &&
                  (submittedDetail.translated_text || submittedDetail.raw_transcript || '—')}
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
              </div>
            </div>

            {/* Hold to Sign & File e-FIR (BNSS Sec. 173(1)) */}
            {needsSignature ? (
              <div className="rounded-xl border border-cobalt/25 bg-cobalt-soft/50 p-4 sm:p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div className="space-y-1 min-w-0">
                  <p className="text-sm font-semibold text-ink">
                    Hold to Sign &amp; File e-FIR (72-Hour Window)
                  </p>
                  <p className="text-xs text-muted leading-relaxed">
                    Press and hold (or hold Space) for 0.9s to sign under BNSS Sec. 173(1)(ii) and register your Zero FIR.
                  </p>
                </div>
                <HoldToConfirmButton
                  label="Hold to Sign & File e-FIR (BNSS Sec. 173(1))"
                  holdingLabel="Verifying e-Signature…"
                  confirmedLabel="e-FIR Registered"
                  icon={FileSignature}
                  onConfirm={() => onHoldSignComplaint(summary.id)}
                  className="shrink-0"
                />
              </div>
            ) : (
              <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-4 flex items-center gap-3">
                <CheckCircle2 className="w-5 h-5 text-statute-emerald shrink-0" aria-hidden="true" />
                <div className="text-xs min-w-0">
                  <p className="font-semibold text-statute-emerald">
                    Received &amp; Protected Under Statutory Deadlines
                  </p>
                  <p className="text-emerald-900/80 mt-0.5 break-words">
                    Your report is logged with Case Reference <span translate="no" className="font-mono font-semibold">{summary.id}</span>.
                  </p>
                </div>
              </div>
            )}

            {/* Reassuring What Happens Next 3-Step Box */}
            <div className="rounded-xl border border-black/10 bg-paper p-4 space-y-2.5">
              <h2 className="text-xs font-semibold uppercase tracking-wide text-muted">
                What Happens Next
              </h2>
              <ol className="space-y-2 text-xs text-ink">
                {nextSteps.map((stepText, idx) => (
                  <li key={idx} className="flex items-start gap-2.5">
                    <span className="w-5 h-5 rounded-full bg-surface border border-black/15 text-[11px] font-semibold text-cobalt flex items-center justify-center shrink-0 mt-0.5">
                      {idx + 1}
                    </span>
                    <span className="leading-relaxed break-words">{stepText}</span>
                  </li>
                ))}
              </ol>
            </div>

            {/* Applicable BNS 2023 + Legacy IPC Provisions (Compact Citizen Summary) */}
            <StatuteMatchesCard
              compact
              matches={submittedDetail.matched_statutes || summary.matched_statutes || []}
            />

            {/* Expandable BSA Sec. 63(4) Evidence Seal Drawer */}
            <div className="border-t border-black/10 pt-4">
              <button
                type="button"
                aria-expanded={sealExpanded}
                onClick={() => setSealExpanded((prev) => !prev)}
                className="w-full flex items-center justify-between gap-3 py-2 text-left text-xs font-semibold text-ink hover:text-cobalt transition-colors"
              >
                <span className="inline-flex items-center gap-2">
                  <Lock className="w-3.5 h-3.5 text-cobalt" aria-hidden="true" />
                  BSA Sec. 63(4) Evidence Seal
                </span>
                {sealExpanded ? (
                  <ChevronUp className="w-4 h-4 text-muted shrink-0" aria-hidden="true" />
                ) : (
                  <ChevronDown className="w-4 h-4 text-muted shrink-0" aria-hidden="true" />
                )}
              </button>

              <AnimatePresence initial={false}>
                {sealExpanded && (
                  <motion.div
                    initial={shouldReduceMotion ? { opacity: 0 } : { opacity: 0, y: -4 }}
                    animate={shouldReduceMotion ? { opacity: 1 } : { opacity: 1, y: 0 }}
                    exit={shouldReduceMotion ? { opacity: 0 } : { opacity: 0, y: -4 }}
                    transition={{ duration: 0.18, ease: [0.23, 1, 0.32, 1] }}
                    className="mt-3"
                  >
                    <BsaSealCard
                      compact
                      complaintId={summary.id}
                      sha256={summary.audio_sha256}
                      certificate={submittedDetail.bsa_certificate}
                    />
                  </motion.div>
                )}
              </AnimatePresence>
            </div>

            {/* Footer Actions */}
            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-black/10 pt-4">
              <button
                type="button"
                onClick={() => onOpenTrackModal(summary.id)}
                className="nv-btn h-10 px-4 rounded-lg border border-black/15 bg-paper text-xs font-medium text-ink hover:bg-stone inline-flex items-center gap-1.5"
              >
                <Search className="w-3.5 h-3.5 text-cobalt" aria-hidden="true" />
                Track Case Status
              </button>
              <button
                type="button"
                onClick={handleStartNew}
                className="nv-btn h-10 px-4 rounded-lg text-xs font-medium text-muted hover:text-ink hover:bg-stone inline-flex items-center gap-1.5"
              >
                <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
                File Another Complaint
              </button>
            </div>
          </div>
        ) : (
          /* ==========================================
             STEP A: CALM VOICE / STATEMENT CAPTURE
             ========================================== */
          <div className="space-y-6">
            <div className="text-center space-y-2">
              <h1 className="font-serif text-3xl sm:text-[40px] font-medium tracking-tight text-ink leading-[1.15] text-balance">
                Speak up safely, in your own language
              </h1>
            </div>

            <form
              onSubmit={handleSubmit}
              className="bg-surface border border-black/12 rounded-2xl p-6 sm:p-8 shadow-sm space-y-6 overflow-hidden"
            >
              {/* PillTabs Language Selector */}
              <div className="flex justify-center">
                <PillTabs
                  layoutGroupId="citizen-lang-tabs"
                  size="sm"
                  variant="cobalt"
                  ariaLabel="Spoken language"
                  activeId={language}
                  onChange={setLanguage}
                  tabs={langTabs}
                />
              </div>

              {/* Central Record Orb OR Text Statement */}
              {!textMode ? (
                <div className="flex flex-col items-center space-y-5 py-2">
                  {!isRecording ? (
                    <MagneticButton
                      onClick={handleStartRecording}
                      disabled={submitState === 'loading'}
                      ariaLabel={audioFile ? 'Record voice complaint again' : 'Tap to speak voice complaint'}
                      className="flex flex-col items-center justify-center gap-2.5 w-36 h-36 rounded-full bg-cobalt text-white shadow-md hover:bg-cobalt-hover disabled:opacity-60"
                    >
                      <Mic className="w-8 h-8" aria-hidden="true" />
                      <span className="text-xs font-semibold tracking-wide">
                        {audioFile ? 'Record Again' : 'Tap to Speak'}
                      </span>
                    </MagneticButton>
                  ) : (
                    <div className="w-full flex flex-col items-center space-y-4">
                      <button
                        type="button"
                        onClick={handleStopRecording}
                        className="nv-btn flex flex-col items-center justify-center gap-2 w-36 h-36 rounded-full bg-statute-crimson text-white shadow-md"
                      >
                        <Square className="w-7 h-7 fill-current" aria-hidden="true" />
                        <span className="font-mono text-xs font-semibold tabular-nums">
                          {String(Math.floor(recordingSeconds / 60)).padStart(2, '0')}:
                          {String(recordingSeconds % 60).padStart(2, '0')} · Stop
                        </span>
                      </button>

                      {/* Reactive Web Audio Waveform ONLY while recording */}
                      <canvas
                        ref={canvasRef}
                        width={520}
                        height={68}
                        aria-label="Live voice waveform"
                        className="w-full h-[68px] rounded-xl border border-black/10 bg-paper block"
                      />
                    </div>
                  )}

                  {audioFile && !isRecording && (
                    <div className="w-full rounded-xl border border-black/12 bg-paper p-3.5 space-y-2.5">
                      <div className="flex items-center justify-between gap-2 text-xs">
                        <div className="flex items-center gap-2 min-w-0">
                          <FileAudio className="w-4 h-4 text-cobalt shrink-0" aria-hidden="true" />
                          <span className="font-medium text-ink truncate">{audioFile.name}</span>
                        </div>
                        <button
                          type="button"
                          onClick={clearAudio}
                          className="text-xs text-muted hover:text-statute-crimson shrink-0"
                        >
                          Remove
                        </button>
                      </div>
                      {audioPreviewUrl && (
                        <audio controls src={audioPreviewUrl} className="w-full h-9" />
                      )}
                    </div>
                  )}

                  {!isRecording && (
                    <div className="flex flex-wrap items-center justify-center gap-5 text-xs text-muted pt-1">
                      <input
                        ref={fileInputRef}
                        type="file"
                        accept="audio/*,.wav,.mp3,.ogg,.webm,.m4a"
                        onChange={handleFileChange}
                        className="hidden"
                      />
                      <button
                        type="button"
                        onClick={() => fileInputRef.current?.click()}
                        className="inline-flex items-center gap-1.5 hover:text-cobalt transition-colors underline underline-offset-4 decoration-black/20"
                      >
                        <Upload className="w-3.5 h-3.5" aria-hidden="true" />
                        Upload audio
                      </button>
                      <span aria-hidden="true" className="text-black/20">
                        ·
                      </span>
                      <button
                        type="button"
                        onClick={() => {
                          setMicError('');
                          setTextMode(true);
                        }}
                        className="inline-flex items-center gap-1.5 hover:text-cobalt transition-colors underline underline-offset-4 decoration-black/20"
                      >
                        <Type className="w-3.5 h-3.5" aria-hidden="true" />
                        Type statement
                      </button>
                    </div>
                  )}

                  {micError && (
                    <p
                      role="status"
                      aria-live="polite"
                      className="text-xs text-statute-crimson flex items-start gap-1.5 max-w-md text-center"
                    >
                      <AlertCircle className="w-3.5 h-3.5 mt-0.5 shrink-0" aria-hidden="true" />
                      <span>{micError}</span>
                    </p>
                  )}
                </div>
              ) : (
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <label htmlFor="citizen-text-input" className="text-xs font-semibold text-ink">
                      Describe what happened
                    </label>
                    <button
                      type="button"
                      onClick={() => setTextMode(false)}
                      className="text-xs text-cobalt hover:underline inline-flex items-center gap-1"
                    >
                      <Mic className="w-3.5 h-3.5" aria-hidden="true" />
                      Switch back to voice
                    </button>
                  </div>
                  <textarea
                    id="citizen-text-input"
                    rows={5}
                    value={textInput}
                    onChange={(e) => setTextInput(e.target.value)}
                    placeholder="Describe location, date, and what happened…"
                    className="w-full rounded-xl border border-black/15 bg-paper p-3.5 text-sm text-ink leading-relaxed focus:border-cobalt focus:outline-none break-words [overflow-wrap:anywhere]"
                  />
                </div>
              )}

              {/* ToggleSquash Privacy & Woman Officer Controls */}
              <div className="border-t border-black/10 pt-5 space-y-4">
                <div>
                  <label htmlFor="citizen-name-input" className="block text-xs font-medium text-muted mb-1">
                    Your Name (Optional)
                  </label>
                  <input
                    id="citizen-name-input"
                    type="text"
                    name="informantName"
                    autoComplete="name"
                    value={informantName}
                    onChange={(e) => setInformantName(e.target.value)}
                    placeholder="e.g. Ananya Rao"
                    className="w-full h-10 px-3 rounded-lg border border-black/15 bg-paper text-sm text-ink focus:border-cobalt focus:outline-none"
                  />
                  {protectIdentity && (
                    <p className="text-[11px] text-muted mt-1">
                      Hidden in authority views while identity protection is on
                    </p>
                  )}
                </div>

                <div className="rounded-xl border border-black/10 bg-paper p-4 space-y-3.5">
                  <ToggleSquash
                    id="toggle-protect-identity"
                    checked={protectIdentity}
                    onChange={setProtectIdentity}
                    label="Protect my identity (POSH Sec. 16)"
                    description="Masks names, phone numbers, IDs, and room numbers in authority views."
                  />
                  <div className="border-t border-black/8 pt-3.5">
                    <ToggleSquash
                      id="toggle-woman-officer"
                      checked={isWomanVictim}
                      onChange={setIsWomanVictim}
                      label="Request woman officer (BNSS Sec. 173(1))"
                      description="Flags your report so statement recording is handled by a woman officer."
                    />
                  </div>
                </div>

                {submitError && (
                  <div
                    role="alert"
                    className="rounded-lg border border-red-300 bg-red-50 px-3.5 py-2.5 text-xs text-statute-crimson break-words [overflow-wrap:anywhere]"
                  >
                    {submitError}
                  </div>
                )}

                {(audioFile || textMode) && !isRecording && (
                  <MorphProgressButton
                    type="submit"
                    state={submitState}
                    idleLabel="Submit Protected Complaint"
                    loadingStageLabel={currentStage.label}
                    progress={currentStage.progress}
                    successLabel="Sealed"
                    errorLabel="Retry Submission"
                    className="w-full"
                  />
                )}
              </div>

              <p className="text-center text-xs text-muted flex items-center justify-center gap-1.5 pt-1">
                <Lock className="w-3.5 h-3.5 text-cobalt shrink-0" aria-hidden="true" />
                <span>
                  Your voice is cryptographically sealed for legal protection &amp; your identity stays private
                </span>
              </p>
            </form>

            <div className="text-center">
              <button
                type="button"
                onClick={() => onOpenTrackModal('')}
                className="text-xs font-medium text-muted hover:text-cobalt transition-colors inline-flex items-center gap-1.5"
              >
                <Search className="w-3.5 h-3.5" aria-hidden="true" />
                Already filed a complaint? Track Case Status
              </button>
            </div>
          </div>
        )}
      </SkeletonHandoff>
    </div>
  );
}
