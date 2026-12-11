import React from 'react';
import { ArrowRight } from 'lucide-react';
import { usePlan } from '../../context/PlanContext';
import { isPersistedId } from '../../services/apiService';
import { FORM_STEPS, FORM_STEP_COUNT, onboardingStatus } from '../../workflow/onboarding';
import './expansionEntry.css';

/**
 * Homepage entry into the expansion form: start it, resume it at the last
 * incomplete step, or open the analysis once it has been submitted.
 */
export const ExpansionEntry: React.FC = () => {
  const { activePlan, setActiveView, startNewPlan } = usePlan();
  const status = onboardingStatus(activePlan, isPersistedId(activePlan.id));
  const started = status.completed || !!activePlan.workflowState?.onboarding?.step;
  const next = FORM_STEPS[status.step - 1];

  const open = (view: string) => {
    setActiveView(view);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const title = status.completed
    ? 'Your expansion inputs are complete'
    : started
      ? 'Continue your expansion plan'
      : 'Start your expansion plan';

  return (
    <section className="xe" aria-labelledby="xe-title">
      <div className="xe__inner">
        <div className="xe__text">
          <p className="xe__eyebrow">Expansion plan</p>
          <h2 className="xe__title" id="xe-title">
            {title}
          </h2>
          <p className="xe__sub">
            {status.completed ? (
              <>
                Analysis for <strong>{activePlan.profile.name}</strong> is generated from the inputs you submitted.
              </>
            ) : started ? (
              <>
                {status.completedSteps} of {FORM_STEP_COUNT} steps complete. Next: <strong>{next.label}</strong>.
              </>
            ) : (
              <>Five short steps. Analysis is generated from your answers.</>
            )}
          </p>
        </div>

        <ol className="xe__steps" aria-label={`${status.completedSteps} of ${FORM_STEP_COUNT} steps complete`}>
          {FORM_STEPS.map((s, i) => (
            <li key={s.id} className={i < status.completedSteps ? 'is-done' : ''}>
              <span className="xe__bar" aria-hidden />
              <span className="xe__label">
                {s.label}
                {'optional' in s && s.optional ? <span className="xe__opt"> · optional</span> : null}
              </span>
            </li>
          ))}
        </ol>

        <div className="xe__actions">
          {status.completed ? (
            <>
              <button type="button" className="btn-primary xe__cta" onClick={() => open('overview')}>
                Open analysis <ArrowRight size={15} aria-hidden />
              </button>
              <button type="button" className="xe__link" onClick={() => open('onboarding')}>
                Edit inputs
              </button>
              <button
                type="button"
                className="xe__link"
                onClick={() => {
                  startNewPlan();
                  window.scrollTo({ top: 0, behavior: 'smooth' });
                }}
              >
                New expansion
              </button>
            </>
          ) : (
            <button type="button" className="btn-primary xe__cta" onClick={() => open('onboarding')}>
              {started ? 'Continue expansion' : 'Start expansion'} <ArrowRight size={15} aria-hidden />
            </button>
          )}
        </div>
      </div>
    </section>
  );
};
