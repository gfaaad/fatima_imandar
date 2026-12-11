import React from 'react';
import { PlanProvider, usePlan } from './context/PlanContext';
import { AuthProvider, useAuth } from './auth/AuthContext';
import { SetPasswordView } from './components/auth/SetPasswordView';
import { LoginView } from './components/auth/LoginView';
import { SystemBanner } from './components/common/SystemBanner';
import { GlobalNavbar } from './components/navigation/GlobalNavbar';
import { SubNav } from './components/navigation/SubNav';
import { WorkflowStepper } from './components/navigation/WorkflowStepper';
import { GlobalFooter } from './components/navigation/GlobalFooter';
import { LandingPage } from './components/landing/LandingPage';
import { OnboardingWizard } from './components/onboarding/OnboardingWizard';
import { FactorsView } from './components/factors/FactorsView';
import { DashboardOverview } from './components/dashboard/DashboardOverview';
import { CountryExplorer } from './components/explorer/CountryExplorer';
import { CountryComparisonView } from './components/comparison/CountryComparisonView';
import { CostsView } from './components/costs/CostsView';
import { LabourView } from './components/labour/LabourView';
import { TaxView } from './components/tax/TaxView';
import { RegulationsView } from './components/regulations/RegulationsView';
import { CompetitorLandscapeView } from './components/map/CompetitorLandscapeView';
import { MarketView } from './components/market/MarketView';
import { RiskView } from './components/risk/RiskView';
import { ScenarioSimulatorView } from './components/simulator/ScenarioSimulatorView';
import { RoadmapView } from './components/roadmap/RoadmapView';
import { DocumentsView } from './components/documents/DocumentsView';
import { ReportView } from './components/reports/ReportView';
import { AIAssistantDrawer } from './components/assistant/AIAssistantDrawer';
import { SourcesModal } from './components/sources/SourcesModal';
import { SavedPlansModal } from './components/plans/SavedPlansModal';

const AppContent: React.FC = () => {
  const { activeView } = usePlan();

  return (
    <div className="app-shell">
      <SystemBanner />
      {/* Universal Top Horizontal Navigation */}
      <GlobalNavbar />

      {/* Secondary Horizontal Sub-Nav for Inner Expansion Modules */}
      <div className="subnav-sticky">
        <WorkflowStepper />
        <SubNav />
      </div>

      {/* Main View Canvas */}
      <main className={`app-main-canvas ${activeView === 'landing' ? 'landing-canvas' : 'tool-canvas'}`}>
        {activeView === 'landing' && <LandingPage />}
        {activeView === 'overview' && <DashboardOverview />}
        {activeView === 'onboarding' && <OnboardingWizard />}
        {activeView === 'factors' && <FactorsView />}
        {activeView === 'explorer' && <CountryExplorer />}
        {activeView === 'comparison' && <CountryComparisonView />}
        {activeView === 'costs' && <CostsView />}
        {activeView === 'labour' && <LabourView />}
        {activeView === 'tax' && <TaxView />}
        {activeView === 'regulations' && <RegulationsView />}
        {activeView === 'competitors' && <CompetitorLandscapeView />}
        {activeView === 'market' && <MarketView />}
        {activeView === 'risk' && <RiskView />}
        {activeView === 'simulator' && <ScenarioSimulatorView />}
        {activeView === 'roadmap' && <RoadmapView />}
        {activeView === 'documents' && <DocumentsView />}
        {activeView === 'reports' && <ReportView />}
      </main>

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
