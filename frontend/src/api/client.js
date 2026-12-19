/**
 * NyayaVoice REST API client targeting FastAPI routes via Vite relative proxy.
 * Routes match backend/main.py and backend/schemas.py strictly.
 */

async function parseJsonOrThrow(response) {
  const contentType = response.headers.get('content-type') || '';
  let payload = null;
  if (contentType.includes('application/json')) {
    payload = await response.json();
  } else {
    const text = await response.text();
    payload = { detail: text || response.statusText };
  }

  if (!response.ok) {
    const message =
      (payload && (payload.detail || payload.message)) ||
      `Request failed (${response.status})`;
    const error = new Error(typeof message === 'string' ? message : JSON.stringify(message));
    error.status = response.status;
    error.payload = payload;
    throw error;
  }
  return payload;
}

export const AUTHORITY_SESSION_KEY = 'nyayavoice_authority_unlocked';
export const AUTHORITY_PASSCODE_KEY = 'nyayavoice_authority_passcode';

export function setAuthoritySessionPasscode(passcode) {
  if (typeof window === 'undefined') return;
  if (passcode) {
    window.sessionStorage.setItem(AUTHORITY_PASSCODE_KEY, String(passcode));
  } else {
    window.sessionStorage.removeItem(AUTHORITY_PASSCODE_KEY);
  }
}

export function clearAuthoritySessionPasscode() {
  if (typeof window === 'undefined') return;
  window.sessionStorage.removeItem(AUTHORITY_PASSCODE_KEY);
}

export function getAuthorityAuthHeaders() {
  if (typeof window === 'undefined') return {};
  const passcode = window.sessionStorage.getItem(AUTHORITY_PASSCODE_KEY);
  if (!passcode) return {};
  return { 'X-Authority-Passcode': passcode };
}

export async function fetchHealth() {
  const res = await fetch('/health');
  return parseJsonOrThrow(res);
}

export async function fetchPublicCaseStatus(complaintId) {
  const res = await fetch(
    `/api/complaints/${encodeURIComponent(complaintId)}/public-status`
  );
  return parseJsonOrThrow(res);
}

export async function fetchComplaints({ track = '', status = '', limit = 100, offset = 0 } = {}) {
  const params = new URLSearchParams();
  if (track) params.set('track', track);
  if (status) params.set('status', status);
  params.set('limit', String(limit));
  params.set('offset', String(offset));
  const res = await fetch(`/api/complaints?${params.toString()}`, {
    headers: getAuthorityAuthHeaders(),
  });
  return parseJsonOrThrow(res);
}

export async function fetchComplaintDetail(complaintId) {
  const res = await fetch(`/api/complaints/${encodeURIComponent(complaintId)}`, {
    headers: getAuthorityAuthHeaders(),
  });
  return parseJsonOrThrow(res);
}

export async function createComplaint({
  audioFile = null,
  text = '',
  language = 'auto',
  sourceDevice = 'web-mic',
  informantName = '',
  isWomanVictim = false,
  isEfirSigned = false,
  trackOverride = '',
}) {
  const formData = new FormData();

  // When submitting recorded or sample audio, attach `audio` (File/Blob with filename)
  // and omit `text` so backend ASR/MOCK_ASR runs cleanly.
  if (audioFile) {
    formData.append('audio', audioFile, audioFile.name || 'complaint_audio.webm');
  } else if (text && text.trim()) {
    formData.append('text', text.trim());
  }

  formData.append('language', language || 'auto');
  formData.append('source_device', sourceDevice || 'web-mic');
  if (informantName && informantName.trim()) {
    formData.append('informant_name', informantName.trim());
  }
  formData.append('is_woman_victim', isWomanVictim ? 'true' : 'false');
  formData.append('is_efir_signed', isEfirSigned ? 'true' : 'false');
  if (trackOverride) {
    formData.append('track_override', trackOverride);
  }

  const res = await fetch('/api/complaints', {
    method: 'POST',
    body: formData,
  });
  return parseJsonOrThrow(res);
}

export async function signComplaint(complaintId, { informantName = '', signatureMethod = 'aadhaar_esign_mock' } = {}) {
  const body = {
    signature_method: signatureMethod,
  };
  if (informantName && informantName.trim()) {
    body.informant_name = informantName.trim();
  }
  const res = await fetch(`/api/complaints/${encodeURIComponent(complaintId)}/sign`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  return parseJsonOrThrow(res);
}

export async function transitionComplaint(
  complaintId,
  { targetStatus, actor = 'authority_officer', reason = 'Statutory workflow transition', dspApproved = false, officerRefused = false }
) {
  const res = await fetch(`/api/complaints/${encodeURIComponent(complaintId)}/transition`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...getAuthorityAuthHeaders() },
    body: JSON.stringify({
      target_status: targetStatus,
      actor,
      reason,
      dsp_approved: Boolean(dspApproved),
      officer_refused: Boolean(officerRefused),
    }),
  });
  return parseJsonOrThrow(res);
}

export async function tickSla({ hoursElapsed = 0, complaintId = null } = {}) {
  const body = {
    hours_elapsed: Math.max(0, Number(hoursElapsed) || 0),
  };
  if (complaintId) {
    body.complaint_id = complaintId;
  }
  const res = await fetch('/api/sla/tick', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...getAuthorityAuthHeaders() },
    body: JSON.stringify(body),
  });
  return parseJsonOrThrow(res);
}

export async function verifyForensics(complaintId, expectedHash = '') {
  const params = new URLSearchParams();
  if (expectedHash && expectedHash.trim()) {
    params.set('expected_hash', expectedHash.trim());
  }
  const qs = params.toString();
  const url = `/api/complaints/${encodeURIComponent(complaintId)}/forensics${qs ? `?${qs}` : ''}`;
  const res = await fetch(url, {
    headers: getAuthorityAuthHeaders(),
  });
  return parseJsonOrThrow(res);
}

export async function fetchSampleManifest() {
  const res = await fetch('/sample_audio/manifest.json', { cache: 'no-store' });
  if (!res.ok) {
    return [];
  }
  const data = await res.json();
  return Array.isArray(data) ? data : [];
}
