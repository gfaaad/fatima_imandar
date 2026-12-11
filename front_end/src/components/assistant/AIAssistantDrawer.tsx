import React, { useEffect, useRef, useState } from 'react';
import { X, Send, Sparkles, BookOpen } from 'lucide-react';
import { usePlan } from '../../context/PlanContext';
import { AnswerText } from '../common/AnswerText';
import { safeHttpUrl } from '../../utils/safe';
import { ApiService, isPersistedId } from '../../services/apiService';
import { ScoringEngine } from '../../services/scoringEngine';
import { COUNTRIES_DATA } from '../../data/countriesData';
import { onboardingStatus } from '../../workflow/onboarding';


interface ChatMessage {
  id: string;
  sender: 'user' | 'assistant';
  text: string;
  timestamp: string;
  citations?: { title: string; source: string; url: string | null }[];
  notice?: string | null;
}

const nowLabel = () => new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

export const AIAssistantDrawer: React.FC = () => {
  const { isAssistantOpen, setIsAssistantOpen, activePlan, selectedCountryCode } = usePlan();
  const country = COUNTRIES_DATA[selectedCountryCode] || COUNTRIES_DATA['SG'];
  // Scores exist only for a submitted plan; before that the assistant answers regulatory questions only.
  const inputsComplete = onboardingStatus(activePlan, isPersistedId(activePlan.id)).completed;
  const scoreObj = inputsComplete ? ScoringEngine.calculateCountryScore(activePlan, country) : null;

  const [inputMessage, setInputMessage] = useState('');
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  // The greeting is derived on every render, so it always describes the plan that is open now.
  const sourcesNote = 'Answers cite the passages they rely on; anything the sources do not cover is reported as not covered.';
  const intro: ChatMessage = {
    id: 'intro',
    sender: 'assistant',
    text: scoreObj
      ? `I can answer regulatory questions from the indexed official sources for ${country.name}, and explain how the readiness score for **${activePlan.profile.name}** was calculated (currently **${scoreObj.readinessScore}/100** for ${country.name}).\n\n${sourcesNote}`
      : `I can answer regulatory questions from the indexed official sources for ${country.name}. Readiness scores are available after you submit your expansion inputs.\n\n${sourcesNote}`,
    timestamp: '',
  };

  const [isThinking, setIsThinking] = useState(false);

  // Show the newest question with its answer below it.
  const lastQuestionRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    lastQuestionRef.current?.scrollIntoView?.({ block: 'start', behavior: 'smooth' });
  }, [messages.length]);
  const lastQuestionId = messages.filter((m) => m.sender === 'user').at(-1)?.id;

  if (!isAssistantOpen) return null;

  const handleSend = async () => {
    if (!inputMessage.trim()) return;

    const userMsg: ChatMessage = {
      id: `usr-${Date.now()}`,
      sender: 'user',
      text: inputMessage,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };

    setMessages((prev) => [...prev, userMsg]);
    const queryText = inputMessage;
    setInputMessage('');
    setIsThinking(true);

    try {
      // Score questions are answered from the scoring engine's own computed factors.
      if (scoreObj && /\b(why|score|scored|recommend\w*)\b/i.test(queryText)) {
        const factors = [...scoreObj.factors].sort(
          (x, y) => Math.abs(y.scoreContribution) - Math.abs(x.scoreContribution),
        );
        const lines = factors.map(
          (f) => `• **${f.category} (${f.scoreContribution >= 0 ? '+' : ''}${f.scoreContribution}):** ${f.explanation}`,
        );
        const challenges = scoreObj.keyChallenges.length
          ? `\n\nMain constraints: ${scoreObj.keyChallenges.join('; ')}.`
          : '';
        setMessages((prev) => [
          ...prev,
          {
            id: `bot-${Date.now()}`,
            sender: 'assistant',
            text: `${country.name} scores **${scoreObj.readinessScore}/100** for ${activePlan.profile.name} under your current factor weights. Contributions:\n\n${lines.join('\n')}${challenges}`,
            timestamp: nowLabel(),
            notice: 'Computed by the ARGUS rule-based scoring model from your plan inputs and the country reference data.',
          },
        ]);
        return;
      }

      const res = await ApiService.queryRegulatoryAssistant({
        query: queryText,
        country_code: country.code,
        top_k: 4,
      });

      setMessages((prev) => [
        ...prev,
        {
          id: `bot-${Date.now()}`,
          sender: 'assistant',
          text: res.answer,
          timestamp: nowLabel(),
          citations: res.chunks.map((c) => ({
            title: c.section,
            source: c.document_title || c.source,
            url: safeHttpUrl(c.source_url),
          })),
          notice: res.notice,
        },
      ]);
    } catch (err) {
      // No client-side substitute: an unreachable service is reported as such.
      const detail = err instanceof Error ? err.message : String(err);
      setMessages((prev) => [
        ...prev,
        {
          id: `bot-${Date.now()}`,
          sender: 'assistant',
          text: 'The regulatory service could not be reached, so no answer was generated.',
          timestamp: nowLabel(),
          notice: detail,
        },
      ]);
    } finally {
      setIsThinking(false);
    }
  };


  return (
    <div
      style={{
        position: 'fixed',
        inset: 0,
        backgroundColor: 'rgba(11, 19, 43, 0.5)',
        backdropFilter: 'blur(3px)',
        zIndex: 1100, // above the navigation bar, which would otherwise cover the header
        display: 'flex',
        justifyContent: 'flex-end',
      }}
      onClick={() => setIsAssistantOpen(false)}
    >
      <div
        style={{
          width: '460px',
          maxWidth: '100vw',
          backgroundColor: 'var(--bg-card)',
          height: '100vh',
          display: 'flex',
          flexDirection: 'column',
          boxShadow: 'var(--shadow-xl)',
          borderLeft: '1px solid var(--border-subtle)',
        }}
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div
          style={{
            padding: '20px',
            backgroundColor: 'var(--bg-surface)',
            color: 'var(--text-primary)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            borderBottom: '1px solid var(--border-subtle)',
          }}
        >
          <div className="flex-gap-2">
            <div className="logo-badge" style={{ width: '30px', height: '30px', fontSize: '13px' }}>
              <Sparkles size={16} />
            </div>
            <div>
              <strong style={{ fontSize: '15px' }}>ARGUS AI Strategist</strong>
              <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>Context-Aware Expansion Assistant</div>
            </div>
          </div>
          <button
            onClick={() => setIsAssistantOpen(false)}
            aria-label="Close AI Advisor"
            style={{ background: 'none', border: 'none', color: 'var(--text-muted)', cursor: 'pointer' }}
          >
            <X size={20} />
          </button>
        </div>

        {/* Chat History */}
        <div style={{ flex: 1, padding: '20px', overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '16px' }}>
          {[intro, ...messages].map((m) => (
            <div
              key={m.id}
              ref={m.id === lastQuestionId ? lastQuestionRef : undefined}
              style={{
                alignSelf: m.sender === 'user' ? 'flex-end' : 'flex-start',
                maxWidth: '85%',
              }}
            >
              <div
                style={{
                  padding: '14px 16px',
                  borderRadius: '12px',
                  backgroundColor: m.sender === 'user' ? 'var(--accent-blue)' : 'var(--bg-elevated)',
                  color: m.sender === 'user' ? '#ffffff' : 'var(--text-primary)',
                  border: m.sender === 'user' ? 'none' : '1px solid var(--border-subtle)',
                  fontSize: '13px',
                  lineHeight: 1.6,
                  whiteSpace: 'pre-wrap',
                }}
              >
                {m.sender === 'user' ? m.text : <AnswerText text={m.text} />}

                {m.citations && m.citations.length > 0 && (
                  <div style={{ marginTop: '12px', paddingTop: '8px', borderTop: '1px solid var(--border-subtle)', fontSize: '11px' }}>
                    <div style={{ fontWeight: 700, color: 'var(--text-muted)', marginBottom: '4px' }}>CITATIONS & SOURCES:</div>
                    {m.citations.map((c, idx) => (
                      <div key={idx} style={{ color: 'var(--accent-blue)', display: 'flex', alignItems: 'center', gap: '4px' }}>
                        <BookOpen size={10} />
                        <span>[{idx + 1}]</span>
                        {c.url ? (
                          <a href={c.url} target="_blank" rel="noopener noreferrer" style={{ color: 'inherit' }}>
                            {c.source}: {c.title}
                          </a>
                        ) : (
                          <span>{c.source}: {c.title}</span>
                        )}
                      </div>
                    ))}
                  </div>
                )}
                {m.notice && (
                  <div style={{ marginTop: '8px', fontSize: '11px', color: 'var(--text-muted)', fontStyle: 'italic' }}>
                    {m.notice}
                  </div>
                )}
              </div>
              <div style={{ fontSize: '10px', color: 'var(--text-muted)', marginTop: '4px', textAlign: m.sender === 'user' ? 'right' : 'left' }}>
                {m.timestamp || null}
              </div>
            </div>
          ))}

          {isThinking && (
            <div
              style={{
                alignSelf: 'flex-start',
                maxWidth: '85%',
                padding: '12px 16px',
                borderRadius: '12px',
                backgroundColor: 'var(--ds-accent-soft)',
                border: '1px solid var(--ds-rule)',
                color: 'var(--ds-accent)',
                fontSize: '12px',
                display: 'flex',
                alignItems: 'center',
                gap: '8px',
              }}
            >
              <Sparkles size={14} />
              <span>Querying official statutory guide & vector database...</span>
            </div>
          )}
        </div>

        {/* Input Bar */}
        <div style={{ padding: '16px', borderTop: '1px solid var(--border-subtle)', backgroundColor: 'var(--bg-surface)' }}>
          <div className="flex-gap-2">
            <input
              type="text"
              className="form-input"
              placeholder="Ask AI about costs, visas, tax, or country comparison..."
              value={inputMessage}
              disabled={isThinking}
              onChange={(e) => setInputMessage(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && !isThinking && handleSend()}
            />
            <button className="btn-primary" onClick={handleSend} disabled={isThinking} style={{ padding: '10px 16px', opacity: isThinking ? 0.6 : 1 }}>
              <Send size={16} />
            </button>
          </div>
        </div>

      </div>
    </div>
  );
};
