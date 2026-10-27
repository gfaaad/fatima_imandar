import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import type {
  CurrencyCode,
  ExpansionPlan,
  FactorWeights,
  NotificationItem,
  CompanyRecord,
} from '../types';
import { DEFAULT_EXPANSION_PLAN } from '../data/mockPlans';
import { ApiService, ApiError } from '../services/apiService';
import { CurrencyService } from '../services/currencyService';

interface PlanContextType {
  activePlan: ExpansionPlan;
  setActivePlan: (plan: ExpansionPlan) => void;
  updatePlan: (updates: Partial<ExpansionPlan>) => void;
  setCostOverride: (itemId: string, amount: number) => void;
  resetCostOverrides: () => void;
  updateFactorWeights: (weights: FactorWeights) => void;
  activeView: string;
  setActiveView: (view: string) => void;
  currency: CurrencyCode;
  setCurrency: (currency: CurrencyCode) => void;
  selectedCountryCode: string;
  setSelectedCountryCode: (code: string) => void;
  isExplainModalOpen: boolean;
  setIsExplainModalOpen: (open: boolean) => void;
  isAssistantOpen: boolean;
  setIsAssistantOpen: (open: boolean) => void;
  isSourcesOpen: boolean;
  setIsSourcesOpen: (open: boolean) => void;
  isSavedPlansOpen: boolean;
  setIsSavedPlansOpen: (open: boolean) => void;
  savedPlans: ExpansionPlan[];
  companies: CompanyRecord[];
  isLoading: boolean;
  apiError: string | null;
  clearApiError: () => void;
  fetchSavedPlans: () => Promise<void>;
  savePlanToApi: (planToSave?: ExpansionPlan) => Promise<ExpansionPlan | null>;
  deletePlanFromApi: (planId: string) => Promise<boolean>;
  selectPlanById: (planId: string) => Promise<void>;
  notifications: NotificationItem[];
  toggleChecklistItem: (id: string) => void;
  resetToDemo: () => void;
}

const PlanContext = createContext<PlanContextType | undefined>(undefined);

