/** Plain-language versions of the Supabase Auth errors a user can actually run into. */
export type AuthProblem = { message: string; unconfirmed?: boolean };

export function explainAuthError(error: { code?: string; message?: string } | null | undefined): AuthProblem | null {
  if (!error) return null;
  const code = error.code ?? '';
  const text = (error.message ?? '').toLowerCase();
  if (code === 'email_not_confirmed' || text.includes('email not confirmed')) {
    return {
      unconfirmed: true,
      message: 'This e-mail address has not been confirmed yet. Open the confirmation link Supabase sent you, or send a new one below.',
    };
  }
  if (code === 'invalid_credentials' || text.includes('invalid login credentials')) {
    return { message: 'Wrong e-mail or password. If you have no account yet, choose "Create account".' };
  }
  if (code.startsWith('over_email_send_rate_limit') || text.includes('rate limit')) {
    return {
      message: 'Supabase is limiting how many e-mails it sends right now. Wait a few minutes and try again, or ask the administrator to turn off e-mail confirmation.',
    };
  }
  if (code === 'user_already_exists' || text.includes('already registered')) {
    return { message: 'An account with this e-mail already exists. Sign in, or use "Forgot password".' };
  }
  if (code === 'weak_password' || text.includes('password should')) {
    return { message: error.message ?? 'Choose a longer password.' };
  }
  if (code === 'signup_disabled' || text.includes('signups not allowed')) {
    return { message: 'New accounts are switched off for this workspace. Ask the administrator.' };
  }
  return { message: error.message || 'Something went wrong. Try again.' };
}
