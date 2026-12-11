import { act, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { SystemBanner } from './SystemBanner';
import { ApiService } from '../../services/apiService';

vi.mock('../../auth/AuthContext', () => ({ useAuth: () => ({ enabled: true, signOut: vi.fn() }) }));

afterEach(() => vi.restoreAllMocks());

describe('SystemBanner outages', () => {
  it('says the backend is unreachable when fetch fails at the network level', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('Failed to fetch'));
    render(<SystemBanner />);
    await act(async () => {
      await expect(ApiService.getPlans()).rejects.toMatchObject({ status: 0, code: 'backend_unreachable' });
    });
    expect(screen.getByRole('alert')).toHaveTextContent(/cannot reach the argus backend/i);
  });

  it('says the database is unavailable when the backend answers 503 database_unavailable', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ detail: 'The database is currently unavailable.', code: 'database_unavailable' }), {
        status: 503, headers: { 'Content-Type': 'application/json' },
      }),
    );
    render(<SystemBanner />);
    await act(async () => {
      await expect(ApiService.getPlans()).rejects.toMatchObject({ status: 503 });
    });
    const banner = screen.getByRole('alert');
    expect(banner).toHaveTextContent(/database unavailable/i);
    expect(banner).not.toHaveTextContent(/cannot reach the argus backend/i);
  });
});
