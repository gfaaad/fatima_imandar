import React from 'react';
import { ArrowRight } from 'lucide-react';
import { usePlan } from '../../context/PlanContext';
import { isPersistedId } from '../../services/apiService';
import { FORM_STEPS, FORM_STEP_COUNT, onboardingStatus } from '../../workflow/onboarding';
import { PageHeader } from '../ui/primitives';

/**
 * Shown in place of an analysis page until the expansion inputs are submitted.
 * Analysis always runs on a saved, complete plan, never on placeholder data.
 */
export const InputsRequired: React.FC = () => {
  const { activePlan, setActiveView } = usePlan();
  const status = onboardingStatus(activePlan, isPersistedId(activePlan.id));
  const started = status.completedSteps > 0;
  return (
    <div>
      <PageHeader
        title="Analysis not available yet"
        subtitle={
          started
            ? `Complete the expansion inputs to generate the analysis. ${status.completedSteps} of ${FORM_STEP_COUNT} steps done.`
            : 'Analysis is generated from your company, market, workforce and budget inputs.'
        }
        actions={
          <button type="button" className="btn-primary" onClick={() => setActiveView('onboarding')}>
            {started ? `Continue: ${FORM_STEPS[status.step - 1].label}` : 'Start expansion'} <ArrowRight size={15} />
          </button>
        }
      />
    </div>
  );
};
