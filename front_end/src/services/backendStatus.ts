import { ApiError, ApiService } from './apiService';

export type Outage = 'backend' | 'database' | null;

/**
 * Decide which outage (if any) the health endpoints report.
 *  - /api/v1/health fails at the network level   -> backend unreachable
 *  - /api/v1/health/database answers non-2xx      -> database unavailable
 */
export async function probeOutage(): Promise<{ outage: Outage; detail?: string }> {
  try {
    await ApiService.getHealth();
  } catch (e) {
    if (e instanceof ApiError && e.status === 0) return { outage: 'backend' };
    return { outage: null }; // backend answered (e.g. 429) — it is reachable
  }
  try {
    await ApiService.getDatabaseHealth();
    return { outage: null };
  } catch (e) {
    if (e instanceof ApiError && e.code === 'migration_pending') return { outage: null };
    if (e instanceof ApiError && e.status === 0) return { outage: 'backend' };
    return { outage: 'database', detail: e instanceof ApiError ? e.detail : undefined };
  }
}
