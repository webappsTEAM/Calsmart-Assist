import React, { useState, useEffect } from 'react';
import { Lock, LogOut, ShieldCheck, AlertCircle, UserCheck, Eye, EyeOff } from 'lucide-react';
import { api } from '../../services/api';

export interface StaffIdentity {
  authenticated: boolean;
  username: string;
  full_name: string;
  email: string;
  role: 'admin' | 'manager' | 'sales';
  assignment_id?: string | null;
  permissions: {
    can_manage_config: boolean;
    can_manage_staff: boolean;
    can_export: boolean;
    can_publish_knowledge: boolean;
    can_view_diagnostics: boolean;
    scoped_to_assigned_leads: boolean;
  };
}

interface StaffAuthGateProps {
  children: (staff: StaffIdentity, handleLogout: () => Promise<void>) => React.ReactNode;
}

export const StaffAuthGate: React.FC<StaffAuthGateProps> = ({ children }) => {
  const [staff, setStaff] = useState<StaffIdentity | null>(null);
  const [checking, setChecking] = useState(true);
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const verifySession = async () => {
    const token = api.getStaffToken();
    if (!token) {
      setStaff(null);
      setChecking(false);
      return;
    }
    try {
      const me = await api.getStaffMe();
      if (me?.authenticated) {
        setStaff(me);
        setError(null);
      } else {
        api.setStaffToken(null);
        setStaff(null);
      }
    } catch {
      api.setStaffToken(null);
      setStaff(null);
    } finally {
      setChecking(false);
    }
  };

  useEffect(() => {
    verifySession();
  }, []);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!username.trim() || !password) return;
    try {
      setSubmitting(true);
      setError(null);
      const res = await api.staffLogin(username.trim(), password);
      if (res?.success && res?.user) {
        setStaff({
          authenticated: true,
          username: res.user.username,
          full_name: res.user.full_name,
          email: res.user.email || '',
          role: res.user.role,
          assignment_id: res.user.assignment_id,
          permissions: res.user.permissions,
        });
        setPassword('');
      } else {
        setError(res?.error || 'Authentication failed.');
      }
    } catch (err: any) {
      setError(err?.message || 'Invalid credentials or inactive staff account.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleLogout = async () => {
    await api.staffLogout();
    setStaff(null);
    setUsername('');
    setPassword('');
  };

  if (checking) {
    return (
      <div className="flex-1 flex items-center justify-center p-10 text-xs text-[#68716D]">
        Verifying staff session...
      </div>
    );
  }

  if (!staff) {
    return (
      <div className="flex-1 flex items-center justify-center p-6 bg-[#F5F7F5]">
        <div className="w-full max-w-md bg-white border border-[#DDE2DE] rounded-2xl shadow-lg p-7 space-y-5">
          <div className="space-y-1.5 text-center">
            <div className="w-11 h-11 rounded-xl bg-[#E8F2F0] border border-[#126D65]/20 text-[#126D65] flex items-center justify-center mx-auto">
              <Lock className="w-5 h-5" />
            </div>
            <h2 className="text-lg font-bold text-[#191D1B]">Staff Command Center Sign In</h2>
            <p className="text-xs text-[#68716D]">
              Authenticate with your individual CALDIM staff credentials to access Command Center and Knowledge Governance.
            </p>
          </div>

          {error && (
            <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-start gap-2">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleLogin} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-[#191D1B] mb-1">Staff Username</label>
              <input
                type="text"
                required
                autoComplete="username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="Enter username"
                className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl px-3.5 py-2.5 text-sm text-[#191D1B] focus:outline-none focus:border-[#126D65]"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-[#191D1B] mb-1">Password</label>
              <div className="relative">
                <input
                  type={showPassword ? 'text' : 'password'}
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter password"
                  className="w-full bg-[#F7F7F4] border border-[#DDE2DE] rounded-xl pl-3.5 pr-10 py-2.5 text-sm text-[#191D1B] focus:outline-none focus:border-[#126D65]"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-[#68716D] hover:text-[#191D1B] focus:outline-none"
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  title={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full py-2.5 rounded-xl bg-[#126D65] hover:bg-[#104E49] disabled:opacity-50 text-white text-sm font-semibold shadow-xs transition-colors flex items-center justify-center gap-2 cursor-pointer"
            >
              <ShieldCheck className="w-4 h-4" />
              <span>{submitting ? 'Signing In...' : 'Sign In'}</span>
            </button>
          </form>
        </div>
      </div>
    );
  }

  return (
    <div className="flex-1 flex flex-col min-h-0 w-full">
      <div className="bg-white border-b border-[#DDE2DE] px-4 sm:px-6 py-2 flex items-center justify-between text-xs">
        <div className="flex items-center gap-2 text-[#191D1B]">
          <UserCheck className="w-3.5 h-3.5 text-[#126D65]" />
          <span className="font-semibold">{staff.full_name}</span>
          <span className="px-2 py-0.5 rounded bg-[#E8F2F0] text-[#104E49] font-semibold uppercase text-[10px]">
            {staff.role}
          </span>
        </div>
        <button
          type="button"
          onClick={handleLogout}
          className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border border-[#DDE2DE] hover:bg-[#F7F7F4] text-[#4A5550] font-medium cursor-pointer"
        >
          <LogOut className="w-3.5 h-3.5" />
          <span>Sign Out</span>
        </button>
      </div>
      {children(staff, handleLogout)}
    </div>
  );
};
