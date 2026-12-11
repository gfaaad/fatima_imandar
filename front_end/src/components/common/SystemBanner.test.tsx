import { act, render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { AuthProvider } from '../../auth/AuthContext';
import { API_ERROR_EVENT, ApiError } from '../../services/apiService';
import { SystemBanner } from './SystemBanner';

describe('SystemBanner', () => {
  it('states development mode when auth is not configured', () => {
    render(
      <AuthProvider>
        <SystemBanner />
      </AuthProvider>,
    );
    expect(screen.getByRole('status')).toHaveTextContent(/development mode/i);
  });

  it('shows the migration message from the API', () => {
    render(
      <AuthProvider>
        <SystemBanner />
      </AuthProvider>,
    );
    act(() => {
      window.dispatchEvent(
        new CustomEvent(API_ERROR_EVENT, {
          detail: new ApiError(503, 'Apply 0002_platform.sql.', 'migration_pending'),
        }),
      );
    });
    expect(screen.getByRole('alert')).toHaveTextContent('Apply 0002_platform.sql.');
  });
});
