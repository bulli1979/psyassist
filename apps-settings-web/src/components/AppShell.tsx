import type { ReactNode } from 'react';
import { useAuth } from '../auth/AuthContext';
import { BrandFooter, BrandHeaderMark } from './brand/PsyAssistBrand';
import { StaffNav } from './StaffNav';

export function AppShell({ title, children }: { title: string; children: ReactNode }) {
  const { logout } = useAuth();

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="app-header-inner">
          <div className="app-header-left">
            <span className="app-title">
              <BrandHeaderMark />
              {title}
            </span>
            <StaffNav active="settings" />
          </div>
          <button type="button" className="btn btn-ghost" onClick={() => void logout()}>
            Abmelden
          </button>
        </div>
      </header>
      <main className="app-main">{children}</main>
      <BrandFooter />
    </div>
  );
}
