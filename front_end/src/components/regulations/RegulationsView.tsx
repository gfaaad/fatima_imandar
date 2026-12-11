import { RegulatoryMonitorPanel } from './RegulatoryMonitorPanel';
import React, { useEffect, useState } from 'react';
import { usePlan } from '../../context/PlanContext';
import {
  apiService,
  ApiError,
  type RegulatoryCoverageItem,
  type RegulatoryQueryResponse,
} from '../../services/apiService';
import { COUNTRIES_DATA } from '../../data/countriesData';
import { safeHttpUrl } from '../../utils/safe';
import {
  Search,
  ShieldAlert,
  ExternalLink,
  Sparkles,
  BookOpen,
  ShieldCheck,
  AlertCircle,
} from 'lucide-react';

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
    apiService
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
      setRagResult(await apiService.queryRegulatoryAssistant({ query: q, country_code: country.code, top_k: 5 }));
    } catch (err) {
      setRagResult(null);
      setQueryError(err instanceof ApiError ? err.detail : err instanceof Error ? err.message : String(err));
    } finally {
      setIsQuerying(false);
    }
  };

  return (
    <div>
      {/* Page Header & Country Switcher */}
      <div className="flex-between" style={{ marginBottom: '20px', flexWrap: 'wrap', gap: '12px' }}>
        <div>
          <div style={{ fontSize: '11px', fontWeight: 800, color: 'var(--color-primary-blue)', textTransform: 'uppercase', letterSpacing: '0.6px' }}>
            STATUTORY GROUNDED INTELLIGENCE
          </div>
          <h1 style={{ fontSize: '24px', fontWeight: 800, color: 'var(--color-dark-navy)', marginTop: '2px' }}>
            REGULATORY INTELLIGENCE ({country.name.toUpperCase()})
          </h1>
          <p style={{ fontSize: '13px', color: 'var(--text-muted)' }}>
            Statutory legal and tax intelligence grounded in curated official government sources.
          </p>
        </div>

        <div style={{ display: 'flex', gap: '6px' }}>
          {['SG', 'AE', 'DE'].map((code) => {
            const c = COUNTRIES_DATA[code];
            const isSelected = selectedCountryCode === code;
            return (
              <button
                key={code}
                type="button"
                style={{
                  padding: '7px 14px',
                  borderRadius: 'var(--radius-sm)',
                  border: isSelected ? '1px solid var(--color-primary-blue)' : '1px solid var(--border-color)',
                  backgroundColor: isSelected ? 'var(--color-primary-blue)' : '#FFFFFF',
                  color: isSelected ? '#FFFFFF' : 'var(--text-primary)',
                  fontWeight: isSelected ? 800 : 500,
                  fontSize: '12px',
                  cursor: 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '6px',
                  transition: 'all 0.15s ease',
                  boxShadow: isSelected ? 'var(--shadow-sm)' : 'none',
                }}
                onClick={() => {
                  setSelectedCountryCode(code);
                  setRagResult(null);
                  setQueryError(null);
                }}
              >
                <span>{c.flag}</span>
                <span>{c.name}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* RAG Availability Status Strip */}
      <div
        className="argus-card"
        style={{
          marginBottom: '20px',
          padding: '16px 20px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          backgroundColor: isRagAvailable ? 'rgba(0, 62, 143, 0.05)' : '#F8FAFC',
          border: isRagAvailable ? '1px solid rgba(0, 62, 143, 0.25)' : '1px solid var(--border-color)',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <div
            style={{
              width: '10px',
              height: '10px',
              borderRadius: '50%',
              backgroundColor: isRagAvailable ? '#003E8F' : '#718096',
              boxShadow: isRagAvailable ? '0 0 8px rgba(0, 62, 143, 0.5)' : 'none',
            }}
          />
          <div>
            <div style={{ fontSize: '12px', fontWeight: 800, color: isRagAvailable ? '#003E8F' : '#718096', textTransform: 'uppercase' }}>
              {coverage === null && !coverageError
                ? `${country.name.toUpperCase()} — CHECKING INDEX…`
                : isRagAvailable
                  ? `${country.name.toUpperCase()} — INDEXED SOURCES AVAILABLE`
                  : `${country.name.toUpperCase()} — NO INDEXED SOURCES`}
            </div>
            <div style={{ fontSize: '11px', color: 'var(--text-secondary)', marginTop: '1px' }}>
              {coverageError
                ? `Regulatory service unreachable: ${coverageError}`
                : isRagAvailable
                  ? `${countryCoverage?.indexed_chunks ?? 0} indexed passages from ${countryCoverage?.source_documents ?? 0} source document(s). Answers cite the passages they use.`
                  : `No official documents for ${country.name} have been indexed yet. Questions cannot be answered until they are.`}
            </div>
          </div>
        </div>

        {isRagAvailable && (
          <span
            className="tag-chip"
            style={{
              fontSize: '11px',
              backgroundColor: 'var(--color-light-blue)',
              color: 'var(--color-primary-blue)',
              borderColor: 'rgba(0, 62, 143, 0.2)',
              fontWeight: 700,
            }}
          >
            <ShieldCheck size={13} /> {country.officialSources.length} Reference links
          </span>
        )}
      </div>

      {/* Knowledge Sources Grid */}
      {isRagAvailable && (
        <div className="grid-4" style={{ gap: '12px', marginBottom: '24px' }}>
          {country.officialSources.map((s, idx) => (
            <div
              key={idx}
              style={{
                padding: '12px 14px',
                borderRadius: '8px',
                backgroundColor: '#FFFFFF',
                border: '1px solid var(--border-color)',
                boxShadow: 'var(--shadow-sm)',
              }}
            >
              <div className="flex-between">
                <span
                  className="tag-chip"
                  style={{
                    fontSize: '10px',
                    backgroundColor: 'var(--color-light-blue)',
                    color: 'var(--color-primary-blue)',
                    borderColor: 'rgba(0, 62, 143, 0.2)',
                  }}
                >
                  {s.type}
                </span>
                <a
                  href={safeHttpUrl(s.url) ?? undefined}
                  target="_blank"
                  rel="noopener noreferrer"
                  style={{ color: 'var(--color-primary-blue)', display: 'inline-flex', alignItems: 'center', gap: '2px', fontSize: '11px' }}
                >
                  <ExternalLink size={12} />
                </a>
              </div>
              <strong style={{ fontSize: '13px', color: 'var(--color-dark-navy)', display: 'block', marginTop: '6px' }}>
                {s.name}
              </strong>
            </div>
          ))}
        </div>
      )}

      {/* RAG Search Engine Query Box */}
      {isRagAvailable ? (
        <div className="argus-card" style={{ marginBottom: '24px', padding: '24px' }}>
          <div style={{ fontSize: '11px', fontWeight: 800, color: 'var(--color-primary-blue)', textTransform: 'uppercase', marginBottom: '8px' }}>
            GROUNDED REGULATORY SEARCH
          </div>

          <div style={{ display: 'flex', gap: '10px', marginBottom: '14px', flexWrap: 'wrap' }}>
            <div className="search-input-wrapper" style={{ flex: 1, minWidth: '280px' }}>
              <Search className="search-icon" />
              <input
                type="text"
                className="search-input"
                style={{ padding: '12px 14px 12px 38px', fontSize: '13px' }}
                placeholder={`Ask any regulatory question about ${country.name} (e.g. visa quotas, director rules, corporate tax)...`}
                value={userQuery}
                onChange={(e) => setUserQuery(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleSearch(userQuery)}
              />
            </div>

            <button type="button" className="btn-primary" disabled={isQuerying} onClick={() => handleSearch(userQuery)}>
              <Sparkles size={15} /> {isQuerying ? 'Searching…' : 'Ask'}
            </button>
          </div>

          {/* Sample Prompts */}
          <div style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
            <span style={{ fontWeight: 700, marginRight: '8px', color: 'var(--text-primary)' }}>Quick Questions:</span>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px', marginTop: '6px' }}>
              {sampleQueries.map((sq, i) => (
                <button
                  key={i}
                  type="button"
                  className="btn-secondary btn-sm"
                  style={{ fontSize: '11px', padding: '5px 10px', backgroundColor: '#FFFFFF' }}
                  onClick={() => {
                    setUserQuery(sq);
                    handleSearch(sq);
                  }}
                >
                  {sq}
                </button>
              ))}
            </div>
          </div>
        </div>
      ) : (
        <div
          className="argus-card"
          style={{
            padding: '36px',
            textAlign: 'center',
            backgroundColor: '#FFFFFF',
            marginBottom: '24px',
          }}
        >
          <AlertCircle size={32} color="#718096" style={{ margin: '0 auto 12px' }} />
          <h3 style={{ fontSize: '16px', fontWeight: 800, color: 'var(--color-dark-navy)' }}>No indexed sources for {country.name}</h3>
          <p style={{ fontSize: '13px', color: 'var(--text-secondary)', maxWidth: '480px', margin: '6px auto 0' }}>
            Official documents for this jurisdiction have not been ingested yet. The reference links above point to the
            competent authorities.
            {coverage && coverage.some((c) => c.available) &&
              ` Indexed jurisdictions: ${coverage.filter((c) => c.available).map((c) => c.country_name).join(', ')}.`}
          </p>
        </div>
      )}

      {queryError && (
        <div className="argus-card" role="alert" style={{ marginBottom: '24px', borderLeft: '3px solid #B42318', fontSize: '13px' }}>
          <strong>The question could not be answered.</strong> {queryError}
        </div>
      )}

      {ragResult && (
        <div
          className="argus-card"
          style={{ marginBottom: '24px', borderTop: '3px solid var(--color-primary-blue)', backgroundColor: '#FFFFFF' }}
        >
          <div className="flex-between" style={{ borderBottom: '1px solid var(--border-color)', paddingBottom: '12px', marginBottom: '16px', gap: '8px', flexWrap: 'wrap' }}>
            <div className="flex-gap-2">
              <BookOpen size={18} color="var(--color-primary-blue)" />
              <strong style={{ fontSize: '14px', color: 'var(--color-dark-navy)' }}>{MODE_LABEL[ragResult.mode]}</strong>
            </div>
            <span className="tag-chip" style={{ fontSize: '11px', fontWeight: 700 }}>
              {ragResult.chunks.length} passage{ragResult.chunks.length === 1 ? '' : 's'}
              {ragResult.model ? ` · ${ragResult.model}` : ''}
            </span>
          </div>

          {ragResult.notice && (
            <div style={{ fontSize: '12px', color: 'var(--text-secondary)', marginBottom: '12px', display: 'flex', gap: '6px', alignItems: 'flex-start' }}>
              <AlertCircle size={14} style={{ flexShrink: 0, marginTop: '2px' }} />
              <span>{ragResult.notice}</span>
            </div>
          )}

          <div
            style={{
              fontSize: '14px',
              color: 'var(--text-primary)',
              lineHeight: 1.7,
              whiteSpace: 'pre-wrap',
              marginBottom: '20px',
              backgroundColor: 'var(--bg-card-subtle)',
              padding: '16px 20px',
              borderRadius: '8px',
              border: '1px solid var(--border-subtle)',
            }}
          >
            {ragResult.answer}
          </div>

          {ragResult.chunks.length > 0 && (
            <div style={{ marginBottom: '16px' }}>
              <h4 style={{ fontSize: '11px', fontWeight: 800, marginBottom: '10px', textTransform: 'uppercase', color: 'var(--color-dark-navy)' }}>
                Source passages
              </h4>
              <ol style={{ display: 'flex', flexDirection: 'column', gap: '8px', listStyle: 'none', padding: 0, margin: 0 }}>
                {ragResult.chunks.map((chunk, idx) => {
                  const url = safeHttpUrl(chunk.source_url);
                  const cited = ragResult.citations.includes(idx + 1);
                  return (
                    <li
                      key={`${chunk.source}-${chunk.chunk_id}`}
                      style={{
                        padding: '12px 16px',
                        backgroundColor: '#FFFFFF',
                        borderRadius: '6px',
                        border: cited ? '1px solid var(--color-primary-blue)' : '1px solid var(--border-color)',
                      }}
                    >
                      <div className="flex-between" style={{ marginBottom: '4px', gap: '8px' }}>
                        <strong style={{ fontSize: '13px', color: 'var(--color-dark-navy)' }}>
                          [{idx + 1}] {chunk.section}
                          {cited && <span style={{ fontWeight: 600, color: 'var(--color-primary-blue)' }}> · cited</span>}
                        </strong>
                        {url && (
                          <a
                            href={url}
                            target="_blank"
                            rel="noopener noreferrer"
                            style={{ fontSize: '11px', color: 'var(--color-primary-blue)', display: 'flex', alignItems: 'center', gap: '4px' }}
                          >
                            <span>Official source</span>
                            <ExternalLink size={12} />
                          </a>
                        )}
                      </div>
                      <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
                        {chunk.document_title || chunk.source}
                        {chunk.authority ? ` · ${chunk.authority}` : ''}
                        {chunk.retrieved_at ? ` · retrieved ${chunk.retrieved_at}` : ''}
                        {` · ${chunk.score_type === 'cosine_similarity' ? 'similarity' : 'keyword match'} ${chunk.similarity.toFixed(2)}`}
                      </div>
                      <details style={{ marginTop: '6px', fontSize: '12px' }}>
                        <summary style={{ cursor: 'pointer', color: 'var(--text-secondary)' }}>Show passage</summary>
                        <div style={{ whiteSpace: 'pre-wrap', marginTop: '6px', color: 'var(--text-primary)' }}>{chunk.text}</div>
                      </details>
                    </li>
                  );
                })}
              </ol>
            </div>
          )}

          <div className="card-financial" style={{ padding: '10px 14px', borderRadius: '6px', fontSize: '11px', display: 'flex', alignItems: 'center', gap: '8px' }}>
            <ShieldAlert size={15} style={{ flexShrink: 0 }} />
            <span>{ragResult.disclaimer}</span>
          </div>
        </div>
      )}

      <RegulatoryMonitorPanel />
    </div>
  );
};
