import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { GlobalNavbar } from './GlobalNavbar';

const plan = {
  setActiveView: vi.fn(),
  setCurrency: vi.fn(),
  setIsAssistantOpen: vi.fn(),
  setIsSourcesOpen: vi.fn(),
  setIsSavedPlansOpen: vi.fn(),
};

vi.mock('../../context/PlanContext', () => ({
  usePlan: () => ({
    ...plan,
    activeView: 'overview',
    currency: 'USD',
    activePlan: { id: 'local-plan', name: 'Acme → Germany', targetCountryCode: 'DE', workflowState: { onboarding: { step: 3 } } },
  }),
}));
vi.mock('./UserMenu', () => ({ UserMenu: () => null }));

describe('GlobalNavbar', () => {
  beforeEach(() => Object.values(plan).forEach((f) => f.mockClear()));

  it('opens the Analysis mega-menu with three columns and the real active plan', async () => {
    // The card reflects where the plan's expansion form stands.
    render(<GlobalNavbar />);
    const trigger = screen.getByRole('button', { name: /^analysis/i });
    expect(trigger).toHaveAttribute('aria-expanded', 'false');
    await userEvent.click(trigger);
    expect(trigger).toHaveAttribute('aria-expanded', 'true');
    expect(screen.getByText(/analysis modules/i)).toBeInTheDocument();
    expect(screen.getByText(/plan & decide/i)).toBeInTheDocument();
    expect(screen.getByText('Acme → Germany')).toBeInTheDocument();
    expect(screen.getByText(/2 of 5 input steps done/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: /continue: target markets/i }));
    expect(plan.setActiveView).toHaveBeenCalledWith('onboarding');
  });

  it('closes on Escape and returns focus to the trigger', async () => {
    render(<GlobalNavbar />);
    const trigger = screen.getByRole('button', { name: /^pages/i });
    await userEvent.click(trigger);
    expect(screen.getByRole('button', { name: 'Factor weights' })).toBeInTheDocument();
    await userEvent.keyboard('{Escape}');
    expect(screen.queryByRole('button', { name: 'Factor weights' })).not.toBeInTheDocument();
    expect(trigger).toHaveFocus();
  });

  it('closes when clicking outside', async () => {
    render(<div><GlobalNavbar /><p>outside</p></div>);
    await userEvent.click(screen.getByRole('button', { name: /^pages/i }));
    await userEvent.click(screen.getByText('outside'));
    expect(screen.queryByRole('button', { name: 'Factor weights' })).not.toBeInTheDocument();
  });

  it('supports ArrowDown into the menu and arrow navigation', async () => {
    render(<GlobalNavbar />);
    screen.getByRole('button', { name: /^pages/i }).focus();
    await userEvent.keyboard('{ArrowDown}');
    expect(screen.getByRole('button', { name: 'Expansion inputs' })).toHaveFocus();
    await userEvent.keyboard('{ArrowDown}');
    expect(screen.getByRole('button', { name: 'Saved plans' })).toHaveFocus();
    await userEvent.keyboard('{Enter}');
    expect(plan.setIsSavedPlansOpen).toHaveBeenCalledWith(true);
  });

  it('marks the current view and navigates from a top link', async () => {
    render(<GlobalNavbar />);
    expect(screen.getByRole('button', { name: 'Overview' })).toHaveAttribute('aria-current', 'page');
    await userEvent.click(screen.getByRole('button', { name: 'Regulations' }));
    expect(plan.setActiveView).toHaveBeenCalledWith('regulations');
  });

  it('search jumps to the first match on Enter', async () => {
    render(<GlobalNavbar />);
    await userEvent.click(screen.getByRole('button', { name: /search modules/i }));
    await userEvent.type(screen.getByPlaceholderText(/search modules/i), 'risk{Enter}');
    expect(plan.setActiveView).toHaveBeenCalledWith('risk');
  });

  it('mobile drawer opens, closes on Escape and restores focus', async () => {
    render(<GlobalNavbar />);
    const burger = screen.getByRole('button', { name: /open menu/i });
    await userEvent.click(burger);
    expect(screen.getByRole('dialog', { name: /navigation/i })).toBeInTheDocument();
    await userEvent.keyboard('{Escape}');
    expect(screen.queryByRole('dialog', { name: /navigation/i })).not.toBeInTheDocument();
    expect(burger).toHaveFocus();
  });
});
