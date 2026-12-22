import React from 'react';
import { NavLink } from 'react-router-dom';
import { Activity, FileText, LogOut, ShieldCheck, Users, Wifi, WifiOff } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useConnectivity } from '../context/ConnectivityContext';

function formatHonorificSpacing(name?: string): string {
  if (!name) return '';
  return name.replace(/\b(Dr|Mr|Mrs|Ms|Prof)\.(?=\S)/gi, '$1. ');
}

export function Layout({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const { isOnline, apiAvailable, dbAvailable, reconnectedNotice } = useConnectivity();

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="sidebar-brand">Cortex Nova</div>
        <div className="sidebar-sub">Hospital Clinical Portal</div>

        <nav>
          <NavLink to="/" end className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
            <FileText size={17} />
            Clinical Records
          </NavLink>
          {user?.role === 'CHIEF_DOCTOR' && (
            <>
              <NavLink to="/staff" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                <Users size={17} />
                Staff Management
              </NavLink>
              <NavLink to="/audit-logs" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                <ShieldCheck size={17} />
                Audit Logs
              </NavLink>
            </>
          )}
        </nav>

        <div className="sidebar-footer">
          <div style={{ fontWeight: 600 }}>{formatHonorificSpacing(user?.full_name)}</div>
          <div style={{ fontSize: 12, color: '#cbd5e1', marginBottom: 10 }}>
            {user?.role.replace('_', ' ')} · {user?.staff_profile?.department || 'Hospital'}
          </div>
          <button
            className="btn btn-outline"
            style={{ width: '100%', padding: '7px 10px', fontSize: 13 }}
            onClick={() => void logout()}
          >
            <LogOut size={14} />
            Sign Out
          </button>
        </div>
      </aside>

      <div className="main-content">
        <header className="topbar">
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <Activity size={18} color="#0f3d5e" />
            <span style={{ fontWeight: 600, fontSize: 15 }}>
              {user?.staff_profile?.hospital_name || 'Cortex Nova General Hospital'}
            </span>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <span className={`badge ${isOnline ? 'badge-success' : 'badge-danger'}`}>
              {isOnline ? <Wifi size={13} /> : <WifiOff size={13} />}
              {isOnline ? 'ONLINE' : 'OFFLINE'}
            </span>
            <span className={`badge ${apiAvailable && dbAvailable ? 'badge-neutral' : 'badge-warning'}`}>
              <span
                aria-hidden="true"
                style={{
                  width: 8,
                  height: 8,
                  borderRadius: '50%',
                  backgroundColor: apiAvailable && dbAvailable ? '#16a34a' : '#dc2626',
                  display: 'inline-block',
                }}
              />
              DB: {dbAvailable ? 'Connected' : 'Unavailable'}
            </span>
          </div>
        </header>

        {reconnectedNotice && (
          <div
            style={{
              background: '#dcfce7',
              color: '#166534',
              padding: '10px 24px',
              fontSize: 13,
              fontWeight: 600,
              borderBottom: '1px solid #bbf7d0',
            }}
          >
            ONLINE — Connection to the hospital server has been restored.
          </div>
        )}

        <main className="page-body">{children}</main>
      </div>
    </div>
  );
}
