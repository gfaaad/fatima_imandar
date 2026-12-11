import React from 'react';
import { usePlan } from '../../context/PlanContext';
import { WORKFLOW_STEPS } from '../../data/workflowSteps';

export const WorkflowStepper: React.FC = () => {
  const { activePlan, updatePlan, activeView, setActiveView } = usePlan();
  if (activeView === 'landing') return null;
  const completed = new Set(activePlan.workflowState?.completed ?? []);
  const currentIdx = WORKFLOW_STEPS.findIndex((s) => s.view === activeView);

  const go = (idx: number) => {
    const step = WORKFLOW_STEPS[idx];
    updatePlan({ currentStep: idx + 1 });
    setActiveView(step.view);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const markDone = () => {
    if (currentIdx < 0) return;
    const next = new Set(completed);
    next.add(WORKFLOW_STEPS[currentIdx].id);
    const nextIdx = Math.min(currentIdx + 1, WORKFLOW_STEPS.length - 1);
    updatePlan({ workflowState: { ...activePlan.workflowState, completed: [...next] }, currentStep: nextIdx + 1 });
    setActiveView(WORKFLOW_STEPS[nextIdx].view);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  return (
    <nav aria-label="Guided workflow" className="subnav-strip">
      <div className="subnav-container" style={{ alignItems: 'center' }}>
        <span style={{ fontSize: 11, color: 'var(--text-muted)', marginRight: 6, flexShrink: 0, whiteSpace: 'nowrap' }}>
          {completed.size}/{WORKFLOW_STEPS.length} done
        </span>
        {WORKFLOW_STEPS.map((s, i) => (
          <button key={s.id} type="button" className={`subnav-tab ${i === currentIdx ? 'active' : ''}`}
            aria-current={i === currentIdx ? 'step' : undefined} onClick={() => go(i)}>
            <span aria-hidden>{completed.has(s.id) ? '✓' : i + 1}</span>
            <span>{s.label}</span>
          </button>
        ))}
        {currentIdx >= 0 && (
          <button type="button" className="btn-primary" style={{ marginLeft: 'auto', fontSize: 12, padding: '4px 10px', flexShrink: 0, whiteSpace: 'nowrap' }} onClick={markDone}>
            {completed.has(WORKFLOW_STEPS[currentIdx].id) ? 'Next step' : 'Mark done & continue'}
          </button>
        )}
      </div>
    </nav>
  );
};
