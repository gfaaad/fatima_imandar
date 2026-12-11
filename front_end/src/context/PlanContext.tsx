import React, { createContext, useContext, useState, useEffect, useCallback, useRef } from 'react';
import type {
  CurrencyCode,
  ExpansionPlan,
  FactorWeights,
  NotificationItem,
  CompanyRecord,
} from '../types';
import { createBlankPlan } from '../data/planDefaults';
import { ApiService, ApiError, isPersistedId, newPlanId } from '../services/apiService';
import { CurrencyService } from '../services/currencyService';
import { onboardingStatus } from '../workflow/onboarding';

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
  fetchNotifications: () => Promise<void>;
  syncStatus: SyncStatus;
  toggleChecklistItem: (id: string) => void;
  /** Start a new, empty expansion plan and open its input form. */
  startNewPlan: () => void;
}

const PlanContext = createContext<PlanContextType | undefined>(undefined);

export type SyncStatus = 'idle' | 'saving' | 'saved' | 'error';

const SYNC_DEBOUNCE_MS = 700;
const today = () => new Date().toISOString().split('T')[0];
const errorMessage = (err: unknown) =>
  err instanceof ApiError ? err.detail : err instanceof Error ? err.message : String(err);

export const PlanProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [activePlan, setActivePlanState] = useState<ExpansionPlan>(createBlankPlan);
  const [activeView, setActiveView] = useState<string>('landing');
  const [currency, setCurrency] = useState<CurrencyCode>('USD');
  const [selectedCountryCode, setSelectedCountryCode] = useState<string>('SG');

  // Modals
  const [isExplainModalOpen, setIsExplainModalOpen] = useState(false);
  const [isAssistantOpen, setIsAssistantOpen] = useState(false);
  const [isSourcesOpen, setIsSourcesOpen] = useState(false);
  const [isSavedPlansOpen, setIsSavedPlansOpen] = useState(false);

  // Server state
  const [savedPlans, setSavedPlans] = useState<ExpansionPlan[]>([]);
  const [companies, setCompanies] = useState<CompanyRecord[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [apiError, setApiError] = useState<string | null>(null);
  const [syncStatus, setSyncStatus] = useState<SyncStatus>('idle');

  // Notifications come only from the backend (regulatory monitor, plan events).
  // No hard-coded placeholders: an empty list is shown as "No notifications".
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);

  // Refs give event handlers the latest values without putting side effects
  // inside React state updaters (which may run twice in StrictMode).
  const planRef = useRef(activePlan);
  const savedIdsRef = useRef<Set<string>>(new Set());
  const syncTimerRef = useRef<number | null>(null);

  useEffect(() => {
    savedIdsRef.current = new Set(savedPlans.map((p) => p.id));
  }, [savedPlans]);

  const clearApiError = () => setApiError(null);

  const applyPlan = useCallback((plan: ExpansionPlan) => {
    planRef.current = plan;
    setActivePlanState(plan);
  }, []);

  const setActivePlan = useCallback(
    (plan: ExpansionPlan) => {
      applyPlan(plan);
    },
    [applyPlan],
  );

  const runSnapshotSync = useCallback(async () => {
    const plan = planRef.current;
    if (!isPersistedId(plan.id) || !savedIdsRef.current.has(plan.id)) return;
    setSyncStatus('saving');
    try {
      const { plan: saved } = await ApiService.savePlanSnapshot(plan);
      setSavedPlans((prev) => prev.map((p) => (p.id === saved.id ? saved : p)));
      // Adopt server-assigned workforce ids only if the user has not edited since.
      if (planRef.current === plan) applyPlan({ ...plan, workforce: saved.workforce, companyId: saved.companyId });
      setSyncStatus('saved');
    } catch (err) {
      setSyncStatus('error');
      setApiError(`Changes could not be saved: ${errorMessage(err)}`);
    }
  }, [applyPlan]);

  const scheduleSync = useCallback(() => {
    if (syncTimerRef.current !== null) window.clearTimeout(syncTimerRef.current);
    syncTimerRef.current = window.setTimeout(() => {
      syncTimerRef.current = null;
      void runSnapshotSync();
    }, SYNC_DEBOUNCE_MS);
  }, [runSnapshotSync]);

  useEffect(
    () => () => {
      if (syncTimerRef.current !== null) window.clearTimeout(syncTimerRef.current);
    },
    [],
  );

  /** Apply a local change and, for saved plans, queue a debounced server sync. */
  const commitPlan = useCallback(
    (next: ExpansionPlan) => {
      applyPlan(next);
      if (isPersistedId(next.id) && savedIdsRef.current.has(next.id)) {
        setSavedPlans((prev) => prev.map((p) => (p.id === next.id ? next : p)));
        scheduleSync();
      }
    },
    [applyPlan, scheduleSync],
  );

  const adoptPlan = useCallback(
    (plan: ExpansionPlan) => {
      applyPlan(plan);
      setSelectedCountryCode(plan.targetCountryCode || 'SG');
      setCurrency(plan.profile.homeCurrency);
    },
    [applyPlan],
  );

  const fetchSavedPlans = useCallback(async () => {
    setIsLoading(true);
    setApiError(null);
    try {
      const [fetchedPlans, fetchedCompanies] = await Promise.all([
        ApiService.getPlans(),
        ApiService.getCompanies().catch(() => [] as CompanyRecord[]),
      ]);
      setSavedPlans(fetchedPlans);
      setCompanies(fetchedCompanies);
      if (fetchedPlans.length > 0) {
        try {
          adoptPlan(await ApiService.getPlan(fetchedPlans[0].id));
        } catch {
          adoptPlan(fetchedPlans[0]);
        }
      }
    } catch (err) {
      setApiError(`Could not load plans from server: ${errorMessage(err)}`);
    } finally {
      setIsLoading(false);
    }
  }, [adoptPlan]);

  const fetchNotifications = useCallback(async () => {
    try {
      setNotifications(await ApiService.getNotifications());
    } catch {
      // Endpoint unavailable (e.g. migration not applied yet): show none rather than placeholders.
      setNotifications([]);
    }
  }, []);

  useEffect(() => {
    void fetchSavedPlans();
    void fetchNotifications();
    CurrencyService.syncLiveRates();
  }, [fetchSavedPlans, fetchNotifications]);

  const selectPlanById = async (planId: string) => {
    setIsLoading(true);
    setApiError(null);
    try {
      const loaded = await ApiService.getPlan(planId);
      adoptPlan(loaded);
      // An unfinished plan reopens its expansion form (at the saved step); a submitted one opens the analysis.
      setActiveView(onboardingStatus(loaded, true).completed ? 'overview' : 'onboarding');
    } catch (err) {
      setApiError(`Failed to load plan details: ${errorMessage(err)}`);
    } finally {
      setIsLoading(false);
    }
  };

  /**
   * Create or update the plan on the server (idempotent upsert).
   * A demo/local plan receives a UUID *before* the request, so retrying after a
   * network failure updates the same row instead of creating a duplicate.
   */
  const savePlanToApi = async (planToSave?: ExpansionPlan): Promise<ExpansionPlan | null> => {
    let target = planToSave || planRef.current;
    if (!isPersistedId(target.id)) {
      target = { ...target, id: newPlanId() };
      applyPlan(target);
    }
    if (syncTimerRef.current !== null) {
      window.clearTimeout(syncTimerRef.current);
      syncTimerRef.current = null;
    }
    setIsLoading(true);
    setApiError(null);
    setSyncStatus('saving');
    try {
      const { plan: saved } = await ApiService.savePlanSnapshot(target);
      adoptPlan(saved);
      setSavedPlans((prev) => [saved, ...prev.filter((p) => p.id !== saved.id)]);
      setSyncStatus('saved');
      return saved;
    } catch (err) {
      setSyncStatus('error');
      setApiError(`Failed to save plan: ${errorMessage(err)}`);
      return null;
    } finally {
      setIsLoading(false);
    }
  };

  const deletePlanFromApi = async (planId: string): Promise<boolean> => {
    setIsLoading(true);
    setApiError(null);
    try {
      await ApiService.deletePlan(planId);
      const remaining = savedPlans.filter((p) => p.id !== planId);
      setSavedPlans(remaining);
      if (planRef.current.id === planId) {
        if (remaining.length > 0) {
          await selectPlanById(remaining[0].id);
        } else {
          applyPlan(createBlankPlan());
        }
      }
      return true;
    } catch (err) {
      setApiError(`Failed to delete plan: ${errorMessage(err)}`);
      return false;
    } finally {
      setIsLoading(false);
    }
  };

  const updatePlan = (updates: Partial<ExpansionPlan>) => {
    commitPlan({ ...planRef.current, ...updates, updatedAt: today() });
  };

  const setCostOverride = (itemId: string, amount: number) => {
    const prev = planRef.current;
    commitPlan({ ...prev, costOverrides: { ...(prev.costOverrides || {}), [itemId]: amount }, updatedAt: today() });
  };

  const resetCostOverrides = () => {
    commitPlan({ ...planRef.current, costOverrides: {}, updatedAt: today() });
  };

  const updateFactorWeights = (weights: FactorWeights) => {
    updatePlan({ factorWeights: weights });
  };

  const toggleChecklistItem = (id: string) => {
    const prev = planRef.current;
    const current = prev.completedChecklistIds || [];
    const completed = current.includes(id) ? current.filter((x) => x !== id) : [...current, id];
    commitPlan({ ...prev, completedChecklistIds: completed, updatedAt: today() });
  };

  const startNewPlan = () => {
    // Save pending edits of the current plan first (the sync captures it before the switch).
    if (syncTimerRef.current !== null) {
      window.clearTimeout(syncTimerRef.current);
      syncTimerRef.current = null;
      void runSnapshotSync();
    }
    applyPlan(createBlankPlan());
    setApiError(null);
    setSyncStatus('idle');
    setActiveView('onboarding');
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
        fetchNotifications,
        syncStatus,
        toggleChecklistItem,
        startNewPlan,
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
