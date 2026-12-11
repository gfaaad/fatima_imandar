import React, { useState } from 'react';
import { MIN_PASSWORD_LENGTH, useAuth } from '../../auth/AuthContext';

/** Shown after a password-reset link: the recovery session may only be used to set a new password. */
export const SetPasswordView: React.FC = () => {
  const { updatePassword, signOut, email } = useAuth();
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (password.length < MIN_PASSWORD_LENGTH) return setError(`Use at least ${MIN_PASSWORD_LENGTH} characters.`);
    if (password !== confirm) return setError('The passwords do not match.');
    setBusy(true);
    const err = await updatePassword(password);
    setBusy(false);
    if (err) setError(err);
  };

  return (
    <div className="auth-shell">
      <form className="auth-card" onSubmit={submit} aria-labelledby="setpw-title">
        <div className="auth-brand">ARGUS</div>
        <h1 id="setpw-title" className="auth-title">Set a new password</h1>
        <p className="auth-subtitle">{email ? `For ${email}` : 'Choose a new password for your account.'}</p>
        <label className="auth-label" htmlFor="setpw-new">New password</label>
        <input id="setpw-new" className="auth-input" type="password" autoComplete="new-password" minLength={MIN_PASSWORD_LENGTH} required
          value={password} onChange={(e) => setPassword(e.target.value)} />
        <label className="auth-label" htmlFor="setpw-confirm">Confirm password</label>
        <input id="setpw-confirm" className="auth-input" type="password" autoComplete="new-password" minLength={MIN_PASSWORD_LENGTH} required
          value={confirm} onChange={(e) => setConfirm(e.target.value)} />
        <div className="auth-hint">At least {MIN_PASSWORD_LENGTH} characters.</div>
        {error && <div className="auth-error" role="alert">{error}</div>}
        <button type="submit" className="btn-primary auth-submit" disabled={busy}>{busy ? 'Saving…' : 'Save password'}</button>
        <div className="auth-links">
          <button type="button" onClick={() => void signOut()}>Cancel and sign out</button>
        </div>
      </form>
    </div>
  );
};
