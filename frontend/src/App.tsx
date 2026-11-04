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
    setCurrentTab('consultation');
    lastActivityTime.current = Date.now();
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
    setCurrentTab('consultation');
    lastActivityTime.current = Date.now();
  };

  const handleTabChange = (tab: 'showcase' | 'consultation' | 'dashboard' | 'knowledge') => {
    if (tab === 'consultation' && !activeVisitor) {
      setIsRegisterOpen(true);
      return;
    }
    setCurrentTab(tab);
    lastActivityTime.current = Date.now();
  };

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
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 lg:px-8 py-6 md:py-8">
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

        {currentTab === 'consultation' && activeVisitor && activeSession && activeConversationId && (
          <ConsultationChat
            visitor={activeVisitor}
            session={activeSession}
            conversationId={activeConversationId}
            initialGreeting={initialGreeting}
            onResetSession={handleResetKiosk}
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
      />

      <ReturningVisitorModal
        isOpen={isReturningOpen}
        onClose={() => setIsReturningOpen(false)}
        onSuccess={handleReturningSuccess}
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
