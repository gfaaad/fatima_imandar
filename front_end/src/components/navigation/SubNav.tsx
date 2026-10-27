import React from 'react';
import { usePlan } from '../../context/PlanContext';
import {
  LayoutDashboard,
  Compass,
  GitCompare,
  DollarSign,
  Scale,
  MapPin,
  Users,
  Building2,
  SlidersHorizontal,
  TrendingUp,
  ShieldAlert,
  Sliders,
  FileText,
  Sparkles,
} from 'lucide-react';

export const SubNav: React.FC = () => {
  const { activeView, setActiveView } = usePlan();

  if (activeView === 'landing') return null;

  const tabs = [
    { id: 'overview', label: 'Overview', icon: LayoutDashboard },
    { id: 'onboarding', label: 'Configurator', icon: Sparkles },
    { id: 'comparison', label: 'Comparison', icon: GitCompare },
    { id: 'competitors', label: 'Competitor Map', icon: MapPin },
    { id: 'regulations', label: 'Regulations', icon: Scale },
    { id: 'costs', label: 'Costs', icon: DollarSign },
    { id: 'labour', label: 'Workforce', icon: Users },
    { id: 'tax', label: 'Tax & Finance', icon: Building2 },
    { id: 'factors', label: 'Factors', icon: SlidersHorizontal },
    { id: 'market', label: 'Market', icon: TrendingUp },
    { id: 'risk', label: 'Risk', icon: ShieldAlert },
    { id: 'simulator', label: 'Simulator', icon: Sliders },
    { id: 'roadmap', label: 'Roadmap', icon: Compass },
    { id: 'reports', label: 'Reports', icon: FileText },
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
