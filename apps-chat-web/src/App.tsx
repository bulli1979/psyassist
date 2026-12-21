import { AuthRoot } from './auth/AuthRoot';
import { AppShell } from './components/AppShell';
import { LoginGate } from './components/LoginGate';
import { ChatPage } from './pages/ChatPage';

export function App() {
  return (
    <AuthRoot>
      <LoginGate>
        <AppShell title="PROM Chat">
          <ChatPage />
        </AppShell>
      </LoginGate>
    </AuthRoot>
  );
}
