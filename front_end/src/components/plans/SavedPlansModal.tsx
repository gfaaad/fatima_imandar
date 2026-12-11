import React from 'react';
import { X, FolderKanban, Trash2, RefreshCw, AlertCircle, Plus } from 'lucide-react';
import { usePlan } from '../../context/PlanContext';
import { CurrencyService } from '../../services/currencyService';

export const SavedPlansModal: React.FC = () => {
  const {
    isSavedPlansOpen,
    setIsSavedPlansOpen,
    savedPlans,
    activePlan,
    selectPlanById,
    deletePlanFromApi,
    fetchSavedPlans,
    isLoading,
    apiError,
    clearApiError,
    startNewPlan,
  } = usePlan();

  if (!isSavedPlansOpen) return null;

  const handleDelete = async (e: React.MouseEvent, planId: string, planName: string) => {
    e.stopPropagation();
    if (window.confirm(`Are you sure you want to delete the plan "${planName}"? This action cannot be undone.`)) {
      await deletePlanFromApi(planId);
    }
  };

  return (
    <div className="modal-overlay" onClick={() => setIsSavedPlansOpen(false)}>
      <div className="modal-content" onClick={(e) => e.stopPropagation()} style={{ maxWidth: '640px', width: '90%' }}>
        <div className="flex-between" style={{ borderBottom: '1px solid var(--border-color)', paddingBottom: '16px', marginBottom: '20px' }}>
          <div className="flex-gap-2">
            <FolderKanban color="var(--accent-blue)" size={22} />
            <h2 style={{ fontSize: '18px', fontWeight: 800 }}>Saved Expansion Plans</h2>
          </div>
          <div className="flex-gap-2">
            <button
              onClick={() => fetchSavedPlans()}
              title="Refresh from server"
              style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-muted)', padding: '4px' }}
            >
              <RefreshCw size={17} className={isLoading ? 'spin-animation' : ''} />
            </button>
            <button
              onClick={() => setIsSavedPlansOpen(false)}
              style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-muted)', padding: '4px' }}
            >
              <X size={20} />
            </button>
          </div>
        </div>

        {apiError && (
          <div style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            padding: '10px 14px',
            backgroundColor: '#FEF2F2',
            border: '1px solid #FCA5A5',
            borderRadius: '6px',
            marginBottom: '16px',
            fontSize: '12.5px',
            color: '#B91C1C',
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <AlertCircle size={16} />
              <span>{apiError}</span>
            </div>
            <button
              onClick={clearApiError}
              style={{ background: 'none', border: 'none', color: '#B91C1C', cursor: 'pointer', fontWeight: 700 }}
            >
              ✕
            </button>
          </div>
        )}

        {isLoading && savedPlans.length === 0 ? (
          <div style={{ padding: '36px 0', textAlign: 'center', color: 'var(--text-muted)' }}>
            <RefreshCw size={24} style={{ animation: 'spin 1s linear infinite', marginBottom: '8px' }} />
            <div>Loading expansion plans from database...</div>
          </div>
        ) : savedPlans.length === 0 ? (
          <div style={{ padding: '32px 16px', textAlign: 'center', backgroundColor: '#F8FAFC', borderRadius: '8px', border: '1px dashed var(--border-color)' }}>
            <FolderKanban size={32} color="var(--text-muted)" style={{ margin: '0 auto 8px auto', opacity: 0.6 }} />
            <div style={{ fontSize: '14px', fontWeight: 700, color: 'var(--text-primary)' }}>No saved plans yet</div>
            <div style={{ fontSize: '12px', color: 'var(--text-muted)', marginTop: '4px' }}>
              Create an expansion plan using the onboarding configurator or landing page to persist it to Supabase.
            </div>
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '12px', maxHeight: '420px', overflowY: 'auto' }}>
            {savedPlans.map((plan) => {
              const isSelected = plan.id === activePlan.id;
              return (
                <div
                  key={plan.id}
                  style={{
                    padding: '16px',
                    borderRadius: 'var(--radius-md)',
                    border: isSelected ? '2px solid var(--accent-blue)' : '1px solid var(--border-color)',
                    backgroundColor: isSelected ? 'var(--accent-blue-light)' : '#ffffff',
                    cursor: 'pointer',
                    transition: 'border 0.15s ease',
                  }}
                  onClick={async () => {
                    await selectPlanById(plan.id);
                    setIsSavedPlansOpen(false);
                  }}
                >
                  <div className="flex-between" style={{ marginBottom: '6px' }}>
                    <strong style={{ fontSize: '15px', color: 'var(--text-primary)' }}>{plan.name}</strong>
                    <div className="flex-gap-2">
                      {isSelected && <span className="tag-chip score-high" style={{ fontSize: '10px' }}>ACTIVE PLAN</span>}
                      <button
                        onClick={(e) => handleDelete(e, plan.id, plan.name)}
                        title="Delete Plan"
                        style={{
                          background: 'none',
                          border: 'none',
                          cursor: 'pointer',
                          color: '#DC2626',
                          padding: '4px',
                          borderRadius: '4px',
                          display: 'flex',
                          alignItems: 'center',
                        }}
                      >
                        <Trash2 size={16} />
                      </button>
                    </div>
                  </div>
                  <div style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
                    Target: <strong>{plan.targetCountryCode || 'not chosen'}</strong> • Budget: {CurrencyService.format(plan.profile.expansionBudgetHomeCurrency, plan.profile.homeCurrency)} • Created: {plan.createdAt}
                  </div>
                </div>
              );
            })}
          </div>
        )}

        <div style={{ marginTop: '24px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <button
            className="btn-primary"
            onClick={() => {
              startNewPlan();
              setIsSavedPlansOpen(false);
            }}
          >
            <Plus size={15} /> New expansion
          </button>
          <button className="btn-secondary" onClick={() => setIsSavedPlansOpen(false)}>
            Close
          </button>
        </div>
      </div>
    </div>
  );
};
