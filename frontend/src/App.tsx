import React, { useState, useEffect, useRef } from 'react';
import { Navbar } from './components/Navbar';
import { ProductShowcase } from './components/showcase/ProductShowcase';
import { RegistrationModal } from './components/consultation/RegistrationModal';
import { ReturningVisitorModal } from './components/consultation/ReturningVisitorModal';
import { ConsultationChat } from './components/consultation/ConsultationChat';
import { StaffDashboard } from './components/dashboard/StaffDashboard';
import { KnowledgeAdmin } from './components/admin/KnowledgeAdmin';
import { InactivityModal } from './components/InactivityModal';
import { MobileUploadPage } from './components/mobile/MobileUploadPage';
import { Visitor, VisitorSession } from './types';
import { api } from './services/api';

export const App: React.FC = () => {
  // Direct mobile QR upload view
  const isMobileUpload = window.location.pathname.includes('/mobile-upload') || 
                         (window.location.search.includes('session_id=') && window.location.search.includes('token='));

  if (isMobileUpload) {
    return <MobileUploadPage />;
  }

  const [currentTab, setCurrentTab] = useState<'showcase' | 'consultation' | 'dashboard' | 'knowledge'>('showcase');
  const [activeVisitor, setActiveVisitor] = useState<Visitor | null>(null);
  const [activeSession, setActiveSession] = useState<VisitorSession | null>(null);
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null);
  const [initialGreeting, setInitialGreeting] = useState<string>('');

  // Modals
  const [isRegisterOpen, setIsRegisterOpen] = useState(false);
  const [isReturningOpen, setIsReturningOpen] = useState(false);
  const [prefillEmail, setPrefillEmail] = useState('');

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
        api.setSessionToken(s.session_token || s.id);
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
        setInactivityCountdown(15);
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
        if (idleSeconds >= 60 && !showInactivityWarning) {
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
  }, [currentTab, activeVisitor, showInactivityWarning]);

  // Countdown timer when warning modal is open
  useEffect(() => {
    let countdownInterval: any = null;
    if (showInactivityWarning) {
      countdownInterval = setInterval(() => {
        setInactivityCountdown(prev => {
          if (prev <= 1) {
            handleResetKiosk();
            setShowInactivityWarning(false);
            return 15;
          }
          return prev - 1;
        });
      }, 1000);
    }
    return () => clearInterval(countdownInterval);
  }, [showInactivityWarning]);

  const handleResetKiosk = async () => {
    if (activeSession) {
      try {
        await api.endSession(activeSession.id);
      } catch (e) {
        console.error(e);
      }
    }
    setActiveVisitor(null);
    setActiveSession(null);
    setActiveConversationId(null);
    setInitialGreeting('');
    setShowInactivityWarning(false);
    setCurrentTab('showcase');
    api.setSessionToken(null);
    try {
      localStorage.removeItem('caldim_active_visitor');
      localStorage.removeItem('caldim_active_session');
      localStorage.removeItem('caldim_active_conversation_id');
      localStorage.removeItem('caldim_active_tab');
    } catch {}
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
    api.setSessionToken(session.session_token || session.id);
    setCurrentTab('consultation');
    lastActivityTime.current = Date.now();
    try {
      localStorage.setItem('caldim_active_visitor', JSON.stringify(visitor));
      localStorage.setItem('caldim_active_session', JSON.stringify(session));
      localStorage.setItem('caldim_active_conversation_id', conversationId);
      localStorage.setItem('caldim_active_tab', 'consultation');
    } catch {}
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
    api.setSessionToken(session.session_token || session.id);
    setCurrentTab('consultation');
    lastActivityTime.current = Date.now();
    try {
      localStorage.setItem('caldim_active_visitor', JSON.stringify(visitor));
      localStorage.setItem('caldim_active_session', JSON.stringify(session));
      localStorage.setItem('caldim_active_conversation_id', activeConversationId);
      localStorage.setItem('caldim_active_tab', 'consultation');
    } catch {}
  };

  const handleConversationChange = (newId: string) => {
    setActiveConversationId(newId);
    try {
      localStorage.setItem('caldim_active_conversation_id', newId);
    } catch {}
  };

  const handleTabChange = (tab: 'showcase' | 'consultation' | 'dashboard' | 'knowledge') => {
    if (tab === 'consultation' && !activeVisitor) {
      setIsRegisterOpen(true);
      return;
    }
    setCurrentTab(tab);
    lastActivityTime.current = Date.now();
    try {
      localStorage.setItem('caldim_active_tab', tab);
    } catch {}
  };

  if (currentTab === 'consultation' && activeVisitor && activeSession && activeConversationId) {
    return (
      <div className="w-screen h-[100dvh] overflow-hidden bg-white text-[#191D1B] flex flex-col font-sans selection:bg-[#126D65] selection:text-white">
        <ConsultationChat
          visitor={activeVisitor}
          session={activeSession}
          conversationId={activeConversationId}
          initialGreeting={initialGreeting}
          onResetSession={handleResetKiosk}
          onSelectTab={handleTabChange}
          onConversationChange={(newId) => setActiveConversationId(newId)}
        />

        {/* Inactivity Prompt */}
        <InactivityModal
          isOpen={showInactivityWarning}
          remainingSeconds={inactivityCountdown}
          onStayActive={() => {
            lastActivityTime.current = Date.now();
            setShowInactivityWarning(false);
            setInactivityCountdown(15);
          }}
          onResetNow={handleResetKiosk}
        />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#F7F7F4] text-[#191D1B] flex flex-col font-sans selection:bg-[#126D65] selection:text-white">
      {/* Top Navigation */}
      <Navbar
        currentTab={currentTab}
        onSelectTab={handleTabChange}
        onResetKiosk={handleResetKiosk}
        activeVisitorName={activeVisitor ? `${activeVisitor.full_name} (${activeVisitor.company_name})` : undefined}
        expoDayNumber={activeSession?.expo_day_number || 1}
      />

      {/* Main Content Area */}
      <main className={`flex-1 w-full mx-auto ${
        (currentTab === 'consultation' || currentTab === 'dashboard') 
          ? 'max-w-[1680px] px-2 sm:px-4 py-3 md:py-4' 
          : currentTab === 'showcase'
          ? 'w-full'
          : 'max-w-7xl px-4 lg:px-8 py-6 md:py-8'
      }`}>
        {currentTab === 'showcase' && (
          <ProductShowcase
            onStartConsultation={() => {
              if (activeVisitor) {
                setCurrentTab('consultation');
              } else {
                setIsRegisterOpen(true);
              }
            }}
            onContinuePreviousVisit={() => setIsReturningOpen(true)}
          />
        )}

        {currentTab === 'dashboard' && (
          <StaffDashboard />
        )}

        {currentTab === 'knowledge' && (
          <KnowledgeAdmin />
        )}
      </main>

      {/* Footer */}
      <footer className="border-t border-[#DDE2DE] bg-white px-4 py-4 text-center text-xs text-[#68716D]">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-2">
          <span>© 2026 CALDIM Engineering & Technology. All rights reserved.</span>
          <span className="text-[11px] text-[#68716D]">PSG Alumni Expo 2026 Autonomous Business Advisory System</span>
        </div>
      </footer>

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

      {/* Inactivity Prompt */}
      <InactivityModal
        isOpen={showInactivityWarning}
        remainingSeconds={inactivityCountdown}
        onStayActive={() => {
          lastActivityTime.current = Date.now();
          setShowInactivityWarning(false);
          setInactivityCountdown(15);
        }}
        onResetNow={handleResetKiosk}
      />
    </div>
  );
};

export default App;
