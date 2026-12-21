import { PublicClientApplication, EventType, type AccountInfo } from '@azure/msal-browser';
import { MsalProvider } from '@azure/msal-react';
import type { ReactNode } from 'react';
import { useEffect, useMemo, useState } from 'react';
import { appConfig } from '../config';
import { BrandFooter, BrandLoginHero } from '../components/brand/PsyAssistBrand';
import { MsalBridge } from './MsalBridge';

function MsalAuthRoot({ children }: { children: ReactNode }) {
  const msalInstance = useMemo(
    () =>
      new PublicClientApplication({
        auth: {
          clientId: appConfig.clientId,
          authority: `https://login.microsoftonline.com/${appConfig.tenantId}`,
          redirectUri: appConfig.redirectUri,
        },
        cache: {
          cacheLocation: 'sessionStorage',
        },
        system: {
          iframeHashTimeout: 15000,
        },
      }),
    [],
  );

  const [ready, setReady] = useState(false);

  useEffect(() => {
    void msalInstance.initialize().then(() => {
      msalInstance.addEventCallback((event) => {
        if (event.eventType === EventType.LOGIN_SUCCESS && event.payload) {
          const payload = event.payload as { account?: AccountInfo };
          if (payload.account) {
            msalInstance.setActiveAccount(payload.account);
          }
        }
      });
      setReady(true);
    });
  }, [msalInstance]);

  if (!ready) {
    return <div className="page-center muted">Anmeldung wird vorbereitet…</div>;
  }

  return (
    <MsalProvider instance={msalInstance}>
      <MsalBridge>{children}</MsalBridge>
    </MsalProvider>
  );
}

export function AuthRoot({ children }: { children: ReactNode }) {
  if (!appConfig.tenantId || !appConfig.clientId) {
    return (
      <div className="page-center login-page">
        <BrandLoginHero />
        <div className="card login-card">
          <p>
            Entra-Konfiguration fehlt (TENANT_ID / CLIENT_ID). Bitte configs/compose.env bzw.
            Pipeline-Variablen setzen.
          </p>
        </div>
        <BrandFooter />
      </div>
    );
  }
  return <MsalAuthRoot>{children}</MsalAuthRoot>;
}
