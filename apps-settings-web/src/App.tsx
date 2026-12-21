import { AuthRoot } from './auth/AuthRoot';
import { AppShell } from './components/AppShell';
import { LoginGate } from './components/LoginGate';
import { SettingsPage } from './pages/SettingsPage';

export function App() {
  return (
    <AuthRoot>
      <LoginGate>
        <AppShell title="Einstellungen">
          <SettingsPage />
        </AppShell>
      </LoginGate>
    </AuthRoot>
  );
}
