import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { SetPasswordView } from './SetPasswordView';

const updatePassword = vi.fn().mockResolvedValue(null);
vi.mock('../../auth/AuthContext', () => ({
  MIN_PASSWORD_LENGTH: 6,
  useAuth: () => ({ updatePassword, signOut: vi.fn(), email: 'a@example.com' }),
}));

describe('SetPasswordView', () => {
  it('rejects mismatched passwords and saves a valid one', async () => {
    render(<SetPasswordView />);
    await userEvent.type(screen.getByLabelText('New password'), 'correct-horse-1');
    await userEvent.type(screen.getByLabelText('Confirm password'), 'correct-horse-2');
    await userEvent.click(screen.getByRole('button', { name: /save password/i }));
    expect(screen.getByRole('alert')).toHaveTextContent(/do not match/i);
    expect(updatePassword).not.toHaveBeenCalled();

    await userEvent.clear(screen.getByLabelText('Confirm password'));
    await userEvent.type(screen.getByLabelText('Confirm password'), 'correct-horse-1');
    await userEvent.click(screen.getByRole('button', { name: /save password/i }));
    expect(updatePassword).toHaveBeenCalledWith('correct-horse-1');
  });
});
