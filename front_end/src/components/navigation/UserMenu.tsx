import React, { useEffect, useRef, useState } from 'react';
import { Bell, LogOut, User } from 'lucide-react';
import { useAuth } from '../../auth/AuthContext';
import { usePlan } from '../../context/PlanContext';
import { ApiService, type MeResponse } from '../../services/apiService';
import { getActiveWorkspaceId, setActiveWorkspaceId } from '../../auth/supabaseClient';
import { safeHttpUrl } from '../../utils/safe';

function useClickOutside(ref: React.RefObject<HTMLElement | null>, onOutside: () => void) {
  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) onOutside();
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, [ref, onOutside]);
}

export const UserMenu: React.FC = () => {
  const { enabled, email, signOut } = useAuth();
  const { notifications, fetchNotifications, fetchSavedPlans } = usePlan();
  const [me, setMe] = useState<MeResponse | null>(null);
  const [openPanel, setOpenPanel] = useState<'none' | 'bell' | 'user'>('none');
  const ref = useRef<HTMLDivElement>(null);
  useClickOutside(ref, () => setOpenPanel('none'));

  useEffect(() => {
    ApiService.getMe()
      .then((data) => {
        setMe(data);
        if (data.active_workspace_id && !getActiveWorkspaceId()) setActiveWorkspaceId(data.active_workspace_id);
      })
      .catch(() => setMe(null));
  }, []);

  const unread = notifications.filter((n) => !n.read).length;
  const activeWs = me?.workspaces.find((w) => w.workspace_id === (getActiveWorkspaceId() ?? me.active_workspace_id));

  const markRead = async (id: string) => {
    try {
      await ApiService.markNotificationRead(id);
    } finally {
      void fetchNotifications();
    }
  };

  const switchWorkspace = (id: string) => {
    setActiveWorkspaceId(id);
    setOpenPanel('none');
    void fetchSavedPlans();
    void fetchNotifications();
    setMe((m) => (m ? { ...m, active_workspace_id: id } : m));
  };

  return (
    <div className="user-menu" ref={ref}>
      <button
        type="button"
        className="user-menu__icon-btn"
        aria-label={`Notifications${unread ? ` (${unread} unread)` : ''}`}
        aria-expanded={openPanel === 'bell'}
        onClick={() => setOpenPanel(openPanel === 'bell' ? 'none' : 'bell')}
      >
        <Bell size={16} />
        {unread > 0 && <span className="user-menu__badge">{unread > 9 ? '9+' : unread}</span>}
      </button>

      <button
        type="button"
        className="user-menu__icon-btn"
        aria-label="Account"
        aria-expanded={openPanel === 'user'}
        onClick={() => setOpenPanel(openPanel === 'user' ? 'none' : 'user')}
      >
        <User size={16} />
      </button>

      {openPanel === 'bell' && (
        <div className="user-menu__panel" role="dialog" aria-label="Notifications">
          <div className="user-menu__panel-title">Notifications</div>
          {notifications.length === 0 ? (
            <div className="user-menu__empty">No notifications.</div>
          ) : (
            <ul className="user-menu__list">
              {notifications.map((n) => {
                const link = safeHttpUrl(n.link);
                return (
                  <li key={n.id} className={`user-menu__item ${n.read ? '' : 'is-unread'}`}>
                    <div className="user-menu__item-title">{n.title}</div>
                    <div className="user-menu__item-msg">{n.message}</div>
                    <div className="user-menu__item-meta">
                      {new Date(n.date).toLocaleString()}
                      {link && (
                        <>
                          {' · '}
                          <a href={link} target="_blank" rel="noopener noreferrer">Source</a>
                        </>
                      )}
                      {!n.read && (
                        <>
                          {' · '}
                          <button type="button" onClick={() => void markRead(n.id)}>Mark read</button>
                        </>
                      )}
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      )}

      {openPanel === 'user' && (
        <div className="user-menu__panel" role="dialog" aria-label="Account">
          {enabled ? (
            <>
              <div className="user-menu__panel-title">{email ?? me?.email ?? 'Signed in'}</div>
              {activeWs && (
                <div className="user-menu__meta">
                  {activeWs.name} · <span className="user-menu__role">{activeWs.role}</span>
                </div>
              )}
              {me && me.workspaces.length > 1 && (
                <label className="user-menu__ws">
                  Workspace
                  <select value={activeWs?.workspace_id ?? ''} onChange={(e) => switchWorkspace(e.target.value)}>
                    {me.workspaces.map((w) => (
                      <option key={w.workspace_id} value={w.workspace_id}>
                        {w.name} ({w.role})
                      </option>
                    ))}
                  </select>
                </label>
              )}
              <button type="button" className="user-menu__signout" onClick={() => void signOut()}>
                <LogOut size={14} /> Sign out
              </button>
            </>
          ) : (
            <>
              <div className="user-menu__panel-title">Development mode</div>
              <div className="user-menu__meta">
                Sign-in is disabled. Set VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY (frontend) and SUPABASE_URL
                (backend) to enable accounts and roles.
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
};
