export const LANGUAGES = [
  { code: 'auto', label: 'Auto', native: 'Auto', short: 'AUTO', sampleLine: 'Speak naturally in any supported language' },
  { code: 'en', label: 'English', native: 'English', short: 'EN', sampleLine: '“Yesterday night near MG Road Metro Station, my phone was snatched…”' },
  { code: 'hi', label: 'Hindi', native: 'हिन्दी', short: 'HI', sampleLine: '“मेरे कार्यालय में वरिष्ठ प्रबंधक पिछले दो सप्ताह से अनुचित व्यवहार कर रहे हैं…”' },
  { code: 'kn', label: 'Kannada', native: 'ಕನ್ನಡ', short: 'KN', sampleLine: '“ಹಾಸ್ಟೆಲ್ ರೂಮ್ 204 ರಲ್ಲಿ ಹಿರಿಯ ವಿದ್ಯಾರ್ಥಿಗಳು ನನ್ನನ್ನು ರಾತ್ರಿ ರ್ಯಾಗಿಂಗ್ ಮಾಡಿದ್ದಾರೆ…”' },
  { code: 'ta', label: 'Tamil', native: 'தமிழ்', short: 'TA', sampleLine: '“நேற்று இரவு என் வீட்டில் திருட்டு நடந்தது, நகை மற்றும் பணம் திருடப்பட்டது…”' },
  { code: 'te', label: 'Telugu', native: 'తెలుగు', short: 'TE', sampleLine: '“నా కార్యాలయంలో మేనేజర్ నన్ను వేధిస్తున్నారు మరియు బెదిరిస్తున్నారు…”' },
  { code: 'ml', label: 'Malayalam', native: 'മലയാളം', short: 'ML', sampleLine: '“കോളേജ് ഹോസ്റ്റലിൽ സീനിയർ വിദ്യാർത്ഥികൾ എന്നെ റാഗിംഗ് ചെയ്തു…”' },
];

export const LANGUAGE_MAP = Object.fromEntries(LANGUAGES.map((l) => [l.code, l]));

export const TRACK_META = {
  BNSS_EFIR: {
    code: 'BNSS_EFIR',
    label: 'Police Zero FIR Protection',
    shortLabel: 'BNSS Zero FIR',
    statute: 'BNSS Sec. 173',
    fullStatute: 'Bharatiya Nagarik Suraksha Sanhita, 2023 — Sec. 173',
    badgeClass: 'bg-cobalt-soft text-cobalt border-cobalt/25',
  },
  POSH: {
    code: 'POSH',
    label: 'Confidential Workplace Protection',
    shortLabel: 'POSH Act 2013',
    statute: 'POSH Act, 2013',
    fullStatute: 'Sexual Harassment of Women at Workplace Act, 2013',
    badgeClass: 'bg-amber-50 text-statute-amber border-amber-300/80',
  },
  RAGGING: {
    code: 'RAGGING',
    label: 'Urgent Campus Anti-Ragging Protection',
    shortLabel: 'UGC Anti-Ragging',
    statute: 'UGC Reg. 2009',
    fullStatute: 'UGC Anti-Ragging Regulations, 2009',
    badgeClass: 'bg-red-50 text-statute-crimson border-red-300/80',
  },
};

export const STATUS_META = {
  DRAFT_UNSIGNED: {
    label: 'Awaiting Signature',
    badgeClass: 'bg-amber-50 text-statute-amber border-amber-300',
    dotClass: 'bg-amber-500',
    category: 'active',
  },
  REGISTERED: {
    label: 'Registered · Active SLA',
    badgeClass: 'bg-emerald-50 text-statute-emerald border-emerald-300',
    dotClass: 'bg-emerald-600',
    category: 'active',
  },
  PRELIM_ENQUIRY_14D: {
    label: '14-Day DSP Enquiry',
    badgeClass: 'bg-cobalt-soft text-cobalt border-cobalt/30',
    dotClass: 'bg-cobalt',
    category: 'active',
  },
  ESCALATED_L2: {
    label: 'Escalated (SLA Breach)',
    badgeClass: 'bg-red-50 text-statute-crimson border-red-300',
    dotClass: 'bg-red-600',
    category: 'breached',
  },
  ESCALATED_SP: {
    label: 'Escalated to SP',
    badgeClass: 'bg-red-100 text-statute-crimson border-red-400',
    dotClass: 'bg-red-700',
    category: 'breached',
  },
  SIGNATURE_EXPIRED: {
    label: '72h Signature Expired',
    badgeClass: 'bg-red-50 text-statute-crimson border-red-300',
    dotClass: 'bg-red-600',
    category: 'breached',
  },
  RESOLVED: {
    label: 'Resolved',
    badgeClass: 'bg-slate-100 text-statute-slate border-slate-300',
    dotClass: 'bg-slate-400',
    category: 'resolved',
  },
};

