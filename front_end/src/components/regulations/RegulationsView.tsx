import { RegulatoryMonitorPanel } from './RegulatoryMonitorPanel';
import React, { useEffect, useState } from 'react';
import { AnswerText } from '../common/AnswerText';
import { usePlan } from '../../context/PlanContext';
import {
  ApiService,
  ApiError,
  type RegulatoryCoverageItem,
  type RegulatoryQueryResponse,
} from '../../services/apiService';
import { COUNTRIES_DATA } from '../../data/countriesData';
import { safeHttpUrl } from '../../utils/safe';
import { Search, ShieldAlert, ExternalLink, AlertCircle } from 'lucide-react';
import { CountrySwitch, PageHeader, Section } from '../ui/primitives';
import './regulations.css';

const MODE_LABEL: Record<RegulatoryQueryResponse['mode'], string> = {
  retrieval_augmented: 'AI answer grounded in cited passages',
  retrieval_only: 'Retrieved passages (AI synthesis unavailable)',
  no_answer: 'Not covered by indexed sources',
  unsupported: 'Jurisdiction not supported',
};

export const RegulationsView: React.FC = () => {
  const { selectedCountryCode, setSelectedCountryCode } = usePlan();
  const country = COUNTRIES_DATA[selectedCountryCode] || COUNTRIES_DATA['SG'];

  const [userQuery, setUserQuery] = useState('');
  const [ragResult, setRagResult] = useState<RegulatoryQueryResponse | null>(null);
  const [isQuerying, setIsQuerying] = useState(false);
  const [queryError, setQueryError] = useState<string | null>(null);
  const [coverage, setCoverage] = useState<RegulatoryCoverageItem[] | null>(null);
  const [coverageError, setCoverageError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    ApiService
      .getRegulatoryCoverage()
      .then((c) => alive && setCoverage(c))
      .catch((err) => alive && setCoverageError(err instanceof Error ? err.message : String(err)));
    return () => {
      alive = false;
    };
  }, []);

  const countryCoverage = coverage?.find((c) => c.country_code === country.code);
  const isRagAvailable = !!countryCoverage?.available;

  const sampleQueries = [
    'Can I hire 10 foreign customer-support employees?',
    'What are the company registration requirements?',
    'Do I need a local resident director?',
    'What corporate tax exemptions apply to my business?',
    'Does data protection law (PDPA/GDPR) apply to my company?',
  ];

  const handleSearch = async (queryText: string) => {
    const q = (queryText || userQuery).trim();
    if (q.length < 2 || isQuerying) return;
    setIsQuerying(true);
    setQueryError(null);
    try {
      setRagResult(await ApiService.queryRegulatoryAssistant({ query: q, country_code: country.code, top_k: 5 }));
    } catch (err) {
      setRagResult(null);
      setQueryError(err instanceof ApiError ? err.detail : err instanceof Error ? err.message : String(err));
    } finally {
      setIsQuerying(false);
    }
  };

  const switchCountry = (code: string) => {
    setSelectedCountryCode(code);
    setRagResult(null);
    setQueryError(null);
  };

  const indexStatus =
    coverage === null && !coverageError
      ? 'Checking index…'
      : coverageError
        ? `Regulatory service unreachable: ${coverageError}`
        : isRagAvailable
          ? `${countryCoverage?.indexed_chunks ?? 0} indexed passages from ${countryCoverage?.source_documents ?? 0} source document(s)`
          : `No official documents for ${country.name} are indexed yet`;

  return (
    <div>
      <PageHeader
        title={`Regulations — ${country.name}`}
        subtitle={
          <span className={isRagAvailable ? undefined : 'ds-warn'}>
            {indexStatus}
          </span>
        }
        actions={
          <CountrySwitch
            label="Jurisdiction"
            value={selectedCountryCode}
            onChange={switchCountry}
            options={['SG', 'AE', 'DE'].map((code) => ({ code, label: COUNTRIES_DATA[code].name, flag: COUNTRIES_DATA[code].flag }))}
          />
        }
      />

      {isRagAvailable ? (
        <section className="ds-section" aria-label="Ask a regulatory question">
          <form
            className="rg-ask"
            onSubmit={(e) => {
              e.preventDefault();
              handleSearch(userQuery);
            }}
          >
            <Search size={16} aria-hidden className="rg-ask__icon" />
            <input
              type="text"
              aria-label={`Regulatory question about ${country.name}`}
              placeholder={`Ask about ${country.name}: visa quotas, director rules, corporate tax…`}
              value={userQuery}
              onChange={(e) => setUserQuery(e.target.value)}
            />
            <button type="submit" className="btn-primary btn-sm" disabled={isQuerying}>
              {isQuerying ? 'Searching…' : 'Ask'}
            </button>
          </form>
          <div className="rg-suggest" aria-label="Suggested questions">
            {sampleQueries.map((sq) => (
              <button
                key={sq}
                type="button"
                className="ds-link"
                onClick={() => {
                  setUserQuery(sq);
                  handleSearch(sq);
                }}
              >
                {sq}
              </button>
            ))}
          </div>
        </section>
      ) : (
        <p className="ds-note" role="status">
          <AlertCircle size={15} aria-hidden style={{ flexShrink: 0, marginTop: 2 }} />
          <span>
            Questions about {country.name} cannot be answered until its official documents are ingested. The authorities
            below are the competent sources.
            {coverage && coverage.some((c) => c.available) &&
              ` Indexed jurisdictions: ${coverage.filter((c) => c.available).map((c) => c.country_name).join(', ')}.`}
          </span>
        </p>
      )}

      {queryError && (
        <p className="ds-note ds-note--error" role="alert">
          <AlertCircle size={15} aria-hidden style={{ flexShrink: 0, marginTop: 2 }} />
          <span>
            The question could not be answered. {queryError}
          </span>
        </p>
      )}

      {ragResult && (
        <Section
          id="rg-answer"
          title={MODE_LABEL[ragResult.mode]}
          actions={
            <span className="ds-faint">
              {ragResult.chunks.length} passage{ragResult.chunks.length === 1 ? '' : 's'}
              {ragResult.model ? ` · ${ragResult.model}` : ''}
            </span>
          }
        >
          {ragResult.notice && (
            <p className="ds-note">
              <AlertCircle size={15} aria-hidden style={{ flexShrink: 0, marginTop: 2 }} />
              <span>{ragResult.notice}</span>
            </p>
          )}
          <div className="rg-answer"><AnswerText text={ragResult.answer} /></div>

          {ragResult.chunks.length > 0 && (
            <>
              <h3 className="ds-subhead">Source passages</h3>
              <ol className="rg-passages">
                {ragResult.chunks.map((chunk, idx) => {
                  const url = safeHttpUrl(chunk.source_url);
                  const cited = ragResult.citations.includes(idx + 1);
                  return (
                    <li key={`${chunk.source}-${chunk.chunk_id}`} className={cited ? 'is-cited' : undefined}>
                      <div className="rg-passage-head">
                        <span className="ds-row-label">
                          [{idx + 1}] {chunk.section}
                          {cited && <span className="ds-lead-tag" style={{ marginLeft: 8 }}>cited</span>}
                        </span>
                        {url && (
                          <a className="ds-icon-btn" href={url} target="_blank" rel="noopener noreferrer" aria-label="Open official source" data-tip="Official source">
                            <ExternalLink size={14} aria-hidden />
                          </a>
                        )}
                      </div>
                      <span className="ds-row-meta">
                        {chunk.document_title || chunk.source}
                        {chunk.authority ? ` · ${chunk.authority}` : ''}
                        {chunk.retrieved_at ? ` · retrieved ${chunk.retrieved_at}` : ''}
                        {` · ${chunk.score_type === 'cosine_similarity' ? 'similarity' : 'keyword match'} ${chunk.similarity.toFixed(2)}`}
                      </span>
                      <details className="rg-passage-text">
                        <summary>Show passage</summary>
                        <div>{chunk.text}</div>
                      </details>
                    </li>
                  );
                })}
              </ol>
            </>
          )}
          <p className="ds-faint" style={{ display: 'flex', gap: 6, marginTop: 16 }}>
            <ShieldAlert size={14} aria-hidden style={{ flexShrink: 0, marginTop: 1 }} />
            <span>{ragResult.disclaimer}</span>
          </p>
        </Section>
      )}

      <Section id="rg-authorities" title="Official authorities">
        <div className="ds-table-wrap">
          <table className="ds-table">
            <tbody>
              {country.officialSources.map((src) => {
                const url = safeHttpUrl(src.url);
                return (
                  <tr key={src.name}>
                    <td className="ds-row-label">{src.name}</td>
                    <td className="ds-muted" style={{ width: 160 }}>{src.type}</td>
                    <td style={{ width: 48, textAlign: 'right' }}>
                      {url && (
                        <a className="ds-icon-btn" href={url} target="_blank" rel="noopener noreferrer" aria-label={`Open ${src.name}`} data-tip="Open website">
                          <ExternalLink size={14} aria-hidden />
                        </a>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Section>

      <RegulatoryMonitorPanel />
    </div>
  );
};
