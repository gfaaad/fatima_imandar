import React from 'react';
import { usePlan } from '../../context/PlanContext';
import { LayoutDashboard, Compass, SlidersHorizontal, Building2 } from 'lucide-react';

export const SubNav: React.FC = () => {
  const { activeView, setActiveView } = usePlan();

  if (activeView === 'landing') return null;

  // Workflow steps live in WorkflowStepper; these are the supporting views outside the 11 steps.
  const tabs = [
    { id: 'overview', label: 'Overview', icon: LayoutDashboard },
    { id: 'factors', label: 'Factor weights', icon: SlidersHorizontal },
    { id: 'tax', label: 'Tax & Finance', icon: Building2 },
    { id: 'roadmap', label: 'Roadmap', icon: Compass },
  ];

  return (
    <div className="subnav-strip">
      <div className="subnav-container">
        {tabs.map((tab) => {
          const Icon = tab.icon;
          const isActive = activeView === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              className={`subnav-tab ${isActive ? 'active' : ''}`}
              onClick={() => {
                setActiveView(tab.id);
                window.scrollTo({ top: 0, behavior: 'smooth' });
              }}
            >
              <Icon size={13} />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
};
