import { Link } from 'react-router-dom';
import { SurveyLayout } from '../components/SurveyLayout';
import { readWaveCode } from '../waveCode';

export function OverviewPage() {
  const remembered = readWaveCode();

  return (
    <SurveyLayout hero>
    <div className="survey-screen">
      <h1>Fragebögen</h1>
      <p className="muted">
        Jeder Messzeitpunkt hat einen eigenen Code. Nach der Eingabe sehen Sie die Fragebögen dieses
        Zeitpunkts und können sie ausfüllen.
      </p>
      <Link className="btn btn-primary" to="/code">
        Code eingeben
      </Link>
      {remembered && (
        <Link className="btn btn-secondary" to="/meine">
          Weiter zu meinen Fragebögen
        </Link>
      )}
    </div>
    </SurveyLayout>
  );
}
