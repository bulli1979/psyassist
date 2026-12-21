import type { ReactNode } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import { useAuth } from '../auth/AuthContext';
import { BrandFooter, BrandHeaderMark } from './brand/PsyAssistBrand';
import { StaffNav } from './StaffNav';

export function AppShell({ title, children }: { title: string; children: ReactNode }) {
  const { logout } = useAuth();
  const { pathname } = useLocation();
  const onChat = pathname === '/chat' || pathname.startsWith('/chat/');
  const staffActive = onChat ? 'chat' : 'patients';

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="app-header-inner">
          <div className="app-header-left">
            <span className="app-title">
              <BrandHeaderMark />
              {title}
            </span>
            <StaffNav active={staffActive} />
            {!onChat && (
              <nav className="local-nav" aria-label="Patientenadmin">
                <NavLink
                  className={({ isActive }) => `staff-nav-item${isActive ? ' is-active' : ''}`}
                  to="/"
                  end
                >
                  Übersicht
                </NavLink>
                <NavLink
                  className={({ isActive }) => `staff-nav-item${isActive ? ' is-active' : ''}`}
                  to="/admin/messzeitpunkte"
                >
                  Messzeitpunkte
                </NavLink>
                <NavLink
                  className={({ isActive }) => `staff-nav-item${isActive ? ' is-active' : ''}`}
                  to="/admin/gruppen"
                >
                  Gruppen
                </NavLink>
                <NavLink
                  className={({ isActive }) => `staff-nav-item${isActive ? ' is-active' : ''}`}
                  to="/admin/therapien"
                >
                  Therapien
                </NavLink>
              </nav>
            )}
          </div>
          <button type="button" className="btn btn-ghost" onClick={() => void logout()}>
            Abmelden
          </button>
        </div>
      </header>
      <main className={`app-main${onChat ? ' app-main-chat' : ''}`}>{children}</main>
      <BrandFooter />
    </div>
  );
}
