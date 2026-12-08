import React, { useState, useEffect, useRef } from 'react';
import { Navbar } from './components/Navbar';
import { ProductShowcase } from './components/showcase/ProductShowcase';
import { RegistrationModal } from './components/consultation/RegistrationModal';
import { ReturningVisitorModal } from './components/consultation/ReturningVisitorModal';
import { ConsultationChat } from './components/consultation/ConsultationChat';
import { LogoutModal } from './components/consultation/LogoutModal';
import { StaffDashboard } from './components/dashboard/StaffDashboard';
import { StaffAuthGate } from './components/dashboard/StaffAuthGate';
import { KnowledgeAdmin } from './components/admin/KnowledgeAdmin';
import { InactivityModal } from './components/InactivityModal';
import { MobileUploadPage } from './components/mobile/MobileUploadPage';
import { QrEntryPage } from './components/mobile/QrEntryPage';
import { Product, PublicAccessConfigData, Visitor, VisitorSession } from './types';
import { api } from './services/api';
import { CheckCircle2, QrCode, RefreshCw, X } from 'lucide-react';

export const App: React.FC = () => {
  // Direct mobile QR upload view
  const isMobileUpload = window.location.pathname.includes('/mobile-upload') || 
                         (window.location.search.includes('session_id=') && window.location.search.includes('token='));
  const isQrEntry = window.location.pathname.includes('/qr-entry') ||
                    window.location.search.includes('qr_entry=1');

  const [currentTab, setCurrentTab] = useState<'showcase' | 'consultation' | 'dashboard' | 'knowledge'>('showcase');
  const [activeVisitor, setActiveVisitor] = useState<Visitor | null>(null);
  const [activeSession, setActiveSession] = useState<VisitorSession | null>(null);
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null);
  const [initialGreeting, setInitialGreeting] = useState<string>('');
  // Product-specific chat: a just-created introduction may be spoken once; a product picked
  // before registration opens after it completes.
  const [productIntroId, setProductIntroId] = useState<string>('');
  const pendingProductRef = useRef<Product | null>(null);

  // Modals
  const [isRegisterOpen, setIsRegisterOpen] = useState(false);
  const [isReturningOpen, setIsReturningOpen] = useState(false);
  const [prefillEmail, setPrefillEmail] = useState('');
  const [isAdminSidebarOpen, setIsAdminSidebarOpen] = useState(false);
  const [isStartingAnonymous, setIsStartingAnonymous] = useState(false);
  const [anonymousError, setAnonymousError] = useState<string | null>(null);
  const [qrModalOpen, setQrModalOpen] = useState(false);
  const [qrEntryInfo, setQrEntryInfo] = useState<{
    channel_token: string;
    entry_url: string;
    qr_code_data_url: string;
    registration_mode: string;
    event_name: string;
  } | null>(null);
  const [qrLoading, setQrLoading] = useState(false);
  const [qrStatusText, setQrStatusText] = useState('Waiting for mobile scan...');
  const [publicConfig, setPublicConfig] = useState<PublicAccessConfigData | null>(null);
  const [isLogoutModalOpen, setIsLogoutModalOpen] = useState(false);
  const [logoutNotice, setLogoutNotice] = useState<string | null>(null);

  const idleTimeoutSeconds = publicConfig?.kiosk?.idle_timeout_seconds || 60;
  const idleCountdownDefault = publicConfig?.kiosk?.idle_countdown_seconds || 15;
  const dynamicBrandName = publicConfig?.kiosk?.brand_name || 'CAL SmartAssist';
  const dynamicEventName =
    publicConfig?.event?.name || activeSession?.expo_event_name || 'CALDIM Exhibition';
  const dynamicDayNumber =
    activeSession?.expo_day_number || publicConfig?.event?.current_day_number || 1;

  // Fetch public access configuration, dynamic branding & kiosk timers (H04)
  useEffect(() => {
    api
      .getPublicAccessConfig()
      .then((cfg) => {
        if (cfg) {
          setPublicConfig(cfg);
        }
      })
      .catch(() => {});
  }, []);

  // Restore session from localStorage on initial mount / refresh (Test C)
  useEffect(() => {
    try {
      const savedVisitor = localStorage.getItem('caldim_active_visitor');
      const savedSession = localStorage.getItem('caldim_active_session');
      const savedConvId = localStorage.getItem('caldim_active_conversation_id');
      const savedTab = localStorage.getItem('caldim_active_tab') as any;

      if (savedVisitor && savedSession && savedConvId) {
        const v = JSON.parse(savedVisitor);
        const s = JSON.parse(savedSession);
        setActiveVisitor(v);
        setActiveSession(s);
        setActiveConversationId(savedConvId);
        api.setSessionToken(s.session_token || null);
        if (savedTab && ['showcase', 'consultation', 'dashboard', 'knowledge'].includes(savedTab)) {
          setCurrentTab(savedTab);
        } else {
          setCurrentTab('consultation');
        }
      }
    } catch (e) {
      console.error('Failed to restore session from localStorage:', e);
    }
  }, []);

  // Inactivity tracking for public kiosk security
  const [showInactivityWarning, setShowInactivityWarning] = useState(false);
  const [inactivityCountdown, setInactivityCountdown] = useState(15);
  const lastActivityTime = useRef<number>(Date.now());
  const timerRef = useRef<any>(null);

  // Inactivity listener
  useEffect(() => {
    const handleActivity = () => {
      lastActivityTime.current = Date.now();
      if (showInactivityWarning) {
        setShowInactivityWarning(false);
        setInactivityCountdown(idleCountdownDefault);
      }
    };

    window.addEventListener('mousemove', handleActivity);
    window.addEventListener('keydown', handleActivity);
    window.addEventListener('touchstart', handleActivity);
    window.addEventListener('click', handleActivity);

    // Check interval every 2 seconds
    timerRef.current = setInterval(() => {
      if (currentTab === 'consultation' && activeVisitor) {
        const idleSeconds = (Date.now() - lastActivityTime.current) / 1000;
        if (idleSeconds >= idleTimeoutSeconds && !showInactivityWarning) {
          setInactivityCountdown(idleCountdownDefault);
          setShowInactivityWarning(true);
        }
      }
    }, 2000);

    return () => {
      window.removeEventListener('mousemove', handleActivity);
      window.removeEventListener('keydown', handleActivity);
      window.removeEventListener('touchstart', handleActivity);
      window.removeEventListener('click', handleActivity);
      clearInterval(timerRef.current);
    };
  }, [currentTab, activeVisitor, showInactivityWarning, idleTimeoutSeconds, idleCountdownDefault]);

  // Countdown timer when warning modal is open
  useEffect(() => {
    let countdownInterval: any = null;
    if (showInactivityWarning) {
      countdownInterval = setInterval(() => {
        setInactivityCountdown(prev => {
          if (prev <= 1) {
            executeSessionEndAndReset({ closureReason: 'inactivity_timeout' });
            setShowInactivityWarning(false);
            return idleCountdownDefault;
          }
          return prev - 1;
        });
      }, 1000);
    }
    return () => clearInterval(countdownInterval);
  }, [showInactivityWarning, idleCountdownDefault]);

  const executeSessionEndAndReset = async (options?: {
    sendReportEmail?: boolean;
    closureReason?: string;
    skipApiEnd?: boolean;
  }) => {
    let reportStatus: string | undefined;
    if (activeSession && !options?.skipApiEnd) {
      try {
        const res = await api.endSession(activeSession.id, {
          sendReportEmail: options?.sendReportEmail,
          closureReason: options?.closureReason || 'visitor_logout',
        });
        reportStatus = res?.report_status;
      } catch (e) {
        console.error(e);
      }
    }
    setActiveVisitor(null);
    setActiveSession(null);
    setActiveConversationId(null);
    setInitialGreeting('');
    setShowInactivityWarning(false);
    setIsLogoutModalOpen(false);
    setCurrentTab('showcase');
    api.setSessionToken(null);
    try {
      localStorage.removeItem('caldim_active_visitor');
      localStorage.removeItem('caldim_active_session');
      localStorage.removeItem('caldim_active_conversation_id');
      localStorage.removeItem('caldim_active_tab');
    } catch {}
    if (reportStatus === 'queued') {
      setLogoutNotice('Your consultation report has been queued for delivery.');
    } else if (options?.closureReason === 'erasure_requested') {
      setLogoutNotice('Your personal data and uploaded session files have been erased.');
    }
  };

  const handleResetKiosk = async () => {
    if (activeVisitor && activeSession) {
      setIsLogoutModalOpen(true);
      return;
    }
    await executeSessionEndAndReset({ closureReason: 'visitor_logout' });
  };

  const openProductChatForSession = async (product: Product) => {
    const res = await api.openProductChat(product.id);
    setProductIntroId(res.resumed ? '' : res.initial_message?.id || '');
    setActiveConversationId(res.conversation_id);
    setCurrentTab('consultation');
    try {
      localStorage.setItem('caldim_active_conversation_id', res.conversation_id);
      localStorage.setItem('caldim_active_tab', 'consultation');
    } catch {}
  };

  const openPendingProductChat = () => {
    const product = pendingProductRef.current;
    pendingProductRef.current = null;
    if (product) {
      openProductChatForSession(product).catch((err: any) =>
        setAnonymousError(err?.message || 'Unable to open the product chat.'));
    }
  };

  const handleOpenProductChat = async (product: Product) => {
    setAnonymousError(null);
    try {
      if (activeVisitor && activeSession) {
        try {
          await openProductChatForSession(product);
          return;
        } catch (sessionErr: any) {
          const msg = String(sessionErr?.message || '').toLowerCase();
          if (msg.includes('session') || msg.includes('unauthorized') || msg.includes('401') || msg.includes('403')) {
            // Clear stale/expired local session and fall through to create a fresh one.
            await executeSessionEndAndReset({ closureReason: 'visitor_logout' });
          } else {
            throw sessionErr;
          }
        }
      }
      // No session yet: the same entry rules as starting a consultation apply.
      const modeInfo = await api.getActiveAccessMode();
      if (modeInfo.registration_mode === 'registered') {
        pendingProductRef.current = product;
        setIsRegisterOpen(true);
        return;
      }
      const res = await api.startAnonymousSession();
      if (res && res.visitor && res.session) {
        setActiveVisitor(res.visitor);
        setActiveSession(res.session);
        setInitialGreeting(res.greeting || '');
        api.setSessionToken(res.session.session_token || null);
        lastActivityTime.current = Date.now();
        try {
          localStorage.setItem('caldim_active_visitor', JSON.stringify(res.visitor));
          localStorage.setItem('caldim_active_session', JSON.stringify(res.session));
        } catch {}
        await openProductChatForSession(product);
      }
    } catch (err: any) {
      setAnonymousError(err?.message || 'Unable to open the product chat. Please try again.');
    }
  };

  const handleRegistrationSuccess = (
    visitor: Visitor,
    session: VisitorSession,
    conversationId: string,
    greeting: string
  ) => {
    setActiveVisitor(visitor);
    setActiveSession(session);
    setActiveConversationId(conversationId);
    setInitialGreeting(greeting);
    api.setSessionToken(session.session_token || null);
    setCurrentTab('consultation');
    lastActivityTime.current = Date.now();
    try {
      localStorage.setItem('caldim_active_visitor', JSON.stringify(visitor));
      localStorage.setItem('caldim_active_session', JSON.stringify(session));
      localStorage.setItem('caldim_active_conversation_id', conversationId);
      localStorage.setItem('caldim_active_tab', 'consultation');
    } catch {}
    openPendingProductChat();
  };

  const handleReturningSuccess = (
    visitor: Visitor,
    session: VisitorSession,
    activeConversationId: string,
    greeting: string
  ) => {
    setActiveVisitor(visitor);
    setActiveSession(session);
    setActiveConversationId(activeConversationId);
    setInitialGreeting(greeting);
    api.setSessionToken(session.session_token || null);
    setCurrentTab('consultation');
    lastActivityTime.current = Date.now();
    try {
      localStorage.setItem('caldim_active_visitor', JSON.stringify(visitor));
      localStorage.setItem('caldim_active_session', JSON.stringify(session));
      localStorage.setItem('caldim_active_conversation_id', activeConversationId);
      localStorage.setItem('caldim_active_tab', 'consultation');
    } catch {}
    openPendingProductChat();
  };

  const handleConversationChange = (newId: string) => {
    setActiveConversationId(newId);
    try {
      localStorage.setItem('caldim_active_conversation_id', newId);
    } catch {}
  };

  const handleVisitorUpdated = (updatedVisitor: Visitor) => {
    setActiveVisitor(updatedVisitor);
    try {
      localStorage.setItem('caldim_active_visitor', JSON.stringify(updatedVisitor));
    } catch {}
  };

  const handleStartAnonymousConsultation = async () => {
    if (isStartingAnonymous) return;
    setAnonymousError(null);
    setIsStartingAnonymous(true);
    try {
      const modeInfo = await api.getActiveAccessMode();
      if (modeInfo.registration_mode === 'registered') {
        setIsRegisterOpen(true);
        return;
      }
      const res = await api.startAnonymousSession();
      if (res && res.visitor && res.session && res.conversation_id) {
        setActiveVisitor(res.visitor);
        setActiveSession(res.session);
        setActiveConversationId(res.conversation_id);
        setInitialGreeting(res.greeting || '');
        api.setSessionToken(res.session.session_token || null);
        setCurrentTab('consultation');
        lastActivityTime.current = Date.now();
        try {
          localStorage.setItem('caldim_active_visitor', JSON.stringify(res.visitor));
          localStorage.setItem('caldim_active_session', JSON.stringify(res.session));
          localStorage.setItem('caldim_active_conversation_id', res.conversation_id);
          localStorage.setItem('caldim_active_tab', 'consultation');
        } catch {}
      }
    } catch (err: any) {
      setAnonymousError(err?.message || 'Unable to verify visitor access configuration. Please try again.');
    } finally {
      setIsStartingAnonymous(false);
    }
  };

  const handleOpenQrEntryModal = async () => {
    setAnonymousError(null);
    setQrModalOpen(true);
    setQrLoading(true);
    setQrStatusText('Waiting for mobile scan...');
    try {
      const res = await api.createQrEntry();
      setQrEntryInfo(res);
    } catch (err: any) {
      setAnonymousError(err?.message || 'Unable to generate QR entry session.');
      setQrModalOpen(false);
    } finally {
      setQrLoading(false);
    }
  };

  useEffect(() => {
    if (!qrModalOpen || !qrEntryInfo?.channel_token) return;
    const interval = window.setInterval(async () => {
      try {
        const statusRes = await api.getQrEntryStatus(qrEntryInfo.channel_token);
        if (statusRes.status === 'scanned') {
          setQrStatusText('Mobile connected — completing entry...');
        } else if (
          statusRes.status === 'completed' &&
          statusRes.visitor &&
          statusRes.session &&
          statusRes.conversation_id
        ) {
          setQrModalOpen(false);
          setQrEntryInfo(null);
          handleRegistrationSuccess(
            statusRes.visitor,
            statusRes.session,
            statusRes.conversation_id,
            statusRes.greeting || ''
          );
        } else if (statusRes.status === 'expired') {
          setQrStatusText('QR session expired. Please regenerate.');
        }
      } catch {}
    }, 2000);
    return () => window.clearInterval(interval);
  }, [qrModalOpen, qrEntryInfo]);

  const handleTabChange = (tab: 'showcase' | 'consultation' | 'dashboard' | 'knowledge') => {
    if (tab === 'consultation' && !activeVisitor) {
      handleStartAnonymousConsultation();
      return;
    }
    setCurrentTab(tab);
    lastActivityTime.current = Date.now();
    try {
      localStorage.setItem('caldim_active_tab', tab);
    } catch {}
  };

  if (isMobileUpload) {
    return <MobileUploadPage />;
  }

  if (isQrEntry && !(currentTab === 'consultation' && activeVisitor && activeSession && activeConversationId)) {
    return (
      <>
        <QrEntryPage
          onConsultationReady={(visitor, session, convId, greeting) => {
            try {
              window.history.replaceState({}, '', '/');
            } catch {}
            handleRegistrationSuccess(visitor, session, convId, greeting);
          }}
          onOpenReturningModal={() => setIsReturningOpen(true)}
        />
        <ReturningVisitorModal
          isOpen={isReturningOpen}
          onClose={() => setIsReturningOpen(false)}
          onSuccess={(visitor, session, convId, greeting) => {
            try {
              window.history.replaceState({}, '', '/');
            } catch {}
            handleReturningSuccess(visitor, session, convId, greeting);
          }}
          onSwitchToRegister={() => {
            setIsReturningOpen(false);
          }}
        />
      </>
    );
  }

  if (currentTab === 'consultation' && activeVisitor && activeSession && activeConversationId) {
    return (
      <div className="w-screen h-[100dvh] overflow-hidden bg-white text-[#191D1B] flex flex-col font-sans selection:bg-[#126D65] selection:text-white">
        <ConsultationChat
          visitor={activeVisitor}
          session={activeSession}
          conversationId={activeConversationId}
          initialGreeting={initialGreeting}
          expoName={dynamicEventName}
          brandName={dynamicBrandName}
          onResetSession={handleResetKiosk}
          onForceLogoutAfterErasure={() =>
            executeSessionEndAndReset({ closureReason: 'erasure_requested', skipApiEnd: true })
          }
          onSelectTab={handleTabChange}
          onConversationChange={handleConversationChange}
          onVisitorUpdated={handleVisitorUpdated}
          productIntroId={productIntroId}
        />

        {/* Inactivity Prompt */}
        <InactivityModal
          isOpen={showInactivityWarning}
          remainingSeconds={inactivityCountdown}
          onStayActive={() => {
            lastActivityTime.current = Date.now();
            setShowInactivityWarning(false);
            setInactivityCountdown(idleCountdownDefault);
          }}
          onResetNow={() => executeSessionEndAndReset({ closureReason: 'inactivity_timeout' })}
        />

        <LogoutModal
          isOpen={isLogoutModalOpen}
          visitor={activeVisitor}
          onContinueConsultation={() => setIsLogoutModalOpen(false)}
          onConfirmLogout={({ sendReportEmail }) =>
            executeSessionEndAndReset({
              sendReportEmail,
              closureReason: 'visitor_logout',
            })
          }
        />
      </div>
    );
  }

  return (
    <div className={`min-h-screen bg-[#F5F7F5] text-[#191D1B] flex flex-col font-sans selection:bg-[#126D65] selection:text-white ${currentTab === 'dashboard' ? 'h-screen overflow-hidden' : ''}`}>
      {/* Single Global Application Header — hidden on showcase (uses own header) and consultation (uses own unified dark header) */}
      {currentTab !== 'showcase' && (
        <Navbar
          currentTab={currentTab}
          onSelectTab={handleTabChange}
          onResetKiosk={handleResetKiosk}
          activeVisitorName={activeVisitor ? `${activeVisitor.full_name} (${activeVisitor.company_name})` : undefined}
          expoDayNumber={dynamicDayNumber}
          expoName={dynamicEventName}
          isSidebarOpen={isAdminSidebarOpen}
          onToggleSidebar={() => setIsAdminSidebarOpen((o) => !o)}
        />
      )}

      {/* Main Content Area */}
      <main className={`flex-1 w-full mx-auto ${
        currentTab === 'dashboard'
          ? 'w-full min-h-0 flex flex-col overflow-hidden'
          : currentTab === 'consultation'
          ? 'max-w-[1680px] px-2 sm:px-4 py-3 md:py-4'
          : currentTab === 'showcase'
          ? 'w-full'
          : 'max-w-7xl px-4 lg:px-8 py-6 md:py-8'
      }`}>
        {currentTab === 'showcase' && (
          <>
            {logoutNotice && (
              <div className="max-w-7xl mx-auto px-4 pt-3">
                <div className="rounded-lg bg-[#E9F5EE] border border-[#BFE0CF] px-4 py-2.5 text-xs text-[#0B3D2E] flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2 font-medium">
                    <CheckCircle2 className="w-4 h-4 text-[#126D65] shrink-0" />
                    <span>{logoutNotice}</span>
                  </div>
                  <button
                    type="button"
                    onClick={() => setLogoutNotice(null)}
                    className="font-semibold underline cursor-pointer"
                  >
                    Dismiss
                  </button>
                </div>
              </div>
            )}
            {anonymousError && (
              <div className="max-w-7xl mx-auto px-4 pt-3">
                <div className="rounded-lg bg-[#FDF3F2] border border-[#F1B5B2] px-4 py-2.5 text-xs text-[#B94242] flex items-center justify-between gap-2">
                  <span>{anonymousError}</span>
                  <button
                    type="button"
                    onClick={() => setAnonymousError(null)}
                    className="font-semibold underline cursor-pointer"
                  >
                    Dismiss
                  </button>
                </div>
              </div>
            )}
            <ProductShowcase
              onStartConsultation={() => {
                if (activeVisitor) {
                  setCurrentTab('consultation');
                } else {
                  handleStartAnonymousConsultation();
                }
              }}
              onContinuePreviousVisit={async () => {
                try {
                  const modeInfo = await api.getActiveAccessMode();
                  if (modeInfo.registration_mode === 'registered') {
                    setIsRegisterOpen(true);
                    return;
                  }
                } catch {}
                setIsReturningOpen(true);
              }}
              onOpenQrEntry={handleOpenQrEntryModal}
              onSelectTab={handleTabChange}
              onResetKiosk={handleResetKiosk}
              activeVisitorName={
                activeVisitor
                  ? activeVisitor.company_name
                    ? `${activeVisitor.full_name} (${activeVisitor.company_name})`
                    : activeVisitor.full_name
                  : undefined
              }
              expoDayNumber={dynamicDayNumber}
              expoName={dynamicEventName}
              brandName={dynamicBrandName}
              onOpenProductChat={handleOpenProductChat}
            />
          </>
        )}

        {currentTab === 'dashboard' && (
          <StaffAuthGate>
            {() => (
              <StaffDashboard
                isMobileSidebarOpen={isAdminSidebarOpen}
                onCloseMobileSidebar={() => setIsAdminSidebarOpen(false)}
                onNavigateShowcase={() => handleTabChange('showcase')}
              />
            )}
          </StaffAuthGate>
        )}

        {currentTab === 'knowledge' && (
          <StaffAuthGate>
            {() => <KnowledgeAdmin />}
          </StaffAuthGate>
        )}
      </main>

      {/* Footer — hidden on showcase and full-viewport Command Center */}
      {currentTab !== 'showcase' && currentTab !== 'dashboard' && (
        <footer className="sticky bottom-0 z-30 mt-auto shrink-0 border-t border-[#DDE2DE] bg-white/95 backdrop-blur-xs shadow-[0_-1px_8px_rgba(20,24,22,0.04)] px-4 py-3.5 text-center text-xs text-[#68716D]">
          <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-2">
            <span>{dynamicBrandName}</span>
            <span className="text-[11px] text-[#68716D]">{dynamicEventName} — Autonomous Business Advisory System</span>
          </div>
        </footer>
      )}

      {/* Onboarding Modals */}
      <RegistrationModal
        isOpen={isRegisterOpen}
        onClose={() => setIsRegisterOpen(false)}
        onSuccess={handleRegistrationSuccess}
        initialEmail={prefillEmail}
        onSwitchToReturning={() => {
          setIsRegisterOpen(false);
          setIsReturningOpen(true);
        }}
      />

      <ReturningVisitorModal
        isOpen={isReturningOpen}
        onClose={() => setIsReturningOpen(false)}
        onSuccess={handleReturningSuccess}
        onSwitchToRegister={(email) => {
          setPrefillEmail(email);
          setIsReturningOpen(false);
          setIsRegisterOpen(true);
        }}
      />

      {activeVisitor && (
        <LogoutModal
          isOpen={isLogoutModalOpen}
          visitor={activeVisitor}
          onContinueConsultation={() => setIsLogoutModalOpen(false)}
          onConfirmLogout={({ sendReportEmail }) =>
            executeSessionEndAndReset({
              sendReportEmail,
              closureReason: 'visitor_logout',
            })
          }
        />
      )}

      {/* Inactivity Prompt */}
      <InactivityModal
        isOpen={showInactivityWarning}
        remainingSeconds={inactivityCountdown}
        onStayActive={() => {
          lastActivityTime.current = Date.now();
          setShowInactivityWarning(false);
          setInactivityCountdown(idleCountdownDefault);
        }}
        onResetNow={() => executeSessionEndAndReset({ closureReason: 'inactivity_timeout' })}
      />

      {/* Kiosk QR Entry Sync Modal */}
      {qrModalOpen && (
        <div className="fixed inset-0 z-50 bg-[#191D1B]/45 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white border border-[#DDE2DE] rounded-2xl max-w-sm w-full p-6 space-y-4 shadow-xl text-center relative">
            <button
              type="button"
              onClick={() => setQrModalOpen(false)}
              className="absolute top-4 right-4 p-1.5 rounded-lg hover:bg-[#F0F2EF] cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
            <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded bg-[#E8F2F0] text-[#126D65] text-xs font-semibold">
              <QrCode className="w-3.5 h-3.5" />
              <span>Mobile QR Check-In</span>
            </div>
            <h3 className="text-base font-bold text-[#191D1B]">Scan to Register &amp; Consult</h3>
            <p className="text-xs text-[#68716D]">
              {qrEntryInfo?.registration_mode === 'registered'
                ? 'Scan on your phone to verify your email with OTP, register, and sync directly with this kiosk.'
                : 'Scan on your phone to start a direct walk-in consultation synchronized with this kiosk.'}
            </p>
            {qrLoading ? (
              <div className="py-12">
                <RefreshCw className="w-6 h-6 animate-spin text-[#126D65] mx-auto" />
              </div>
            ) : qrEntryInfo ? (
              <>
                <div className="inline-block p-3 bg-white border border-[#DDE2DE] rounded-xl">
                  <img src={qrEntryInfo.qr_code_data_url} alt="Expo Entry QR" className="w-44 h-44 mx-auto" />
                </div>
                <div className="text-[11px] font-semibold text-[#126D65]">{qrStatusText}</div>
                <a
                  href={qrEntryInfo.entry_url}
                  target="_blank"
                  rel="noreferrer"
                  className="block text-[11px] text-[#5E6763] underline break-all"
                >
                  Open Mobile Entry Link
                </a>
              </>
            ) : null}
          </div>
        </div>
      )}
    </div>
  );
};

export default App;
