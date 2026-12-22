import React, { useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { useConnectivity } from '../context/ConnectivityContext';

export function LoginPage() {
  const { login, register } = useAuth();
  const { isOnline } = useConnectivity();
  const [mode, setMode] = useState<'login' | 'register'>('login');

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [role, setRole] = useState<'DOCTOR' | 'NURSE'>('DOCTOR');
  const [department, setDepartment] = useState('Emergency Medicine');

  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!isOnline) {
      setError('Cannot authenticate while offline. Please check your connection to the hospital server.');
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      if (mode === 'login') {
        await login(email, password);
      } else {
        await register({
          full_name: fullName,
          email,
          password,
          role,
          department,
        });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="login-wrapper">
      <div className="login-card">
        <div style={{ marginBottom: 18 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <h1 style={{ margin: 0, fontSize: 22, color: '#0f3d5e' }}>Cortex Nova Portal</h1>
            <span className={`badge ${isOnline ? 'badge-success' : 'badge-danger'}`}>
              {isOnline ? 'ONLINE' : 'OFFLINE'}
            </span>
          </div>
          <p style={{ margin: '6px 0 0', fontSize: 13, color: '#64748b' }}>
            Hospital Clinical Records &amp; Handover Management
          </p>
        </div>

        <div style={{ display: 'flex', gap: 8, marginBottom: 18 }}>
          <button
            type="button"
            className={`btn ${mode === 'login' ? 'btn-primary' : 'btn-outline'}`}
            style={{ flex: 1, padding: '8px 12px', fontSize: 13 }}
            onClick={() => {
              setMode('login');
              setError(null);
            }}
          >
            Sign In
          </button>
          <button
            type="button"
            className={`btn ${mode === 'register' ? 'btn-primary' : 'btn-outline'}`}
            style={{ flex: 1, padding: '8px 12px', fontSize: 13 }}
            onClick={() => {
              setMode('register');
              setError(null);
            }}
          >
            Sign Up
          </button>
        </div>

        {error && (
          <div
            style={{
              background: '#fee2e2',
              color: '#991b1b',
              padding: '10px 12px',
              borderRadius: 8,
              fontSize: 13,
              marginBottom: 16,
            }}
          >
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 13 }}>
          {mode === 'register' && (
            <>
              <div>
                <label style={{ display: 'block', fontSize: 13, fontWeight: 600, marginBottom: 5 }}>
                  Full Name
                </label>
                <input
                  className="input"
                  style={{ width: '100%' }}
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Dr. Priya Sharma"
                />
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                <div>
                  <label style={{ display: 'block', fontSize: 13, fontWeight: 600, marginBottom: 5 }}>
                    Role
                  </label>
                  <select
                    className="select"
                    style={{ width: '100%' }}
                    value={role}
                    onChange={(e) => setRole(e.target.value as 'DOCTOR' | 'NURSE')}
                  >
                    <option value="DOCTOR">Doctor</option>
                    <option value="NURSE">Nurse</option>
                  </select>
                </div>

                <div>
                  <label style={{ display: 'block', fontSize: 13, fontWeight: 600, marginBottom: 5 }}>
                    Department
                  </label>
                  <input
                    className="input"
                    style={{ width: '100%' }}
                    type="text"
                    required
                    value={department}
                    onChange={(e) => setDepartment(e.target.value)}
                  />
                </div>
              </div>
            </>
          )}

          <div>
            <label style={{ display: 'block', fontSize: 13, fontWeight: 600, marginBottom: 5 }}>
              Hospital Email
            </label>
            <input
              className="input"
              style={{ width: '100%' }}
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@hospital.org"
            />
          </div>

          <div>
            <label style={{ display: 'block', fontSize: 13, fontWeight: 600, marginBottom: 5 }}>
              Password {mode === 'register' && <span style={{ fontWeight: 400, color: '#64748b' }}>(min 8 chars)</span>}
            </label>
            <input
              className="input"
              style={{ width: '100%' }}
              type="password"
              required
              minLength={mode === 'register' ? 8 : 1}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••••••"
            />
          </div>

          <button className="btn btn-primary" type="submit" disabled={submitting || !isOnline}>
            {submitting
              ? mode === 'login'
                ? 'Signing in...'
                : 'Creating account...'
              : mode === 'login'
              ? 'Sign In'
              : 'Create Account'}
          </button>
        </form>

        {mode === 'login' && (
          <div style={{ marginTop: 16, padding: 10, background: '#f8fafc', borderRadius: 8, fontSize: 12, color: '#475569' }}>
            <strong>Demo Staff Accounts:</strong>
            <div>Chief Doctor: <code>chief@cortexnova.local</code> / <code>ChiefPassword123!</code></div>
            <div>Doctor: <code>doctor@cortexnova.local</code> / <code>DoctorPassword123!</code></div>
            <div>Nurse: <code>nurse@cortexnova.local</code> / <code>NursePassword123!</code></div>
          </div>
        )}
      </div>
    </div>
  );
}
