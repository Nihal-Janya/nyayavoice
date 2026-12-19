import React, { useCallback, useEffect, useState } from 'react';
import { AnimatePresence, MotionConfig } from 'motion/react';
import { Check, ChevronDown, Scale, SlidersHorizontal } from 'lucide-react';
import { Toaster, toast } from 'sonner';
import {
  AUTHORITY_SESSION_KEY,
  clearAuthoritySessionPasscode,
  fetchComplaintDetail,
  fetchComplaints,
  signComplaint,
} from './api/client';
import AuthorityPortal from './components/AuthorityPortal';
import CitizenView from './components/CitizenView';
import DemoSimulationBar from './components/DemoSimulationBar';
import LandingView from './components/LandingView';
import OriginMenu from './components/motion/OriginMenu';
import PillTabs from './components/motion/PillTabs';
import SearchExpand from './components/motion/SearchExpand';
import SignEfirModal from './components/SignEfirModal';
import TrackCaseModal from './components/TrackCaseModal';
import { saveDeviceCase } from './utils/statutes';

const NAV_TABS = [
  { id: 'home', label: 'Home' },
  { id: 'report', label: 'File Report' },
  { id: 'authority', label: 'Authority' },
];

export default function App() {
  const [view, setView] = useState('home'); // 'home' | 'report' | 'authority'
  const [demoMode, setDemoMode] = useState(false); // OFF by default

  const [authorityUnlocked, setAuthorityUnlocked] = useState(() => {
    if (typeof window === 'undefined') return false;
    return window.sessionStorage.getItem(AUTHORITY_SESSION_KEY) === '1';
  });

  const [complaints, setComplaints] = useState([]);
  const [loadingList, setLoadingList] = useState(false);
  const [apiError, setApiError] = useState('');

  // File Report state
  const [preferredLanguage, setPreferredLanguage] = useState('auto');
  const [loadedDemoSample, setLoadedDemoSample] = useState(null);
  const [citizenSubmittedDetail, setCitizenSubmittedDetail] = useState(null);

  // Authority Portal master-detail state
  const [selectedId, setSelectedId] = useState('');
  const [authorityDetail, setAuthorityDetail] = useState(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  // Header quick Track Case search + modals
  const [headerTrackQuery, setHeaderTrackQuery] = useState('');
  const [signModalComplaint, setSignModalComplaint] = useState(null);
  const [signBusy, setSignBusy] = useState(false);
  const [trackModalOpen, setTrackModalOpen] = useState(false);
  const [trackInitialId, setTrackInitialId] = useState('');

  const loadAuthorityDetail = useCallback(async (id) => {
    if (!id) {
      setAuthorityDetail(null);
      return;
    }
    setLoadingDetail(true);
    try {
      const detail = await fetchComplaintDetail(id);
      setAuthorityDetail(detail);
      setSelectedId(id);
    } catch {
      setAuthorityDetail(null);
    } finally {
      setLoadingDetail(false);
    }
  }, []);

  // STRICT PRIVACY GATE: only fetch GET /api/complaints when on Authority AND unlocked
  const refreshComplaints = useCallback(
    async (preferredId = '') => {
      if (!authorityUnlocked) return;
      setLoadingList(true);
      setApiError('');
      try {
        const listData = await fetchComplaints({ limit: 100 });
        const items = listData.items || [];
        setComplaints(items);

        const targetId =
          preferredId ||
          (selectedId && items.some((c) => c.id === selectedId)
            ? selectedId
            : items[0]?.id || '');

        if (targetId) {
          await loadAuthorityDetail(targetId);
        } else {
          setSelectedId('');
          setAuthorityDetail(null);
        }
      } catch (err) {
        setApiError(
          err.message || 'Unable to reach the complaint registry right now.'
        );
      } finally {
        setLoadingList(false);
      }
    },
    [authorityUnlocked, loadAuthorityDetail, selectedId]
  );

  // Fetch complaints ONLY when entering unlocked Authority Portal
  useEffect(() => {
    if (view === 'authority' && authorityUnlocked) {
      refreshComplaints();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [view, authorityUnlocked]);

  const handleUnlockAuthority = () => {
    if (typeof window !== 'undefined') {
      window.sessionStorage.setItem(AUTHORITY_SESSION_KEY, '1');
    }
    setAuthorityUnlocked(true);
  };

  const handleLockAuthority = () => {
    if (typeof window !== 'undefined') {
      window.sessionStorage.removeItem(AUTHORITY_SESSION_KEY);
    }
    clearAuthoritySessionPasscode();
    setAuthorityUnlocked(false);
    setComplaints([]);
    setAuthorityDetail(null);
    setSelectedId('');
  };

  const handleStartReport = (langCode = 'auto') => {
    setPreferredLanguage(langCode || 'auto');
    setView('report');
    window.scrollTo({ top: 0, behavior: 'auto' });
  };

  const handleCitizenSubmitted = async (createdResponse) => {
    if (createdResponse?.complaint?.id) {
      saveDeviceCase({
        id: createdResponse.complaint.id,
        track: createdResponse.complaint.statutory_track,
      });
    }
    setCitizenSubmittedDetail(createdResponse);
    if (view === 'authority' && authorityUnlocked) {
      await refreshComplaints(createdResponse?.complaint?.id || '');
    }
  };

  const handleHoldSignComplaint = async (complaintId) => {
    await signComplaint(complaintId, { signatureMethod: 'aadhaar_esign_mock' });
    const freshDetail = await fetchComplaintDetail(complaintId);
    if (freshDetail?.complaint?.id) {
      saveDeviceCase({
        id: freshDetail.complaint.id,
        track: freshDetail.complaint.statutory_track,
      });
    }
    setCitizenSubmittedDetail(freshDetail);
    toast.success('e-FIR signed and registered under BNSS Sec. 173(1)(ii)');
    if (view === 'authority' && authorityUnlocked) {
      await refreshComplaints(complaintId);
    }
  };

  const handleModalSign = async (complaintId, { informantName, signatureMethod }) => {
    setSignBusy(true);
    try {
      await signComplaint(complaintId, { informantName, signatureMethod });
      const freshDetail = await fetchComplaintDetail(complaintId);
      if (citizenSubmittedDetail?.complaint?.id === complaintId) {
        setCitizenSubmittedDetail(freshDetail);
      }
      toast.success('e-FIR signed and registered');
      if (authorityUnlocked) {
        await refreshComplaints(complaintId);
      }
    } finally {
      setSignBusy(false);
    }
  };

  const handleHeaderTrackSubmit = (query) => {
    setTrackInitialId((query || '').trim());
    setTrackModalOpen(true);
  };

  const activeAuthoritySummary =
    authorityDetail?.complaint || complaints.find((c) => c.id === selectedId) || null;

  return (
    <MotionConfig reducedMotion="user">
      <div className="min-h-screen flex flex-col bg-paper text-ink">
        <a className="skip-link" href="#main-content">
          Skip to content
        </a>

        {/* Minimal Sticky Header */}
        <header className="sticky top-0 z-30 bg-surface/95 backdrop-blur-sm border-b border-black/10">
          <div className="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-3">
            {/* Left: Editorial Wordmark */}
            <button
              type="button"
              onClick={() => setView('home')}
              className="flex items-center gap-2.5 text-left shrink-0"
            >
              <div className="w-8 h-8 rounded-lg bg-cobalt text-white flex items-center justify-center">
                <Scale className="w-4 h-4" aria-hidden="true" />
              </div>
              <span translate="no" className="font-serif text-xl font-semibold tracking-tight text-ink">
                NyayaVoice
              </span>
            </button>

            {/* Center: PillTabs Switcher */}
            <div className="hidden md:flex items-center">
              <PillTabs
                layoutGroupId="primary-nav-tabs"
                ariaLabel="Primary navigation"
                activeId={view}
                onChange={setView}
                tabs={NAV_TABS}
              />
            </div>

            {/* Right: Citizen-safe SearchExpand Track Case + OriginMenu Demo Trigger */}
            <div className="flex items-center gap-2 shrink-0">
              <div className="hidden sm:block">
                <SearchExpand
                  value={headerTrackQuery}
                  onChange={setHeaderTrackQuery}
                  onSubmit={handleHeaderTrackSubmit}
                  placeholder="Enter Case ID…"
                  ariaLabel="Track Case"
                  compactLabel="Track Case"
                  expandedWidth={240}
                />
              </div>

              <OriginMenu
                origin="top right"
                align="right"
                widthClass="w-60"
                trigger={({ open, toggle }) => (
                  <button
                    type="button"
                    aria-haspopup="menu"
                    aria-expanded={open}
                    onClick={toggle}
                    className={`h-9 px-3 rounded-lg border text-xs font-medium transition-colors inline-flex items-center gap-1.5 ${
                      demoMode
                        ? 'border-cobalt bg-cobalt-soft text-cobalt'
                        : 'border-black/15 bg-surface text-muted hover:text-ink hover:bg-stone'
                    }`}
                  >
                    <SlidersHorizontal className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>Demo</span>
                    <ChevronDown className="w-3 h-3" aria-hidden="true" />
                  </button>
                )}
              >
                {({ close }) => (
                  <div className="space-y-0.5 text-xs">
                    <button
                      type="button"
                      role="menuitem"
                      onClick={() => {
                        setDemoMode((prev) => !prev);
                        close();
                      }}
                      className="w-full text-left px-3 py-2 rounded-lg hover:bg-stone text-ink font-medium flex items-center justify-between gap-2"
                    >
                      <span>{demoMode ? 'Disable Demo Mode' : 'Enable Demo Mode'}</span>
                      {demoMode && <Check className="w-3.5 h-3.5 text-cobalt" aria-hidden="true" />}
                    </button>
                    <button
                      type="button"
                      role="menuitem"
                      onClick={() => {
                        setDemoMode(true);
                        setView('report');
                        close();
                      }}
                      className="w-full text-left px-3 py-2 rounded-lg hover:bg-stone text-muted hover:text-ink"
                    >
                      Sample Voice Clips (File Report)
                    </button>
                    <button
                      type="button"
                      role="menuitem"
                      onClick={() => {
                        setDemoMode(true);
                        setView('authority');
                        close();
                      }}
                      className="w-full text-left px-3 py-2 rounded-lg hover:bg-stone text-muted hover:text-ink"
                    >
                      Time-Warp SLA Dock (Authority)
                    </button>
                  </div>
                )}
              </OriginMenu>
            </div>
          </div>

          {/* Compact Mobile Nav */}
          <div className="md:hidden border-t border-black/10 bg-stone px-4 py-2 flex justify-center">
            <PillTabs
              layoutGroupId="mobile-nav-tabs"
              size="sm"
              ariaLabel="Mobile navigation"
              activeId={view}
              onChange={setView}
              tabs={NAV_TABS}
            />
          </div>
        </header>

        {/* Main Content */}
        <main id="main-content" className={`flex-1 ${demoMode && view !== 'home' ? 'pb-24' : ''}`}>
          {view === 'home' && (
            <LandingView
              onStartReport={handleStartReport}
              onExploreAuthority={() => setView('authority')}
            />
          )}

          {view === 'report' && (
            <CitizenView
              initialLanguage={preferredLanguage}
              loadedSample={loadedDemoSample}
              submittedDetail={citizenSubmittedDetail}
              onSubmitted={handleCitizenSubmitted}
              onResetSubmitted={() => setCitizenSubmittedDetail(null)}
              onHoldSignComplaint={handleHoldSignComplaint}
              onOpenTrackModal={(id) => {
                setTrackInitialId(id || '');
                setTrackModalOpen(true);
              }}
            />
          )}

          {view === 'authority' && (
            <AuthorityPortal
              unlocked={authorityUnlocked}
              demoMode={demoMode}
              onUnlock={handleUnlockAuthority}
              onLock={handleLockAuthority}
              complaints={complaints}
              selectedId={selectedId}
              detail={authorityDetail}
              loadingList={loadingList}
              loadingDetail={loadingDetail}
              apiError={apiError}
              onSelectComplaint={loadAuthorityDetail}
              onRefresh={refreshComplaints}
              onOpenSignModal={(c) => setSignModalComplaint(c)}
            />
          )}
        </main>

        {/* Floating Demo Pill (only on File Report, or unlocked Authority, when Demo Mode is ON) */}
        <AnimatePresence>
          {demoMode &&
            (view === 'report' || (view === 'authority' && authorityUnlocked)) && (
              <DemoSimulationBar
                mode={view === 'report' ? 'report' : 'authority'}
                activeComplaint={activeAuthoritySummary}
                onSampleLoadedIntoIntake={(sampleObj) => {
                  setCitizenSubmittedDetail(null);
                  setLoadedDemoSample(sampleObj);
                }}
                onCitizenSampleSubmitted={handleCitizenSubmitted}
                onAuthorityMutated={refreshComplaints}
                onClose={() => setDemoMode(false)}
              />
            )}
        </AnimatePresence>

        {/* Modals */}
        <SignEfirModal
          complaint={signModalComplaint}
          detail={
            citizenSubmittedDetail?.complaint?.id === signModalComplaint?.id
              ? citizenSubmittedDetail
              : authorityDetail?.complaint?.id === signModalComplaint?.id
              ? authorityDetail
              : null
          }
          busy={signBusy}
          onClose={() => setSignModalComplaint(null)}
          onConfirm={handleModalSign}
        />

        <TrackCaseModal
          isOpen={trackModalOpen}
          initialCaseId={trackInitialId}
          onClose={() => setTrackModalOpen(false)}
        />

        {/* Single Root Sonner Toaster */}
        <Toaster position="top-right" richColors />
      </div>
    </MotionConfig>
  );
}
