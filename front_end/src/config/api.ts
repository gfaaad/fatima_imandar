/**
 * Single source of truth for where the ARGUS backend lives.
 *
 * Set VITE_API_BASE_URL in front_end/.env (e.g. http://127.0.0.1:8001).
 * Anything that needs the backend URL — requests, error messages, the status
 * banner — imports it from here instead of hard-coding a host or port.
 */
export const API_BASE_URL: string = (
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8001'
).replace(/\/+$/, '');

/** Liveness: the process is up and answering HTTP. */
export const HEALTH_PATH = '/api/v1/health';
/** Readiness: the process can reach the database and the schema is current. */
export const READINESS_PATH = '/api/v1/health/database';

export const apiUrl = (path: string): string =>
  `${API_BASE_URL}${path.startsWith('/') ? path : `/${path}`}`;
