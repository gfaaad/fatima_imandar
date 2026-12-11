import React, { useState } from 'react';
import { usePlan } from '../../context/PlanContext';
import { ApiService, isPersistedId, type UploadedDocumentResponse } from '../../services/apiService';
import type { StartupProfile } from '../../types';
import { ErrorNote } from '../common/PlanRequired';

const LABELS: Record<string, string> = {
  company_name: 'Company name',
  industry: 'Industry',
  headquarters_country: 'Headquarters country',
  annual_revenue_usd: 'Annual revenue (USD)',
  employee_count: 'Employees',
  target_countries: 'Target countries',
  expansion_budget: 'Expansion budget',
  timeline: 'Timeline',
  roles_to_hire: 'Roles to hire',
};

/** Fields that map directly onto the company profile; the rest are shown for reference only. */
const APPLY: Record<string, (v: unknown) => Partial<StartupProfile> | null> = {
  company_name: (v) => (typeof v === 'string' ? { name: v } : null),
  headquarters_country: (v) => (typeof v === 'string' ? { currentCountry: v } : null),
  annual_revenue_usd: (v) => (Number.isFinite(Number(v)) ? { annualRevenueUSD: Number(v) } : null),
  employee_count: (v) => (Number.isInteger(Number(v)) ? { currentEmployees: Number(v) } : null),
  timeline: (v) => (typeof v === 'string' ? { timeline: v } : null),
};

const show = (v: unknown) => (Array.isArray(v) ? v.join(', ') : String(v));

export const DocumentsView: React.FC = () => {
  const { activePlan, updatePlan } = usePlan();
  const [doc, setDoc] = useState<UploadedDocumentResponse | null>(null);
  const [selected, setSelected] = useState<Record<string, boolean>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);

  const upload = async (file: File) => {
    setBusy(true);
    setError(null);
    setDone(null);
    setDoc(null);
    try {
      const res = await ApiService.uploadDocument(file, isPersistedId(activePlan.id) ? activePlan.id : undefined);
      setDoc(res);
      setSelected({});
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const decide = async (decision: 'applied' | 'rejected') => {
    if (!doc?.extraction) return;
    const accepted = Object.fromEntries(
      Object.entries(doc.extraction.fields).filter(([k]) => selected[k] && APPLY[k]).map(([k, f]) => [k, f.value])
    );
    if (decision === 'applied') {
      const patch = Object.entries(accepted).reduce<Partial<StartupProfile>>((acc, [k, v]) => ({ ...acc, ...(APPLY[k](v) ?? {}) }), {});
      updatePlan({ profile: { ...activePlan.profile, ...patch } });
    }
    try {
      if (doc.persisted && doc.id) await ApiService.reviewDocument(doc.id, decision, decision === 'applied' ? accepted : {});
      setDone(decision === 'applied' ? `Applied ${Object.keys(accepted).length} field(s) to the company profile.` : 'Proposals rejected; nothing changed.');
      setDoc(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const fields = doc?.extraction?.fields ?? {};

  return (
    <div>
      <h1 style={{ fontSize: 24, fontWeight: 800 }}>Document intelligence</h1>
      <p style={{ fontSize: 14, color: 'var(--text-muted)', marginBottom: 16 }}>
        Upload a pitch deck, business plan or company profile (PDF, DOCX or TXT). ARGUS proposes plan fields, each with the
        exact passage it came from. Nothing changes until you review and apply it.
      </p>
      <div className="argus-card" style={{ marginBottom: 16 }}>
        <input type="file" accept=".pdf,.docx,.txt" aria-label="Upload document" disabled={busy}
          onChange={(e) => { const f = e.target.files?.[0]; if (f) void upload(f); e.target.value = ''; }} />
        {busy && <p style={{ fontSize: 13, marginTop: 8 }}>Extracting…</p>}
      </div>
      <ErrorNote error={error} />
      {done && <div className="argus-card" role="status" style={{ marginBottom: 16, fontSize: 13 }}>{done}</div>}
      {doc && (
        <div className="argus-card">
          <h3 style={{ fontSize: 15, fontWeight: 700 }}>{doc.filename}</h3>
          <p style={{ fontSize: 12, color: 'var(--text-muted)' }}>
            {doc.extraction_method ?? '—'}{doc.page_count ? ` · ${doc.page_count} pages` : ''} ·{' '}
            {doc.extraction?.model ? `AI: ${doc.extraction.model} + patterns` : 'pattern matching only (AI unavailable)'} ·{' '}
            {doc.persisted ? 'stored in workspace' : 'preview only, not stored'}
          </p>
          {doc.extraction?.warning && <p style={{ fontSize: 13, color: 'var(--accent-orange, #b45309)' }}>{doc.extraction.warning}</p>}
          {doc.error && <p style={{ fontSize: 13 }}>{doc.error}</p>}
          {Object.keys(fields).length === 0 ? (
            <p style={{ fontSize: 13, marginTop: 8 }}>No plan fields were found that the document states explicitly.</p>
          ) : (
            <table style={{ width: '100%', fontSize: 13, marginTop: 8, borderCollapse: 'collapse' }}>
              <thead><tr style={{ textAlign: 'left' }}><th>Apply</th><th>Field</th><th>Proposed value</th><th>Evidence (verbatim)</th></tr></thead>
              <tbody>
                {Object.entries(fields).map(([k, f]) => (
                  <tr key={k} style={{ borderTop: '1px solid var(--border-color)' }}>
                    <td>
                      {APPLY[k] ? (
                        <input type="checkbox" aria-label={`Apply ${LABELS[k] ?? k}`} checked={!!selected[k]}
                          onChange={(e) => setSelected({ ...selected, [k]: e.target.checked })} />
                      ) : <span title="Reference only" style={{ color: 'var(--text-muted)' }}>—</span>}
                    </td>
                    <td>{LABELS[k] ?? k}</td>
                    <td>{show(f.value)}</td>
                    <td style={{ fontStyle: 'italic', color: 'var(--text-secondary)' }}>“{f.quote}” <span style={{ fontStyle: 'normal', fontSize: 11 }}>({f.method})</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          {doc.extraction?.unsupported_discarded?.length ? (
            <p style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 6 }}>
              Discarded (quote not found in the document): {doc.extraction.unsupported_discarded.map((k) => LABELS[k] ?? k).join(', ')}
            </p>
          ) : null}
          <div className="flex-gap-2" style={{ marginTop: 12 }}>
            <button className="btn-primary" disabled={!Object.values(selected).some(Boolean)} onClick={() => decide('applied')}>Apply selected</button>
            <button className="btn-secondary" onClick={() => decide('rejected')}>Reject all</button>
          </div>
        </div>
      )}
    </div>
  );
};
