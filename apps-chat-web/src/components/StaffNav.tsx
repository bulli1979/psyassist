import { appConfig } from '../config';

export type StaffNavActive = 'patients' | 'chat' | 'settings';

const items: {
  id: StaffNavActive;
  label: string;
  urlKey: 'patientAppUrl' | 'chatAppUrl' | 'settingsAppUrl';
}[] = [
  { id: 'patients', label: 'Patienten', urlKey: 'patientAppUrl' },
  { id: 'chat', label: 'Chat', urlKey: 'chatAppUrl' },
  { id: 'settings', label: 'Einstellungen', urlKey: 'settingsAppUrl' },
];

export function StaffNav({ active }: { active: StaffNavActive }) {
  return (
    <nav className="staff-nav" aria-label="Fachpersonal">
      {items.map((item) => {
        const href = appConfig[item.urlKey];
        const isActive = item.id === active;
        if (isActive || !href) {
          return (
            <span
              key={item.id}
              className={`staff-nav-item${isActive ? ' is-active' : ''}`}
              aria-current={isActive ? 'page' : undefined}
            >
              {item.label}
            </span>
          );
        }
        return (
          <a key={item.id} className="staff-nav-item" href={href}>
            {item.label}
          </a>
        );
      })}
    </nav>
  );
}
