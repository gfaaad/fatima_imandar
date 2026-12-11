import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { LoginView } from './LoginView';
import { explainAuthError } from '../../auth/authMessages';

const signIn = vi.fn();
const signUp = vi.fn();
const resendConfirmation = vi.fn().mockResolvedValue(null);
vi.mock('../../auth/AuthContext', () => ({
  MIN_PASSWORD_LENGTH: 6,
  useAuth: () => ({ signIn, signUp, resendConfirmation, resetPassword: vi.fn() }),
}));

const fill = async (email: string, password: string) => {
  await userEvent.type(screen.getByLabelText('E-mail'), email);
  await userEvent.type(screen.getByLabelText('Password'), password);
};

describe('LoginView', () => {
  beforeEach(() => vi.clearAllMocks());

  it('after sign-up that needs confirmation, switches to sign in and offers a new link', async () => {
    signUp.mockResolvedValue({ status: 'confirm_email' });
    render(<LoginView />);
    await userEvent.click(screen.getByRole('button', { name: 'Create account' }));
    await fill('new@example.com', 'abc123');
    await userEvent.click(screen.getByRole('button', { name: 'Create account' }));
    expect(signUp).toHaveBeenCalledWith('new@example.com', 'abc123');
    expect(screen.getByRole('heading')).toHaveTextContent('Sign in');
    expect(screen.getByRole('status')).toHaveTextContent(/confirmation link sent to new@example.com/);
    await userEvent.click(screen.getByRole('button', { name: 'Resend confirmation e-mail' }));
    expect(resendConfirmation).toHaveBeenCalledWith('new@example.com');
  });

  it('does not claim a new account when the address is already registered', async () => {
    signUp.mockResolvedValue({ status: 'already_registered' });
    render(<LoginView />);
    await userEvent.click(screen.getByRole('button', { name: 'Create account' }));
    await fill('old@example.com', 'abc123');
    await userEvent.click(screen.getByRole('button', { name: 'Create account' }));
    expect(screen.getByRole('status')).toHaveTextContent(/already exists/);
    expect(screen.queryByText(/Account created/)).toBeNull();
  });

  it('explains an unconfirmed address on sign-in and offers to resend', async () => {
    signIn.mockResolvedValue(explainAuthError({ code: 'email_not_confirmed', message: 'Email not confirmed' }));
    render(<LoginView />);
    await fill('new@example.com', 'abc123');
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }));
    expect(screen.getByRole('alert')).toHaveTextContent(/not been confirmed/);
    expect(screen.getByRole('button', { name: 'Resend confirmation e-mail' })).toBeInTheDocument();
  });

  it('turns Supabase errors into plain language', () => {
    expect(explainAuthError({ code: 'invalid_credentials', message: 'Invalid login credentials' })?.message).toMatch(/Wrong e-mail or password/);
    expect(explainAuthError({ code: 'over_email_send_rate_limit', message: 'email rate limit exceeded' })?.message).toMatch(/limiting/);
    expect(explainAuthError(null)).toBeNull();
  });
});
