import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';

interface ConnectivityState {
  browserOnline: boolean;
  apiAvailable: boolean;
  dbAvailable: boolean;
  isOnline: boolean;
  reconnectedNotice: boolean;
  checkNow: () => Promise<void>;
  dismissOfflineModal: () => void;
  offlineModalVisible: boolean;
}

const ConnectivityContext = createContext<ConnectivityState | undefined>(undefined);

export function ConnectivityProvider({ children }: { children: React.ReactNode }) {
  const [browserOnline, setBrowserOnline] = useState<boolean>(
    typeof navigator !== 'undefined' ? navigator.onLine : true,
  );
  const [apiAvailable, setApiAvailable] = useState<boolean>(true);
  const [dbAvailable, setDbAvailable] = useState<boolean>(true);
  const [offlineModalVisible, setOfflineModalVisible] = useState<boolean>(false);
  const [reconnectedNotice, setReconnectedNotice] = useState<boolean>(false);
  const wasOfflineRef = useRef<boolean>(false);

  const checkNow = useCallback(async () => {
    const navOnline = typeof navigator !== 'undefined' ? navigator.onLine : true;
    setBrowserOnline(navOnline);

    if (!navOnline) {
      setApiAvailable(false);
      setDbAvailable(false);
      setOfflineModalVisible(true);
      wasOfflineRef.current = true;
      return;
    }

    let apiOk = false;
    let dbOk = false;
    try {
      const healthResp = await fetch('/api/v1/health', { cache: 'no-store' });
      apiOk = healthResp.ok;
      if (apiOk) {
        const readyResp = await fetch('/api/v1/ready', { cache: 'no-store' });
        dbOk = readyResp.ok;
      }
    } catch {
      apiOk = false;
      dbOk = false;
    }

    setApiAvailable(apiOk);
    setDbAvailable(dbOk);

    if (!apiOk) {
      setOfflineModalVisible(true);
      wasOfflineRef.current = true;
    } else {
      setOfflineModalVisible(false);
      if (wasOfflineRef.current) {
        wasOfflineRef.current = false;
        setReconnectedNotice(true);
        setTimeout(() => setReconnectedNotice(false), 5000);
      }
    }
  }, []);

  useEffect(() => {
    checkNow();
    const interval = setInterval(checkNow, 12000);
    const onOnline = () => {
      void checkNow();
    };
    const onOffline = () => {
      setBrowserOnline(false);
      setApiAvailable(false);
      setDbAvailable(false);
      setOfflineModalVisible(true);
      wasOfflineRef.current = true;
    };

    window.addEventListener('online', onOnline);
    window.addEventListener('offline', onOffline);
    return () => {
      clearInterval(interval);
      window.removeEventListener('online', onOnline);
      window.removeEventListener('offline', onOffline);
    };
  }, [checkNow]);

  const isOnline = browserOnline && apiAvailable;

  return (
    <ConnectivityContext.Provider
      value={{
        browserOnline,
        apiAvailable,
        dbAvailable,
        isOnline,
        reconnectedNotice,
        checkNow,
        dismissOfflineModal: () => setOfflineModalVisible(false),
        offlineModalVisible,
      }}
    >
      {children}
      {offlineModalVisible && (
        <div className="offline-modal-backdrop" role="alertdialog" aria-modal="true">
          <div className="offline-modal">
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 10 }}>
              <span className="badge badge-danger">{browserOnline ? 'API OFFLINE' : 'OFFLINE'}</span>
              <strong style={{ fontSize: 16 }}>Hospital Server Unavailable</strong>
            </div>
            <p style={{ margin: '0 0 16px', color: '#334155', fontSize: 14 }}>
              {browserOnline
                ? 'Your internet connection is active, but the hospital backend API server is unavailable. Ensure the FastAPI server is running.'
                : 'You are currently offline. The hospital server is unavailable. Please check your internet connection.'}
            </p>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10 }}>
              <button className="btn btn-outline" onClick={() => setOfflineModalVisible(false)}>
                Dismiss
              </button>
              <button className="btn btn-primary" onClick={() => void checkNow()}>
                Retry Connection
              </button>
            </div>
          </div>
        </div>
      )}
    </ConnectivityContext.Provider>
  );
}

export function useConnectivity(): ConnectivityState {
  const ctx = useContext(ConnectivityContext);
  if (!ctx) {
    throw new Error('useConnectivity must be used inside ConnectivityProvider');
  }
  return ctx;
}
