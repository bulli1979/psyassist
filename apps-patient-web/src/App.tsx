import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { AuthRoot } from './auth/AuthRoot';
import { AppShell } from './components/AppShell';
import { LoginGate } from './components/LoginGate';
import { ChatPage } from './pages/ChatPage';
import { EmiSessionPage } from './pages/EmiSessionPage';
import { GroupDetailPage } from './pages/GroupDetailPage';
import { GroupsListPage } from './pages/GroupsListPage';
import { PatientCreatePage } from './pages/PatientCreatePage';
import { PatientDetailPage } from './pages/PatientDetailPage';
import { PatientListPage } from './pages/PatientListPage';
import { SocioSessionPage } from './pages/SocioSessionPage';
import { TherapiesAdminPage } from './pages/TherapiesAdminPage';
import { WavePlanAdminPage } from './pages/WavePlanAdminPage';

export function App() {
  return (
    <AuthRoot>
      <LoginGate>
        <BrowserRouter>
          <AppShell title="Klinik">
            <Routes>
              <Route path="/" element={<PatientListPage />} />
              <Route path="/neu" element={<PatientCreatePage />} />
              <Route path="/chat" element={<ChatPage />} />
              <Route path="/admin/messzeitpunkte" element={<WavePlanAdminPage />} />
              <Route path="/admin/therapien" element={<TherapiesAdminPage />} />
              <Route path="/admin/gruppen" element={<GroupsListPage />} />
              <Route path="/admin/gruppen/:id" element={<GroupDetailPage />} />
              <Route path="/admin/emi/:sessionId" element={<EmiSessionPage />} />
              <Route path="/admin/sozio/:sessionId" element={<SocioSessionPage />} />
              <Route path="/:id" element={<PatientDetailPage />} />
            </Routes>
          </AppShell>
        </BrowserRouter>
      </LoginGate>
    </AuthRoot>
  );
}
