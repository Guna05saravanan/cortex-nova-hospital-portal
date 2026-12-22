import React, { useCallback, useEffect, useState } from 'react';
import { UserPlus } from 'lucide-react';
import { apiFetch } from '../api/client';
import { useConnectivity } from '../context/ConnectivityContext';
import type { User, UserRole } from '../types/clinical';

export function StaffManagementPage() {
  const { isOnline } = useConnectivity();
  const [staff, setStaff] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [role, setRole] = useState<UserRole>('DOCTOR');
  const [employeeId, setEmployeeId] = useState('');
  const [department, setDepartment] = useState('Emergency Medicine');
  const [designation, setDesignation] = useState('');
  const [license, setLicense] = useState('');

  const loadStaff = useCallback(async () => {
    if (!isOnline) return;
    setLoading(true);
    setError(null);
    try {
      const list = await apiFetch<User[]>('/staff');
      setStaff(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load staff');
    } finally {
      setLoading(false);
    }
  }, [isOnline]);

  useEffect(() => {
    void loadStaff();
  }, [loadStaff]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!isOnline) {
      setError('Cannot create staff while offline.');
      return;
    }
    setError(null);
    try {
      await apiFetch<User>('/staff', {
        method: 'POST',
        body: JSON.stringify({
          full_name: fullName,
          email,
          password,
          role,
          employee_id: employeeId,
          department,
          designation,
          medical_license_number: license || null,
        }),
      });
      setShowForm(false);
      setFullName('');
      setEmail('');
      setPassword('');
      setEmployeeId('');
      setDesignation('');
      setLicense('');
      await loadStaff();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create staff member');
    }
  };

  const toggleActive = async (member: User) => {
    if (!isOnline) return;
    try {
      await apiFetch<User>(`/staff/${member.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ is_active: !member.is_active }),
      });
      await loadStaff();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update staff status');
    }
  };

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 18 }}>
        <h1 style={{ margin: 0, fontSize: 22 }}>Staff Management</h1>
        <button className="btn btn-primary" disabled={!isOnline} onClick={() => setShowForm((s) => !s)}>
          <UserPlus size={16} /> {showForm ? 'Cancel' : 'Add Staff Account'}
        </button>
      </div>

      {error && (
        <div className="card" style={{ borderColor: '#fca5a5', background: '#fef2f2', color: '#991b1b', marginBottom: 16 }}>
          {error}
        </div>
      )}

      {showForm && (
        <form className="card" style={{ marginBottom: 18 }} onSubmit={handleCreate}>
          <h2 style={{ margin: '0 0 14px', fontSize: 16 }}>Create Staff Account</h2>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 12 }}>
            <input className="input" placeholder="Full Name" required value={fullName} onChange={(e) => setFullName(e.target.value)} />
            <input className="input" type="email" placeholder="Email" required value={email} onChange={(e) => setEmail(e.target.value)} />
            <input className="input" type="password" placeholder="Initial Password (min 8 chars)" minLength={8} required value={password} onChange={(e) => setPassword(e.target.value)} />
            <select className="select" value={role} onChange={(e) => setRole(e.target.value as UserRole)}>
              <option value="CHIEF_DOCTOR">CHIEF_DOCTOR</option>
              <option value="DOCTOR">DOCTOR</option>
              <option value="NURSE">NURSE</option>
            </select>
            <input className="input" placeholder="Employee ID (e.g. EMP-DOC-02)" required value={employeeId} onChange={(e) => setEmployeeId(e.target.value)} />
            <input className="input" placeholder="Department" required value={department} onChange={(e) => setDepartment(e.target.value)} />
            <input className="input" placeholder="Designation" required value={designation} onChange={(e) => setDesignation(e.target.value)} />
            <input className="input" placeholder="Medical License (optional)" value={license} onChange={(e) => setLicense(e.target.value)} />
          </div>
          <div style={{ marginTop: 14 }}>
            <button className="btn btn-primary" type="submit" disabled={!isOnline}>
              Save Staff Member
            </button>
          </div>
        </form>
      )}

      <div className="card" style={{ padding: 0, overflowX: 'auto' }}>
        <table>
          <thead>
            <tr>
              <th>Name</th>
              <th>Employee ID</th>
              <th>Role</th>
              <th>Department / Designation</th>
              <th>Status</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr><td colSpan={6} style={{ textAlign: 'center', padding: 24 }}>Loading staff...</td></tr>
            ) : (
              staff.map((m) => (
                <tr key={m.id}>
                  <td>
                    <div style={{ fontWeight: 600 }}>{m.full_name}</div>
                    <div style={{ fontSize: 12, color: '#64748b' }}>{m.email}</div>
                  </td>
                  <td>{m.employee_id}</td>
                  <td><span className="badge badge-neutral">{m.role}</span></td>
                  <td>
                    <div>{m.staff_profile?.department || '—'}</div>
                    <div style={{ fontSize: 12, color: '#64748b' }}>{m.staff_profile?.designation || '—'}</div>
                  </td>
                  <td>
                    <span className={`badge ${m.is_active ? 'badge-success' : 'badge-danger'}`}>
                      {m.is_active ? 'ACTIVE' : 'DEACTIVATED'}
                    </span>
                  </td>
                  <td>
                    <button
                      className={`btn ${m.is_active ? 'btn-danger' : 'btn-outline'}`}
                      style={{ padding: '5px 10px', fontSize: 12 }}
                      disabled={!isOnline}
                      onClick={() => void toggleActive(m)}
                    >
                      {m.is_active ? 'Deactivate' : 'Reactivate'}
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
