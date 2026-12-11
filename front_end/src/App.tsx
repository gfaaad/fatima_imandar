import React, { Suspense, lazy } from 'react';
import { PlanProvider, usePlan } from './context/PlanContext';
import { AuthProvider, useAuth } from './auth/AuthContext';
import { SetPasswordView } from './components/auth/SetPasswordView';
import { LoginView } from './components/auth/LoginView';
import { SystemBanner } from './components/common/SystemBanner';
import { GlobalNavbar } from './components/navigation/GlobalNavbar';
import './styles/workspace.css';
import { GlobalFooter } from './components/navigation/GlobalFooter';
import { LandingPage } from './components/landing/LandingPage';
import { AIAssistantDrawer } from './components/assistant/AIAssistantDrawer';
import { SourcesModal } from './components/sources/SourcesModal';
import { SavedPlansModal } from './components/plans/SavedPlansModal';
import { InputsRequired } from './components/common/InputsRequired';
import { isPersistedId } from './services/apiService';
import { onboardingStatus } from './workflow/onboarding';

/** Views usable before the expansion inputs are submitted. Every other view is analysis. */
const INPUT_VIEWS = new Set(['onboarding', 'documents']);

/** Pages load on first use, so the home page does not download every view (or the map library). */
const page = <K extends string>(load: () => Promise<Record<K, React.ComponentType>>, name: K) =>
  lazy(() => load().then((m) => ({ default: m[name] })));

const VIEWS: Record<string, React.LazyExoticComponent<React.ComponentType>> = {
  onboarding: page(() => import('./components/onboarding/OnboardingWizard'), 'OnboardingWizard'),
  factors: page(() => import('./components/factors/FactorsView'), 'FactorsView'),
  overview: page(() => import('./components/dashboard/DashboardOverview'), 'DashboardOverview'),
  explorer: page(() => import('./components/explorer/CountryExplorer'), 'CountryExplorer'),
  comparison: page(() => import('./components/comparison/CountryComparisonView'), 'CountryComparisonView'),
  costs: page(() => import('./components/costs/CostsView'), 'CostsView'),
  labour: page(() => import('./components/labour/LabourView'), 'LabourView'),
  tax: page(() => import('./components/tax/TaxView'), 'TaxView'),
  regulations: page(() => import('./components/regulations/RegulationsView'), 'RegulationsView'),
  competitors: page(() => import('./components/map/CompetitorLandscapeView'), 'CompetitorLandscapeView'),
  market: page(() => import('./components/market/MarketView'), 'MarketView'),
  risk: page(() => import('./components/risk/RiskView'), 'RiskView'),
  simulator: page(() => import('./components/simulator/ScenarioSimulatorView'), 'ScenarioSimulatorView'),
  roadmap: page(() => import('./components/roadmap/RoadmapView'), 'RoadmapView'),
  documents: page(() => import('./components/documents/DocumentsView'), 'DocumentsView'),
  reports: page(() => import('./components/reports/ReportView'), 'ReportView'),
};

const AppContent: React.FC = () => {
  const { activeView, activePlan } = usePlan();
  const inputsComplete = onboardingStatus(activePlan, isPersistedId(activePlan.id)).completed;
  const locked = !INPUT_VIEWS.has(activeView) && !inputsComplete;
  const View = VIEWS[activeView];

  return (
    <div className="app-shell">
      <SystemBanner />
      {/* Universal Top Horizontal Navigation */}
      <GlobalNavbar />

      {activeView === 'landing' ? (
        <main className="app-main-canvas landing-canvas">
          <LandingPage />
        </main>
      ) : (
        /* Full-width workspace; the top navigation is the only navigation. */
        <div className="workflow-layout">
          <main className="app-main-canvas workflow-main">
            {locked ? (
              <InputsRequired />
            ) : View ? (
              <Suspense fallback={<p className="ds-muted" aria-busy="true">Loading…</p>}>
                <View />
              </Suspense>
            ) : null}
          </main>
        </div>
      )}

      {/* Universal Institutional Footer */}
      <GlobalFooter />

      {/* Slide-over & Modal Overlays */}
      <AIAssistantDrawer />
      <SourcesModal />
      <SavedPlansModal />
    </div>
  );
};

const AuthGate: React.FC = () => {
  const { enabled, ready, session, recovering } = useAuth();
  if (!ready) {
    return <div className="auth-shell" aria-busy="true">Loading…</div>;
  }
  if (enabled && !session) {
    return <LoginView />;
  }
  if (enabled && recovering) {
    return <SetPasswordView />;
  }
  // Re-mount the plan state per user so one account's data never leaks into the next.
  return (
    <PlanProvider key={session?.user.id ?? 'dev'}>
      <AppContent />
    </PlanProvider>
  );
};

export function App() {
  return (
    <AuthProvider>
      <AuthGate />
    </AuthProvider>
  );
}

export default App;
