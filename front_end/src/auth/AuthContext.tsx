import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import type { Session } from '@supabase/supabase-js';
import { explainAuthError, type AuthProblem } from './authMessages';
import { authEnabled, setActiveWorkspaceId, supabase } from './supabaseClient';

interface AuthContextValue {
  enabled: boolean;
  ready: boolean;
  session: Session | null;
  email: string | null;
  signIn: (email: string, password: string) => Promise<AuthProblem | null>;
  signUp: (email: string, password: string) => Promise<SignUpOutcome>;
  resendConfirmation: (email: string) => Promise<string | null>;
  resetPassword: (email: string) => Promise<string | null>;
  signOut: () => Promise<void>;
  /** True after the user returns from a password-reset e-mail; they must set a new password. */
  recovering: boolean;
  updatePassword: (password: string) => Promise<string | null>;
}

/** Smallest password Supabase accepts by default; the app adds no stricter rule of its own. */
export const MIN_PASSWORD_LENGTH = 6;

export type SignUpOutcome =
  | { status: 'signed_in' }
  | { status: 'confirm_email' }
  | { status: 'already_registered' }
  | { status: 'error'; problem: AuthProblem };

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [session, setSession] = useState<Session | null>(null);
  const [ready, setReady] = useState(!authEnabled);
  const [recovering, setRecovering] = useState(false);

  useEffect(() => {
    if (!supabase) return;
    let alive = true;
    supabase.auth.getSession().then(({ data }) => {
      if (!alive) return;
      setSession(data.session);
      setReady(true);
    });
    const { data: sub } = supabase.auth.onAuthStateChange((event, next) => {
      setSession(next);
      if (event === 'PASSWORD_RECOVERY') setRecovering(true);
      if (event === 'SIGNED_OUT') setRecovering(false);
    });
    return () => {
      alive = false;
      sub.subscription.unsubscribe();
    };
  }, []);

  const signIn = useCallback(async (email: string, password: string) => {
    if (!supabase) return { message: 'Authentication is not configured.' };
    const { error } = await supabase.auth.signInWithPassword({ email: email.trim(), password });
    return explainAuthError(error);
  }, []);

  const signUp = useCallback(async (email: string, password: string): Promise<SignUpOutcome> => {
    if (!supabase) return { status: 'error', problem: { message: 'Authentication is not configured.' } };
    const { data, error } = await supabase.auth.signUp({
      email: email.trim(),
      password,
      options: { emailRedirectTo: window.location.origin },
    });
    if (error) {
      const problem = explainAuthError(error)!;
      return /already exists/.test(problem.message) ? { status: 'already_registered' } : { status: 'error', problem };
    }
    // With e-mail confirmation off, Supabase returns a session: the user is signed in at once.
    if (data.session) return { status: 'signed_in' };
    // Supabase hides existing accounts by answering with a user that has no identities.
    if (data.user && (data.user.identities ?? []).length === 0) return { status: 'already_registered' };
    return { status: 'confirm_email' };
  }, []);

  const resendConfirmation = useCallback(async (email: string) => {
    if (!supabase) return 'Authentication is not configured.';
    const { error } = await supabase.auth.resend({
      type: 'signup',
      email: email.trim(),
      options: { emailRedirectTo: window.location.origin },
    });
    return error ? explainAuthError(error)!.message : null;
  }, []);

  const resetPassword = useCallback(async (email: string) => {
    if (!supabase) return 'Authentication is not configured.';
    const { error } = await supabase.auth.resetPasswordForEmail(email, { redirectTo: window.location.origin });
    return error ? error.message : null;
  }, []);

  const updatePassword = useCallback(async (password: string) => {
    if (!supabase) return 'Authentication is not configured.';
    const { error } = await supabase.auth.updateUser({ password });
    if (!error) setRecovering(false);
    return error ? error.message : null;
  }, []);

  const signOut = useCallback(async () => {
    setActiveWorkspaceId(null);
    await supabase?.auth.signOut();
  }, []);

  return (
    <AuthContext.Provider
      value={{
        enabled: authEnabled,
        ready,
        session,
        email: session?.user.email ?? null,
        signIn,
        signUp,
        resendConfirmation,
        resetPassword,
        signOut,
        recovering,
        updatePassword,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
