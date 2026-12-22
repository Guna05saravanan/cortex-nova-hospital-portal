import { useEffect, useState } from 'react';
import { apiFetch } from '../api/client';
import { useConnectivity } from '../context/ConnectivityContext';
import type { AuditLogItem } from '../types/clinical';

export function AuditLogsPage() {
  const { isOnline } = useConnectivity();
  const [items, setItems] = useState<AuditLogItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isOnline) return;
    setLoading(true);
    apiFetch<{ items: AuditLogItem[] }>('/audit-logs?limit=100')
      .then((res) => setItems(res.items))
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load audit logs'))
      .finally(() => setLoading(false));
  }, [isOnline]);

  return (
    <div>
      <h1 style={{ margin: '0 0 18px', fontSize: 22 }}>Hospital Audit Trail</h1>
      {error && <div className="card" style={{ color: '#991b1b', marginBottom: 16 }}>{error}</div>}

      <div className="card" style={{ padding: 0, overflowX: 'auto' }}>
        <table>
          <thead>
            <tr>
              <th>Timestamp</th>
              <th>Action</th>
              <th>Staff / Actor</th>
              <th>IP Address</th>
              <th>Details</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr><td colSpan={5} style={{ textAlign: 'center', padding: 24 }}>Loading audit logs...</td></tr>
            ) : (
              items.map((log) => (
                <tr key={log.id}>
                  <td>{new Date(log.timestamp).toLocaleString()}</td>
                  <td><span className="badge badge-neutral">{log.action}</span></td>
                  <td>{log.user_name ? `${log.user_name} (${log.user_role})` : 'System / Device'}</td>
                  <td>{log.ip_address || '—'}</td>
                  <td style={{ fontSize: 12, fontFamily: 'monospace' }}>
                    {log.details ? JSON.stringify(log.details) : '—'}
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
