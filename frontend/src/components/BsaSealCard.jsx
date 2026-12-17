import React, { useState } from 'react';
import { Check, Copy, Download, ShieldAlert, ShieldCheck } from 'lucide-react';
import { toast } from 'sonner';
import { verifyForensics } from '../api/client';
import { formatUtcTimestamp, highlightRedactions } from '../utils/statutes';
import HashDecodeText from './motion/HashDecodeText';

export default function BsaSealCard({
  complaintId,
  sha256,
  certificate,
  maskedText = '',
  showMaskedText = false,
  compact = false,
}) {
  const [copied, setCopied] = useState(false);
  const [verifying, setVerifying] = useState(false);
  const [verifyResult, setVerifyResult] = useState(null);
  const [verifyError, setVerifyError] = useState('');

  const effectiveHash = sha256 || certificate?.sha256_hash || '';
  const redactedParts = highlightRedactions(maskedText);

  const handleCopy = async () => {
    if (!effectiveHash) return;
    try {
      await navigator.clipboard.writeText(effectiveHash);
      setCopied(true);
      toast.success('SHA-256 evidence digest copied');
      setTimeout(() => setCopied(false), 1800);
    } catch {
      toast.error('Clipboard access is blocked in this browser');
    }
  };

  const handleVerify = async () => {
    if (!complaintId) return;
    setVerifying(true);
    setVerifyError('');
    try {
      const res = await verifyForensics(complaintId, effectiveHash);
      setVerifyResult(res);
      if (res.verified) {
        toast.success('BSA Sec. 63(4)(c) seal verified');
      } else {
        toast.error('Evidence seal mismatch detected');
      }
    } catch (err) {
      const msg = err.message || 'Verification check failed';
      setVerifyError(msg);
      toast.error(msg);
    } finally {
      setVerifying(false);
    }
  };

  const handleDownloadCertificate = () => {
    if (!certificate && !effectiveHash) return;
    const payload = {
      complaint_id: complaintId,
      bsa_section: 'Bharatiya Sakshya Adhiniyam, 2023 — Section 63(4)(c)',
      sha256_hash: effectiveHash,
      certificate: certificate || null,
      verified_status: verifyResult || null,
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${complaintId || 'complaint'}_BSA63_certificate.json`;
    a.click();
    URL.revokeObjectURL(url);
    toast.success('BSA certificate downloaded');
  };

  return (
    <div className={compact ? 'space-y-3' : 'bg-surface border border-black/12 rounded-xl p-4 space-y-3'}>
      {showMaskedText && maskedText && (
        <div className="rounded-lg bg-paper border border-black/10 p-3.5 space-y-1.5">
          <span className="block text-[11px] font-semibold uppercase tracking-wide text-muted">
            Privacy-Masked Statement (POSH Sec. 16 Confidentiality)
          </span>
          <p className="text-sm text-ink leading-relaxed">
            {redactedParts.map((part, idx) =>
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
          </p>
        </div>
      )}

      {!effectiveHash ? (
        <div className="rounded-lg bg-paper border border-black/10 p-3.5 flex items-start gap-2.5 text-xs text-muted">
          <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5 text-muted" aria-hidden="true" />
          <div>
            <p className="font-medium text-ink">Submitted via Text</p>
            <p className="mt-0.5">
              Voice recordings receive a cryptographic BSA Sec. 63(4)(c) SHA-256 audio seal automatically.
            </p>
          </div>
        </div>
      ) : (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-statute-emerald" aria-hidden="true" />
              <span className="text-xs font-semibold text-ink">
                BSA Section 63(4)(c) Evidence Seal
              </span>
            </div>
            <span className="inline-flex items-center gap-1 px-2.5 py-0.5 text-xs font-medium rounded-full border border-emerald-300 bg-emerald-50 text-statute-emerald">
              <ShieldCheck className="w-3.5 h-3.5" aria-hidden="true" />
              {verifyResult
                ? verifyResult.verified
                  ? 'Integrity Verified'
                  : 'Hash Mismatch'
                : 'Cryptographically Sealed'}
            </span>
          </div>

          <div className="rounded-lg bg-stone border border-black/10 p-3">
            <div className="flex items-center justify-between gap-2 mb-1">
              <span className="text-[11px] font-medium text-muted">SHA-256 Audio Digest</span>
              <button
                type="button"
                onClick={handleCopy}
                className="inline-flex items-center gap-1 text-xs font-medium text-cobalt hover:underline min-w-[72px] justify-end"
              >
                {copied ? <Check className="w-3.5 h-3.5" aria-hidden="true" /> : <Copy className="w-3.5 h-3.5" aria-hidden="true" />}
                <span>{copied ? 'Copied' : 'Copy'}</span>
              </button>
            </div>
            <HashDecodeText hash={effectiveHash} className="block text-xs text-ink leading-relaxed" />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
            <div className="rounded-md border border-black/10 bg-paper px-3 py-2 min-w-0">
              <span className="block text-[11px] text-muted">Certificate Reference</span>
              <span translate="no" className="font-mono font-medium text-ink truncate block">
                {certificate?.certificate_id || '—'}
              </span>
            </div>
            <div className="rounded-md border border-black/10 bg-paper px-3 py-2 min-w-0">
              <span className="block text-[11px] text-muted">Sealed Timestamp (UTC)</span>
              <span className="font-mono font-medium text-ink truncate block tabular-nums">
                {certificate?.sealed_at_utc ? formatUtcTimestamp(certificate.sealed_at_utc) : '—'}
              </span>
            </div>
          </div>

          {verifyResult && (
            <div
              role="status"
              aria-live="polite"
              className={`rounded-md px-3 py-2 text-xs border ${
                verifyResult.verified
                  ? 'bg-emerald-50 border-emerald-300 text-statute-emerald'
                  : 'bg-red-50 border-red-300 text-statute-crimson'
              }`}
            >
              {verifyResult.verification_reason}
            </div>
          )}

          {verifyError && (
            <div className="rounded-md px-3 py-2 text-xs border bg-red-50 border-red-300 text-statute-crimson">
              {verifyError}
            </div>
          )}

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handleVerify}
              disabled={verifying || !complaintId}
              className="nv-btn h-9 px-3 rounded-md border border-black/20 bg-surface text-xs font-medium text-ink hover:bg-stone disabled:opacity-50 inline-flex items-center gap-1.5"
            >
              <ShieldCheck className="w-3.5 h-3.5 text-cobalt" aria-hidden="true" />
              {verifying ? 'Verifying…' : 'Verify Seal Integrity'}
            </button>
            <button
              type="button"
              onClick={handleDownloadCertificate}
              className="nv-btn h-9 px-3 rounded-md border border-black/20 bg-surface text-xs font-medium text-ink hover:bg-stone inline-flex items-center gap-1.5"
            >
              <Download className="w-3.5 h-3.5 text-cobalt" aria-hidden="true" />
              Download Certificate
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
