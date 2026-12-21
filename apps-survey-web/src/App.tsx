import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { CodeEntryPage } from './pages/CodeEntryPage';
import { OverviewPage } from './pages/OverviewPage';
import { SurveySessionPage } from './pages/SurveySessionPage';
import { WaveQuestionnairesPage } from './pages/WaveQuestionnairesPage';

export function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<OverviewPage />} />
        <Route path="/code" element={<CodeEntryPage />} />
        <Route path="/meine" element={<WaveQuestionnairesPage />} />
        <Route path="/w/:code" element={<Navigate to="/" replace />} />
        <Route path="/s/:uuid" element={<SurveySessionPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