export const PlanProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [activePlan, setActivePlan] = useState<ExpansionPlan>(DEFAULT_EXPANSION_PLAN);
  const [activeView, setActiveView] = useState<string>('landing');
  const [currency, setCurrency] = useState<CurrencyCode>('INR');
  const [selectedCountryCode, setSelectedCountryCode] = useState<string>('SG');

  // Modals
  const [isExplainModalOpen, setIsExplainModalOpen] = useState(false);
  const [isAssistantOpen, setIsAssistantOpen] = useState(false);
  const [isSourcesOpen, setIsSourcesOpen] = useState(false);
  const [isSavedPlansOpen, setIsSavedPlansOpen] = useState(false);

  // Live Database State
  const [savedPlans, setSavedPlans] = useState<ExpansionPlan[]>([]);
  const [companies, setCompanies] = useState<CompanyRecord[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [apiError, setApiError] = useState<string | null>(null);

  const [notifications] = useState<NotificationItem[]>([
    { id: 'n1', title: 'Singapore Tax Update 2026', message: 'Startup Tax Exemption scheme updated by IRAS.', date: '2 hours ago', read: false, type: 'update' },
    { id: 'n2', title: 'Checklist Alert', message: 'You have 12 incomplete expansion tasks for Singapore.', date: '1 day ago', read: false, type: 'warning' },
    { id: 'n3', title: 'UAE Freezone Regulatory Change', message: 'New DIFC substance rules announced.', date: '3 days ago', read: true, type: 'info' },
  ]);

  const clearApiError = () => setApiError(null);

  // Fetch saved plans & companies from FastAPI/Supabase
  const fetchSavedPlans = useCallback(async () => {
    setIsLoading(true);
    setApiError(null);
    try {
      const [fetchedPlans, fetchedCompanies] = await Promise.all([
        ApiService.getPlans(),
        ApiService.getCompanies().catch(() => []),
      ]);

      setSavedPlans(fetchedPlans);
      setCompanies(fetchedCompanies);

      // If database has saved plans, select the latest plan
      if (fetchedPlans.length > 0) {
        try {
          const detailed = await ApiService.getPlan(fetchedPlans[0].id);
          setActivePlan(detailed);
          setSelectedCountryCode(detailed.targetCountryCode);
          setCurrency(detailed.profile.homeCurrency);
        } catch {
          setActivePlan(fetchedPlans[0]);
        }
      }
    } catch (err) {
      const msg = err instanceof ApiError ? err.detail : (err as Error).message;
      console.error('Failed to load plans from backend:', msg);
      setApiError(`Could not load plans from server: ${msg}`);
    } finally {
      setIsLoading(false);
    }
  }, []);

  // Initial data load on mount
  useEffect(() => {
    fetchSavedPlans();
    CurrencyService.syncLiveRates();
  }, [fetchSavedPlans]);

  // Load a specific plan by ID including full workforce
  const selectPlanById = async (planId: string) => {
    setIsLoading(true);
    setApiError(null);
    try {
      const fullPlan = await ApiService.getPlan(planId);
      setActivePlan(fullPlan);
      setSelectedCountryCode(fullPlan.targetCountryCode);
      setCurrency(fullPlan.profile.homeCurrency);
    } catch (err) {
      const msg = err instanceof ApiError ? err.detail : (err as Error).message;
      setApiError(`Failed to load plan details: ${msg}`);
    } finally {
      setIsLoading(false);
    }
  };

  // Persist plan to FastAPI + Supabase
  const savePlanToApi = async (planToSave?: ExpansionPlan): Promise<ExpansionPlan | null> => {
    const target = planToSave || activePlan;
    setIsLoading(true);
    setApiError(null);
    try {
      const created = await ApiService.createPlan(target, target.companyId);
      setActivePlan(created);
      setSavedPlans((prev) => [created, ...prev.filter((p) => p.id !== created.id)]);
      setSelectedCountryCode(created.targetCountryCode);
      setCurrency(created.profile.homeCurrency);
      return created;
    } catch (err) {
      const msg = err instanceof ApiError ? err.detail : (err as Error).message;
      console.error('Save plan error:', msg);
      setApiError(`Failed to save plan to database: ${msg}`);
      return null;
    } finally {
      setIsLoading(false);
    }
  };

  // Delete plan from FastAPI + Supabase
  const deletePlanFromApi = async (planId: string): Promise<boolean> => {
    setIsLoading(true);
    setApiError(null);
    try {
      await ApiService.deletePlan(planId);
      setSavedPlans((prev) => prev.filter((p) => p.id !== planId));

      // If active plan was deleted, reset or pick next
      if (activePlan.id === planId) {
        const remaining = savedPlans.filter((p) => p.id !== planId);
        if (remaining.length > 0) {
          selectPlanById(remaining[0].id);
        } else {
          setActivePlan(DEFAULT_EXPANSION_PLAN);
        }
      }
      return true;
    } catch (err) {
      const msg = err instanceof ApiError ? err.detail : (err as Error).message;
      setApiError(`Failed to delete plan: ${msg}`);
      return false;
    } finally {
      setIsLoading(false);
    }
  };

  // Local update with background persistence if saved plan
  const updatePlan = (updates: Partial<ExpansionPlan>) => {
    setActivePlan((prev) => {
      const updated = {
        ...prev,
        ...updates,
        updatedAt: new Date().toISOString().split('T')[0],
      };

      setSavedPlans((plans) => plans.map((p) => (p.id === updated.id ? updated : p)));

      // If the plan has an existing database UUID, sync changes in background
      const isSaved = savedPlans.some((p) => p.id === prev.id);
      if (isSaved) {
        ApiService.updatePlan(prev.id, updates).catch((err) => {
          console.warn('Background sync failed:', err);
        });
      }

      return updated;
    });
  };

  const setCostOverride = (itemId: string, amount: number) => {
    setActivePlan((prev) => {
      const newOverrides = {
        ...(prev.costOverrides || {}),
        [itemId]: amount,
      };
      const updated = {
        ...prev,
        costOverrides: newOverrides,
        updatedAt: new Date().toISOString().split('T')[0],
      };

      const isSaved = savedPlans.some((p) => p.id === prev.id);
      if (isSaved) {
        ApiService.updatePlan(prev.id, { costOverrides: newOverrides }).catch(() => {});
      }

      return updated;
    });
  };

  const resetCostOverrides = () => {
    setActivePlan((prev) => {
      const updated = {
        ...prev,
        costOverrides: {},
        updatedAt: new Date().toISOString().split('T')[0],
      };
      const isSaved = savedPlans.some((p) => p.id === prev.id);
      if (isSaved) {
        ApiService.updatePlan(prev.id, { costOverrides: {} }).catch(() => {});
      }
      return updated;
    });
  };

  const updateFactorWeights = (weights: FactorWeights) => {
    updatePlan({ factorWeights: weights });
  };

  const toggleChecklistItem = (id: string) => {
    setActivePlan((prev) => {
      const current = prev.completedChecklistIds || [];
      const updated = current.includes(id) ? current.filter((x) => x !== id) : [...current, id];
      const nextPlan = { ...prev, completedChecklistIds: updated };

      const isSaved = savedPlans.some((p) => p.id === prev.id);
      if (isSaved) {
        ApiService.updatePlan(prev.id, { completedChecklistIds: updated }).catch(() => {});
      }
      return nextPlan;
    });
  };

  const resetToDemo = () => {
    setActivePlan(DEFAULT_EXPANSION_PLAN);
    setCurrency('INR');
    setSelectedCountryCode('SG');
    setActiveView('overview');
  };

  return (
    <PlanContext.Provider
      value={{
        activePlan,
        setActivePlan,
        updatePlan,
        setCostOverride,
        resetCostOverrides,
        updateFactorWeights,
        activeView,
        setActiveView,
        currency,
        setCurrency,
        selectedCountryCode,
        setSelectedCountryCode,
        isExplainModalOpen,
        setIsExplainModalOpen,
        isAssistantOpen,
        setIsAssistantOpen,
        isSourcesOpen,
        setIsSourcesOpen,
        isSavedPlansOpen,
        setIsSavedPlansOpen,
        savedPlans,
        companies,
        isLoading,
        apiError,
        clearApiError,
        fetchSavedPlans,
        savePlanToApi,
        deletePlanFromApi,
        selectPlanById,
        notifications,
        toggleChecklistItem,
        resetToDemo,
      }}
    >
      {children}
    </PlanContext.Provider>
  );
};

export const usePlan = () => {
  const ctx = useContext(PlanContext);
  if (!ctx) throw new Error('usePlan must be used within a PlanProvider');
  return ctx;
};