export function getCitizenStatusLabel(status, track) {
  switch (status) {
    case 'DRAFT_UNSIGNED':
      return 'Waiting for your signature (72-hour window)';
    case 'REGISTERED':
      if (track === 'POSH') {
        return 'Received · Confidential committee review (90-day limit)';
      }
      return 'Received · Action due within 24 hours';
    case 'PRELIM_ENQUIRY_14D':
      return 'Under Investigation (14-day review)';
    case 'ESCALATED_L2':
      return 'Escalated for Urgent Action';
    case 'ESCALATED_SP':
      return 'Escalated to Superintendent of Police';
    case 'SIGNATURE_EXPIRED':
      return '72-hour signature window expired';
    case 'RESOLVED':
      return 'Resolved';
    default:
      return STATUS_META[status]?.label || status;
  }
}

export function getCitizenNextSteps(status, track) {
  if (track === 'POSH') {
    return [
      'Your identity and personal details stay strictly masked under POSH Section 16.',
      'The Internal Complaints Committee must send notice within 7 days and complete review within 90 days.',
      'If deadlines are missed, your case automatically escalates for supervisory action.',
    ];
  }
  if (track === 'RAGGING') {
    return [
      'Your institution must initiate an immediate Anti-Ragging Squad check and file a police FIR within 24 hours.',
      'Your personal details remain shielded while the Anti-Ragging Committee takes protective steps.',
      'If the 24-hour FIR deadline is missed, the case escalates automatically.',
    ];
  }
  if (status === 'DRAFT_UNSIGNED') {
    return [
      'Hold the “Sign & File e-FIR” button below within 72 hours so this becomes an active Zero FIR.',
      'Once signed, police action or transfer begins within 24 hours regardless of station boundaries.',
      'Your voice recording remains sealed with a tamper-evident BSA Sec. 63(4) certificate.',
    ];
  }
  return [
    'Your Zero FIR is registered and routed for police action within 24 hours regardless of jurisdiction.',
    'If an officer refuses to act, the case escalates directly to the Superintendent of Police.',
    'Use your Case Reference ID anytime to follow progress from review to resolution.',
  ];
}

const SAVED_CASES_KEY = 'nyayavoice_saved_cases_v1';

