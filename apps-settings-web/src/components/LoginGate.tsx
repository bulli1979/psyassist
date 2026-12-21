import type { ReactNode } from 'react';
import { useAuth } from '../auth/AuthContext';
import { BrandFooter, BrandLoginHero } from './brand/PsyAssistBrand';

export function LoginGate({ children }: { children: ReactNode }) {
  const { isAuthenticated, login } = useAuth();

  if (!isAuthenticated) {
    return (
      <div className="page-center login-page">
        <BrandLoginHero />
        <div className="card login-card">
          <h1>Anmeldung</h1>
          <p className="muted">Bitte melden Sie sich an, um die Anwendung zu nutzen.</p>
          <button type="button" className="btn btn-primary" onClick={() => void login()}>
            Mit Microsoft anmelden
          </button>
        </div>
        <BrandFooter />
      </div>
    );
  }

  return <>{children}</>;
}
