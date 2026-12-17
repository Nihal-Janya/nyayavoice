import React, { useEffect, useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import { FileSignature, ShieldCheck, X } from 'lucide-react';
import { formatUtcTimestamp } from '../utils/statutes';

export default function SignEfirModal({ complaint, detail, onClose, onConfirm, busy }) {
  const shouldReduceMotion = useReducedMotion();
  const [informantName, setInformantName] = useState(detail?.informant_name || '');
  const [signatureMethod, setSignatureMethod] = useState('aadhaar_esign_mock');
  const [error, setError] = useState('');

  useEffect(() => {
    setInformantName(detail?.informant_name || '');
    setError('');
  }, [complaint?.id, detail?.informant_name]);

  useEffect(() => {
    if (!complaint) return;
    const onKeyDown = (e) => {
      if (e.key === 'Escape') onClose?.();
    };
    document.addEventListener('keydown', onKeyDown);
    return () => document.removeEventListener('keydown', onKeyDown);
  }, [complaint, onClose]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    try {
      await onConfirm(complaint.id, {
        informantName: informantName.trim(),
        signatureMethod,
      });
      onClose();
    } catch (err) {
      setError(err.message || 'Unable to verify signature right now.');
    }
  };

  return (
    <AnimatePresence>
      {complaint && (
        <motion.div
          role="dialog"
          aria-modal="true"
          aria-labelledby="sign-efir-title"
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
            className="bg-surface border border-black/20 rounded-xl max-w-lg w-full p-6 shadow-xl nv-overscroll-contain"
          >
            <div className="flex items-start justify-between gap-4 border-b border-black/10 pb-4">
              <div className="flex items-center gap-3">
                <div className="w-9 h-9 rounded-lg bg-cobalt-soft text-cobalt flex items-center justify-center">
                  <FileSignature className="w-5 h-5" aria-hidden="true" />
                </div>
                <div>
                  <h3 id="sign-efir-title" className="font-serif text-xl font-semibold text-ink">
                    Sign &amp; Register Complaint
                  </h3>
                  <p translate="no" className="text-xs font-mono text-muted">
                    {complaint.id} · BNSS Sec. 173(1)
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={onClose}
                aria-label="Close signature dialog"
                className="p-1.5 rounded-md text-muted hover:text-ink hover:bg-stone"
              >
                <X className="w-4 h-4" aria-hidden="true" />
              </button>
            </div>

            <form onSubmit={handleSubmit} className="mt-4 space-y-4">
              <div className="rounded-lg bg-paper border border-black/10 p-3.5 text-xs text-ink space-y-1">
                <p className="font-medium">72-Hour Verification Window</p>
                <p className="text-muted">
                  Under BNSS Sec. 173(1)(ii), adding your signature registers this information as an official Zero FIR.
                </p>
                <p className="text-muted pt-0.5">
                  Signature deadline:{' '}
                  <span className="font-mono text-ink tabular-nums">
                    {formatUtcTimestamp(complaint.signature_deadline_at)}
                  </span>
                </p>
              </div>

              <div>
                <label htmlFor="sign-informant-name" className="block text-sm font-medium text-ink mb-1">
                  Your Full Name
                </label>
                <input
                  id="sign-informant-name"
                  type="text"
                  name="informantName"
                  autoComplete="name"
                  value={informantName}
                  onChange={(e) => setInformantName(e.target.value)}
                  placeholder="Enter your name to attach signature…"
                  className="w-full h-11 px-3 rounded-md border border-black/20 bg-surface text-sm text-ink focus:border-cobalt focus:outline-none"
                />
              </div>

              <div>
                <label htmlFor="sign-method" className="block text-sm font-medium text-ink mb-1">
                  Verification Method
                </label>
                <select
                  id="sign-method"
                  value={signatureMethod}
                  onChange={(e) => setSignatureMethod(e.target.value)}
                  className="w-full h-11 px-3 rounded-md border border-black/20 bg-surface text-sm text-ink focus:border-cobalt focus:outline-none"
                >
                  <option value="aadhaar_esign_mock">Aadhaar e-Sign</option>
                  <option value="otp_verified_portal">Registered Mobile OTP</option>
                  <option value="kiosk_biometric">Kiosk Biometric Verification</option>
                </select>
              </div>

              {error && (
                <div role="alert" className="rounded-md bg-red-50 border border-red-300 px-3 py-2 text-xs text-statute-crimson">
                  {error}
                </div>
              )}

              <div className="flex items-center justify-end gap-3 pt-2 border-t border-black/10">
                <button
                  type="button"
                  onClick={onClose}
                  disabled={busy}
                  className="nv-btn h-11 px-4 rounded-md border border-black/20 bg-surface text-sm font-medium text-ink hover:bg-stone"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={busy}
                  className="nv-btn h-11 px-5 rounded-md bg-cobalt text-white text-sm font-medium hover:bg-cobalt-hover disabled:opacity-60 inline-flex items-center gap-2"
                >
                  <ShieldCheck className="w-4 h-4" aria-hidden="true" />
                  {busy ? 'Registering…' : 'Sign & Submit Complaint'}
                </button>
              </div>
            </form>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
