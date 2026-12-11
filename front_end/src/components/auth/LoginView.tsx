import React, { useState } from 'react';
import { MIN_PASSWORD_LENGTH, useAuth } from '../../auth/AuthContext';

type Mode = 'signin' | 'signup' | 'reset';

export const LoginView: React.FC = () => {
  const { signIn, signUp, resetPassword, resendConfirmation } = useAuth();
  const [mode, setMode] = useState<Mode>('signin');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  // Offered when the address still has to be confirmed.
  const [canResend, setCanResend] = useState(false);

  const switchTo = (next: Mode) => {
    setMode(next);
    setError(null);
    setInfo(null);
    setCanResend(false);
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setInfo(null);
    setCanResend(false);
    if (mode === 'signin') {
      const problem = await signIn(email, password);
      if (problem) {
        setError(problem.message);
        setCanResend(Boolean(problem.unconfirmed));
      }
    } else if (mode === 'signup') {
      const outcome = await signUp(email, password);
      if (outcome.status === 'error') setError(outcome.problem.message);
      else if (outcome.status === 'already_registered') {
        setMode('signin');
        setInfo('An account with this e-mail already exists. Sign in with its password, or use "Forgot password".');
      } else if (outcome.status === 'confirm_email') {
        setMode('signin');
        setCanResend(true);
        setInfo(`Account created. Open the confirmation link sent to ${email.trim()}, then sign in here.`);
      }
      // 'signed_in': the app opens by itself once the session arrives.
    } else {
      const err = await resetPassword(email);
      if (err) setError(err);
      else setInfo('If an account exists for that address, a reset link has been sent.');
    }
    setBusy(false);
  };

  const resend = async () => {
    setBusy(true);
    const err = await resendConfirmation(email);
    setBusy(false);
    if (err) setError(err);
    else {
      setError(null);
      setInfo(`A new confirmation link was sent to ${email.trim()}. Check spam as well.`);
    }
  };

  return (
    <div className="auth-shell">
      <form className="auth-card" onSubmit={submit} aria-labelledby="auth-title">
        <div className="auth-brand">ARGUS</div>
        <h1 id="auth-title" className="auth-title">
          {mode === 'signin' ? 'Sign in' : mode === 'signup' ? 'Create account' : 'Reset password'}
        </h1>
        <p className="auth-subtitle">Market-entry planning workspace</p>

        <label className="auth-label" htmlFor="auth-email">E-mail</label>
        <input
          id="auth-email"
          className="auth-input"
          type="email"
          autoComplete="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />

        {mode !== 'reset' && (
          <>
            <label className="auth-label" htmlFor="auth-password">Password</label>
            <input
              id="auth-password"
              className="auth-input"
              type="password"
              autoComplete={mode === 'signup' ? 'new-password' : 'current-password'}
              minLength={mode === 'signup' ? MIN_PASSWORD_LENGTH : undefined}
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
            {mode === 'signup' && <div className="auth-hint">At least {MIN_PASSWORD_LENGTH} characters.</div>}
          </>
        )}

        {error && <div className="auth-error" role="alert">{error}</div>}
        {info && <div className="auth-info" role="status">{info}</div>}

        <button type="submit" className="btn-primary auth-submit" disabled={busy}>
          {busy ? 'Please wait…' : mode === 'signin' ? 'Sign in' : mode === 'signup' ? 'Create account' : 'Send reset link'}
        </button>

        {canResend && email.trim() && (
          <div className="auth-links">
            <button type="button" onClick={() => void resend()} disabled={busy}>Resend confirmation e-mail</button>
          </div>
        )}

        <div className="auth-links">
          {mode !== 'signin' && <button type="button" onClick={() => switchTo('signin')}>Sign in</button>}
          {mode !== 'signup' && <button type="button" onClick={() => switchTo('signup')}>Create account</button>}
          {mode !== 'reset' && <button type="button" onClick={() => switchTo('reset')}>Forgot password</button>}
        </div>
      </form>
    </div>
  );
};
