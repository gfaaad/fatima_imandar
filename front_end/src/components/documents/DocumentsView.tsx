import React, { useState } from 'react';
import { usePlan } from '../../context/PlanContext';
import { ApiService, isPersistedId, type UploadedDocumentResponse } from '../../services/apiService';
import type { StartupProfile } from '../../types';
import { ErrorNote } from '../common/PlanRequired';
import { Upload } from 'lucide-react';
import { PageHeader, Section } from '../ui/primitives';
import './documents.css';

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

/**
 * Upload a document, review the fields extracted from it, and apply the chosen
 * ones to the company profile. Used on the Documents page and as the optional
 * step of the expansion form.
 */
export const DocumentImport: React.FC<{
  /** Called with the profile fields that were applied, so a form can show them. */
  onApplied?: (patch: Partial<StartupProfile>) => void;
  /** Inside the expansion form: the upload is secondary to Continue. */
  inForm?: boolean;
}> = ({ onApplied, inForm = false }) => {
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
      onApplied?.(patch);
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
      <div className="doc-upload">
        <label className={`${inForm ? 'btn-secondary' : 'btn-primary'} doc-pick${busy ? ' is-busy' : ''}`}>
          <Upload size={14} aria-hidden />
          {busy ? 'Extracting…' : 'Choose document'}
          <input
            type="file"
            accept=".pdf,.docx,.txt"
            aria-label="Upload document"
            className="doc-file"
            disabled={busy}
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) void upload(f);
              e.target.value = '';
            }}
          />
        </label>
        <span className="ds-faint">PDF, DOCX or TXT</span>
      </div>

      <ErrorNote error={error} />
      {done && (
        <p className="ds-note ds-pos" role="status">
          {done}
        </p>
      )}
      {doc && (
        <Section
          title={doc.filename}
          info={
            <p>
              {doc.extraction_method ?? '—'}
              {doc.page_count ? ` · ${doc.page_count} pages` : ''} ·{' '}
              {doc.extraction?.model ? `AI: ${doc.extraction.model} + patterns` : 'pattern matching only (AI unavailable)'} ·{' '}
              {doc.persisted ? 'stored in workspace' : 'preview only, not stored'}
            </p>
          }
          actions={
            <>
              <button className="btn-secondary" onClick={() => decide('rejected')}>
                Reject all
              </button>
              <button className="btn-primary" disabled={!Object.values(selected).some(Boolean)} onClick={() => decide('applied')}>
                Apply selected
              </button>
            </>
          }
        >
          {doc.extraction?.warning && <p className="ds-note">{doc.extraction.warning}</p>}
          {doc.error && <p className="ds-note ds-note--error">{doc.error}</p>}
          {Object.keys(fields).length === 0 ? (
            <p className="ds-body">No plan fields were found that the document states explicitly.</p>
          ) : (
            <div className="ds-table-wrap">
              <table className="ds-table">
                <thead>
                  <tr>
                    <th>Apply</th>
                    <th>Field</th>
                    <th>Proposed value</th>
                    <th>Evidence (verbatim)</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(fields).map(([k, f]) => (
                    <tr key={k}>
                      <td>
                        {APPLY[k] ? (
                          <input
                            type="checkbox"
                            aria-label={`Apply ${LABELS[k] ?? k}`}
                            checked={!!selected[k]}
                            onChange={(e) => setSelected({ ...selected, [k]: e.target.checked })}
                          />
                        ) : (
                          <span className="ds-faint" data-tip="Reference only">—</span>
                        )}
                      </td>
                      <td className="ds-row-label">{LABELS[k] ?? k}</td>
                      <td>{show(f.value)}</td>
                      <td>
                        <q className="doc-quote">{f.quote}</q>
                        <span className="ds-row-meta">{f.method}</span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {doc.extraction?.unsupported_discarded?.length ? (
            <p className="ds-faint" style={{ marginTop: 8 }}>
              Discarded (quote not found in the document):{' '}
              {doc.extraction.unsupported_discarded.map((k) => LABELS[k] ?? k).join(', ')}
            </p>
          ) : null}
        </Section>
      )}
    </div>
  );
};

export const DocumentsView: React.FC = () => (
  <div>
    <PageHeader
      title="Import documents"
      subtitle="Upload a pitch deck, business plan or company profile. ARGUS proposes profile fields with the passage each came from; nothing changes until you apply it."
    />
    <DocumentImport />
  </div>
);
