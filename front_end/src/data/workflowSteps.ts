/** The 11-step guided workflow. Position and completion are saved with the plan, so work resumes where it stopped. */
export const WORKFLOW_STEPS: { id: string; label: string; view: string }[] = [
  { id: 'profile', label: 'Company profile', view: 'onboarding' },
  { id: 'documents', label: 'Import documents', view: 'documents' },
  { id: 'countries', label: 'Compare countries', view: 'comparison' },
  { id: 'market', label: 'Market', view: 'market' },
  { id: 'competitors', label: 'Competitors', view: 'competitors' },
  { id: 'regulations', label: 'Regulations', view: 'regulations' },
  { id: 'workforce', label: 'Workforce', view: 'labour' },
  { id: 'costs', label: 'Costs & tax', view: 'costs' },
  { id: 'risk', label: 'Risk', view: 'risk' },
  { id: 'simulation', label: 'Simulation', view: 'simulator' },
  { id: 'report', label: 'Report', view: 'reports' },
];