export function getSavedDeviceCases() {
  if (typeof window === 'undefined') return [];
  try {
    const raw = window.localStorage.getItem(SAVED_CASES_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export function saveDeviceCase(entry) {
  if (typeof window === 'undefined' || !entry?.id) return;
  try {
    const existing = getSavedDeviceCases().filter((item) => item.id !== entry.id);
    const next = [
      {
        id: entry.id,
        track: entry.track || '',
        savedAt: entry.savedAt || new Date().toISOString(),
      },
      ...existing,
    ].slice(0, 15);
    window.localStorage.setItem(SAVED_CASES_KEY, JSON.stringify(next));
  } catch {
    // Ignore storage quota errors
  }
}

export function clearSavedDeviceCases() {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.removeItem(SAVED_CASES_KEY);
  } catch {
    // Ignore
  }
}

const UTC_DATE_FMT = new Intl.DateTimeFormat('en-GB', {
  year: 'numeric',
  month: 'short',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  hour12: false,
  timeZone: 'UTC',
});

const LOCAL_SHORT_FMT = new Intl.DateTimeFormat(undefined, {
  month: 'short',
  day: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
});

const NUM_FMT = new Intl.NumberFormat();

export function formatNumber(n) {
  return NUM_FMT.format(Number(n) || 0);
}

export function parseUtcDate(value) {
  if (!value) return null;
  if (value instanceof Date) return value;
  const str = String(value).trim();
  if (!str) return null;
  const hasTz = /Z$|[+-]\d{2}:\d{2}$/.test(str);
  const parsed = new Date(hasTz ? str : `${str}Z`);
  return Number.isNaN(parsed.getTime()) ? null : parsed;
}

export function formatUtcTimestamp(value) {
  const dt = parseUtcDate(value);
  if (!dt) return '—';
  return `${UTC_DATE_FMT.format(dt)} UTC`;
}

export function formatReadableDate(value) {
  const dt = parseUtcDate(value);
  if (!dt) return '—';
  return LOCAL_SHORT_FMT.format(dt);
}

export function computeSlaCountdown(complaint) {
  if (!complaint) return { label: '—', breached: false, ratio: 0, urgency: 'normal' };
  const status = complaint.status;
  if (status === 'RESOLVED') {
    return { label: 'Resolved', breached: false, ratio: 1, urgency: 'resolved' };
  }
  if (status === 'SIGNATURE_EXPIRED' || status === 'ESCALATED_L2' || status === 'ESCALATED_SP') {
    return { label: 'Breached / Escalated', breached: true, ratio: 1, urgency: 'critical' };
  }

  const created = parseUtcDate(complaint.created_at);
  const due =
    status === 'DRAFT_UNSIGNED' && complaint.signature_deadline_at
      ? parseUtcDate(complaint.signature_deadline_at)
      : parseUtcDate(complaint.sla_deadline_at);

  if (!created || !due) {
    return { label: 'Within SLA', breached: false, ratio: 0.1, urgency: 'normal' };
  }

  const simHours = Number(complaint.simulated_hours_elapsed || 0);
  const simNowMs = created.getTime() + simHours * 3600 * 1000;
  const effectiveNowMs = simHours === 0 ? Math.max(Date.now(), simNowMs) : simNowMs;

  const remainingMs = due.getTime() - effectiveNowMs;
  const totalWindowMs = Math.max(3600 * 1000, due.getTime() - created.getTime());
  const ratio = Math.min(1, Math.max(0, 1 - remainingMs / totalWindowMs));

  if (remainingMs <= 0) {
    const overdueH = Math.abs(remainingMs) / (3600 * 1000);
    return {
      label: overdueH >= 24 ? `Overdue ${(overdueH / 24).toFixed(1)}d` : `Overdue ${overdueH.toFixed(1)}h`,
      breached: true,
      ratio: 1,
      urgency: 'critical',
    };
  }

  const remHours = remainingMs / (3600 * 1000);
  const urgency = remHours <= 12 ? 'warning' : 'normal';
  if (remHours >= 48) {
    const days = Math.floor(remHours / 24);
    const hrs = Math.round(remHours % 24);
    return { label: `${days}d ${hrs}h left`, breached: false, ratio, urgency };
  }
  const hrs = Math.floor(remHours);
  const mins = Math.max(0, Math.round((remHours - hrs) * 60));
  return { label: `${hrs}h ${mins}m left`, breached: false, ratio, urgency };
}

export function getBreachNotice(complaint) {
  if (!complaint) return null;
  const { status, statutory_track: track, simulated_hours_elapsed: simH } = complaint;

  if (status === 'ESCALATED_SP') {
    return {
      severity: 'critical',
      section: 'BNSS Section 173(4)',
      title: 'Refusal Escalated to Superintendent of Police',
      detail:
        'Because the station officer did not record the FIR, the case and sealed audio hash have been escalated directly to the Superintendent of Police under BNSS Sec. 173(4).',
    };
  }
  if (status === 'SIGNATURE_EXPIRED') {
    return {
      severity: 'critical',
      section: 'BNSS Section 173(1)(ii)',
      title: '72-Hour Signature Window Expired',
      detail: `The electronic complaint remained unsigned past the 72-hour statutory window (simulated elapsed: ${Number(simH || 0).toFixed(1)}h).`,
    };
  }
  if (status === 'ESCALATED_L2') {
    if (track === 'RAGGING') {
      return {
        severity: 'critical',
        section: 'UGC Anti-Ragging Reg. 6.3 & 7',
        title: '24-Hour Mandatory Police FIR SLA Breached',
        detail:
          'Institutional action exceeded the mandatory 24-hour window to register a police FIR. Escalated to District & UGC oversight.',
      };
    }
    if (track === 'POSH') {
      return {
        severity: 'critical',
        section: 'POSH Act, 2013 — Section 11(4)',
        title: '90-Day ICC Inquiry Limit Breached',
        detail:
          'Internal Complaints Committee proceedings exceeded the 90-day statutory cap. Escalated to District Officer oversight with Sec. 16 confidentiality preserved.',
      };
    }
    return {
      severity: 'critical',
      section: 'BNSS Section 173(1) / 173(3)',
      title: 'Statutory Investigation SLA Breached',
      detail:
        'Case exceeded either the 24-hour Zero FIR transfer window or the 14-day DSP preliminary enquiry cap and has been escalated.',
    };
  }
  return null;
}

export function getCitizenCaseSteps(status) {
  const steps = [
    { key: 'submitted', label: 'Submitted' },
    { key: 'registered', label: 'Received & Registered' },
    { key: 'investigation', label: 'Under Investigation' },
    { key: 'escalated', label: 'Escalated for Urgent Action' },
    { key: 'resolved', label: 'Resolved' },
  ];

  let activeIndex = 0;
  let note = 'Submitted — awaiting your signature.';
  let isAlert = false;

  switch (status) {
    case 'DRAFT_UNSIGNED':
      activeIndex = 0;
      note = 'Submitted — awaiting your signature within the 72-hour window.';
      break;
    case 'REGISTERED':
      activeIndex = 1;
      note = 'Received & Registered — authority reviewing within statutory timelines.';
      break;
    case 'PRELIM_ENQUIRY_14D':
      activeIndex = 2;
      note = 'Under Investigation — 14-day preliminary enquiry is underway.';
      break;
    case 'ESCALATED_L2':
      activeIndex = 3;
      isAlert = true;
      note = 'Escalated for Urgent Action — statutory deadline passed and senior oversight notified.';
      break;
    case 'ESCALATED_SP':
      activeIndex = 3;
      isAlert = true;
      note = 'Escalated for Urgent Action — Superintendent of Police notified under BNSS Sec. 173(4).';
      break;
    case 'SIGNATURE_EXPIRED':
      activeIndex = 3;
      isAlert = true;
      note = 'Escalated for Urgent Action — the 72-hour signature window expired before confirmation.';
      break;
    case 'RESOLVED':
      activeIndex = 4;
      note = 'Resolved — the authority has completed review and closed this report.';
      break;
    default:
      activeIndex = 1;
  }

  return { steps, activeIndex, note, isAlert };
}

export function highlightRedactions(maskedText) {
  if (!maskedText) return [{ text: '', redacted: false }];
  const parts = String(maskedText).split(/(\[[A-Z_]+_REDACTED\])/g);
  return parts
    .filter((p) => p.length > 0)
    .map((part) => ({
      text: part,
      redacted: /^\[[A-Z_]+_REDACTED\]$/.test(part),
    }));
}

export function formatActionLabel(action) {
  const map = {
    COMPLAINT_CREATED: 'Complaint Recorded & Sealed',
    DEMO_SEEDED: 'Case Seeded',
    EFIR_SIGNED: 'e-FIR Signed by Informant',
    EFIR_SIGNATURE_FAILED: 'Signature Attempt Rejected',
    STATUS_TRANSITION: 'Officer Action Logged',
    SLA_AUTO_TRANSITION: 'Statutory SLA Escalation',
  };
  return map[action] || action;
}

export function formatActorLabel(actor) {
  const map = {
    system_seeder: 'Registry Seed',
    sla_monitor: 'Statutory SLA Monitor',
    dsp_authority: 'Deputy Superintendent of Police',
    sp_office: 'Superintendent of Police Office',
    head_of_institution: 'Head of Institution',
    authority_officer: 'Duty Officer',
    statutory_authority: 'Statutory Authority',
    citizen: 'Informant',
  };
  return map[actor] || actor;
}

export function formatTranslationProviderLabel(provider) {
  if (!provider) return null;
  const key = String(provider).trim().toLowerCase();
  const map = {
    sarvam: 'Sarvam AI',
    'sarvam-ai': 'Sarvam AI',
    sarvam_ai: 'Sarvam AI',
    bhasini: 'Bhasini API',
    'bhasini-api': 'Bhasini API',
    bhasini_api: 'Bhasini API',
    'google-translate': 'Google Translate',
    google_translate: 'Google Translate',
    google: 'Google Translate',
    'deep-translator': 'Google Translate',
    deep_translator: 'Google Translate',
    openvino: 'OpenVINO Local',
    'openvino-local': 'OpenVINO Local',
    openvino_local: 'OpenVINO Local',
    'whisper-local': 'Whisper Local',
    'whisper-fallback': 'Whisper Local',
    'faster-whisper': 'Whisper Local',
    'mock-translator': 'Mock Translator',
    mock_translator: 'Mock Translator',
    mock: 'Mock Translator',
    'passthrough-en': 'Native English',
    passthrough_en: 'Native English',
  };
  if (map[key]) return map[key];
  if (key.includes('sarvam')) return 'Sarvam AI';
  if (key.includes('bhasini')) return 'Bhasini API';
  if (key.includes('google') || key.includes('deep')) return 'Google Translate';
  if (key.includes('openvino')) return 'OpenVINO Local';
  if (key.includes('mock')) return 'Mock Translator';
  if (key.includes('whisper')) return 'Whisper Local';
  if (key.includes('passthrough')) return 'Native English';
  return provider;
}

export function buildEscalationDossier(summary, detail, format = 'md') {
  if (!summary || !detail) return '';
  const breach = getBreachNotice(summary);
  const trackMeta = TRACK_META[summary.statutory_track];
  const simH = Number(summary.simulated_hours_elapsed || 0);
  const sectionsList = (detail.matched_sections || []).map((s) => `- ${s}`).join('\n');
  const logsList = (detail.audit_logs || [])
    .map(
      (log) =>
        `- [${formatUtcTimestamp(log.timestamp)}] ${formatActionLabel(log.action)} — ${formatActorLabel(log.actor)}` +
        (log.from_status || log.to_status
          ? ` (${log.from_status || 'INIT'} -> ${log.to_status || '—'})`
          : '')
    )
    .join('\n');

  if (format === 'md') {
    return [
      `# NyayaVoice Statutory Escalation Dossier — ${summary.id}`,
      '',
      `- **Protection Track:** ${trackMeta?.fullStatute || summary.statutory_track}`,
      `- **Status:** \`${summary.status}\``,
      `- **Language:** \`${summary.detected_language}\``,
      `- **Filed At (UTC):** ${formatUtcTimestamp(summary.created_at)}`,
      `- **Simulated Elapsed Time:** ${simH.toFixed(1)}h`,
      `- **BSA Sec. 63(4)(c) Audio SHA-256:** \`${summary.audio_sha256 || 'TEXT_ONLY_INTAKE'}\``,
      breach ? `\n> **STATUTORY BREACH (${breach.section}):** ${breach.title} — ${breach.detail}` : '',
      '',
      '## Legal Draft & Statutory Mandate',
      '```text',
      detail.legal_draft || '',
      '```',
      '',
      '## Applicable Legal Provisions',
      sectionsList || '- None recorded',
      '',
      '## Immutable Audit Timeline',
      logsList || '- No audit entries',
    ]
      .filter(Boolean)
      .join('\n');
  }

  return [
    `NYAYAVOICE STATUTORY ESCALATION DOSSIER — ${summary.id}`,
    '='.repeat(64),
    `Protection Track : ${trackMeta?.fullStatute || summary.statutory_track}`,
    `Status           : ${summary.status}`,
    `Language         : ${summary.detected_language}`,
    `Filed At (UTC)   : ${formatUtcTimestamp(summary.created_at)}`,
    `Elapsed Sim Clock: ${simH.toFixed(1)}h`,
    `BSA SHA-256      : ${summary.audio_sha256 || 'TEXT_ONLY_INTAKE'}`,
    breach ? `\nSTATUTORY BREACH [${breach.section}]: ${breach.title}\n${breach.detail}` : '',
    '\n--- LEGAL DRAFT ---\n',
    detail.legal_draft || '',
    '\n--- APPLICABLE PROVISIONS ---\n',
    sectionsList || 'None',
    '\n--- IMMUTABLE AUDIT TIMELINE ---\n',
    logsList || 'None',
  ]
    .filter(Boolean)
    .join('\n');
}
