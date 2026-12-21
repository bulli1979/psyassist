import { NavLink } from 'react-router-dom';
import { appConfig } from '../config';

export type StaffNavActive = 'patients' | 'chat' | 'settings';

export function StaffNav({ active }: { active: StaffNavActive }) {
  const settingsHref = appConfig.settingsAppUrl;

  return (
    <nav className="staff-nav" aria-label="Fachpersonal">
      <NavLink
        to="/"
        end
        className={() => `staff-nav-item${active === 'patients' ? ' is-active' : ''}`}
        aria-current={active === 'patients' ? 'page' : undefined}
      >
        Patienten
      </NavLink>
      <NavLink
        to="/chat"
        className={() => `staff-nav-item${active === 'chat' ? ' is-active' : ''}`}
        aria-current={active === 'chat' ? 'page' : undefined}
      >
        Chat
      </NavLink>
      {settingsHref ? (
        <a className="staff-nav-item" href={settingsHref}>
          Einstellungen
        </a>
      ) : (
        <span className="staff-nav-item">Einstellungen</span>
      )}
    </nav>
  );
}
