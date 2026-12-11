import React, { useState } from 'react';
import { useAuth } from '../../auth/AuthContext';

type Mode = 'signin' | 'signup' | 'reset';

export const LoginView: React.FC = () => {
  const { signIn, signUp, resetPassword } = useAuth();
  const [mode, setMode] = useState<Mode>('signin');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setInfo(null);
    let err: string | null;
    if (mode === 'signin') err = await signIn(email, password);
    else if (mode === 'signup') {
      err = await signUp(email, password);
      if (!err) setInfo('Account created. If e-mail confirmation is enabled, confirm your address, then sign in.');
    } else {
      err = await resetPassword(email);
      if (!err) setInfo('If an account exists for that address, a reset link has been sent.');
    }
    setError(err);
    setBusy(false);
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
              minLength={mode === 'signup' ? 10 : undefined}
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
            {mode === 'signup' && <div className="auth-hint">At least 10 characters.</div>}
          </>
        )}

        {error && <div className="auth-error" role="alert">{error}</div>}
        {info && <div className="auth-info" role="status">{info}</div>}

        <button type="submit" className="btn-primary auth-submit" disabled={busy}>
          {busy ? 'Please wait…' : mode === 'signin' ? 'Sign in' : mode === 'signup' ? 'Create account' : 'Send reset link'}
        </button>

        <div className="auth-links">
          {mode !== 'signin' && <button type="button" onClick={() => setMode('signin')}>Sign in</button>}
          {mode !== 'signup' && <button type="button" onClick={() => setMode('signup')}>Create account</button>}
          {mode !== 'reset' && <button type="button" onClick={() => setMode('reset')}>Forgot password</button>}
        </div>
      </form>
    </div>
  );
};
