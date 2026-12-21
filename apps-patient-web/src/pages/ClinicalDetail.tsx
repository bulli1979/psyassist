import type { Patient, PatientWaveSummary, SurveySessionSummary, WaveReports } from '../types';
import { Spinner } from '../components/Spinner';
import { formatAddictionCell, pickScreeningAddiction } from '../lib/addictionFreeText';

const SCALES: { id: string; label: string }[] = [
  { id: 'funktion', label: 'Körperliche Funktion' },
  { id: 'schlaf', label: 'Schlafbeeinträchtigung' },
  { id: 'erschoepfung', label: 'Erschöpfung' },
  { id: 'schmerz', label: 'Schmerzbeeinträchtigung' },
  { id: 'angst', label: 'Angst' },
  { id: 'depression', label: 'Depression' },
  { id: 'sozial', label: 'Soziale Rollen' },
];

/** Zusatzinstrumente: eigene Zeilen unter den JIPSI-/PROMIS-Kennzahlen. */
const EXTRA_ROWS: {
  id: string;
  label: string;
  questionnaireId: string;
  scoreKey: string;
  bandKey?: string;
}[] = [
  { id: 'ace', label: 'ACE-D Summe', questionnaireId: 'ace_d', scoreKey: 'ace_sum' },
  { id: 'ebi', label: 'EBI Gesamtwert', questionnaireId: 'ebi', scoreKey: 'ebi_mean' },
  { id: 'scl_sum', label: 'SCL-K-9 Summe', questionnaireId: 'scl_k9', scoreKey: 'scl_sum' },
  {
    id: 'scl_pct',
    label: 'SCL-K-9 Perzentil',
    questionnaireId: 'scl_k9',
    scoreKey: 'scl_percentile',
  },
  { id: 'opd', label: 'OPD-SF Summe', questionnaireId: 'opd_sf', scoreKey: 'opd_sf_sum' },
  { id: 'pds', label: 'PDS-ICD-11 Summe', questionnaireId: 'pds_icd11', scoreKey: 'pds_sum' },
  { id: 'lpfs', label: 'LPFS-BF Summe', questionnaireId: 'lpfs_bf', scoreKey: 'lpfs_sum' },
];

const SCREENING_ADDICTION_ROW = {
  id: 'medien_abgleich',
  label: 'Screening · Medien-Freitext (Abgleich)',
  questionnaireId: 'screening',
} as const;

const SEX: Record<string, string> = { m: 'männlich', f: 'weiblich', d: 'divers', u: 'unbekannt' };

function waveOf(session: SurveySessionSummary, waves: PatientWaveSummary[]): string {
  const raw = session.answers?.Messzeitpunkt;
  if (typeof raw === 'string' && raw.trim()) {
    return raw.trim();
  }
  if (typeof raw === 'number' && Number.isInteger(raw)) {
    return `B1-MZ${raw}`;
  }
  const wave = waves.find((item) => item.id && item.id === session.wave_id);
  if (!wave) {
    return '';
  }
  if (wave.code_label) {
    return wave.code_label;
  }
  const treatment = wave.treatment_number ?? 1;
  return `B${treatment}-MZ${wave.wave_number}`;
}

function waveSort(value: string): number {
  const n = Number(value);
  return Number.isFinite(n) ? n : 999;
}

function bandClass(band: string): string {
  if (band === 'unauffällig' || band === 'keine') {
    return 'band band-ok';
  }
  if (band === 'leicht auffällig' || band === 'leicht' || band === 'gering') {
    return 'band band-mild';
  }
  if (band === 'auffällig' || band === 'mittel' || band === 'mäßig') {
    return 'band band-mid';
  }
  return 'band band-high';
}

function score(session: SurveySessionSummary | undefined, key: string): string {
  const value = session?.metrics?.scores?.[key];
  if (value == null || value === '') {
    return '—';
  }
  return String(value);
}

function pickSession(
  sessions: SurveySessionSummary[],
  questionnaireId: string,
): SurveySessionSummary | undefined {
  return (
    sessions.find((session) => session.questionnaire_id === questionnaireId) ??
    sessions.find((session) => Boolean(session.metrics?.scores?.[`${questionnaireId}`]))
  );
}

function jipsiSession(sessions: SurveySessionSummary[]): SurveySessionSummary | undefined {
  return (
    sessions.find((session) => session.questionnaire_id === 'jipsi') ??
    sessions.find((session) => {
      const scores = session.metrics?.scores ?? {};
      return scores.funktion_t != null || scores.gesamtwert_z != null;
    })
  );
}

function formatClinicDate(value?: string | null): string {
  if (!value) {
    return '—';
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return '—';
  }
  return date.toLocaleDateString('de-DE');
}

export function ClinicalDetail({
  patient,
  surveys,
  waves = [],
  onOpen,
  openingKey = null,
}: {
  patient: Patient;
  surveys: SurveySessionSummary[];
  waves?: PatientWaveSummary[];
  onOpen: (patientId: string, key: string) => void;
  openingKey?: string | null;
}) {
  const ordered = [...surveys].sort(
    (a, b) => waveSort(waveOf(a, waves)) - waveSort(waveOf(b, waves)),
  );
  const waveGroups = groupByWave(ordered, waves);
  const reports = new Map(
    (patient.profile?.reports ?? []).map((item) => [item.messzeitpunkt, item]),
  );
  const reportFor = (wave: string) => reportForWave(reports, wave);
  const hasAnyScores = waveGroups.some((group) =>
    group.sessions.some((session) => {
      const scores = session.metrics?.scores;
      return scores != null && Object.keys(scores).length > 0;
    }),
  );

  return (
    <>
      <section className="card">
        <h3>Stammdaten</h3>
        <dl className="detail-grid">
          <div>
            <dt>Nummer</dt>
            <dd>{patient.external_ref ?? patient.id}</dd>
          </div>
          <div>
            <dt>Alter</dt>
            <dd>{patient.age ?? '—'}</dd>
          </div>
          <div>
            <dt>Geschlecht</dt>
            <dd>{patient.sex ? (SEX[patient.sex] ?? patient.sex) : '—'}</dd>
          </div>
          <div>
            <dt>Eintritt</dt>
            <dd>{formatClinicDate(patient.admitted_at)}</dd>
          </div>
          <div>
            <dt>Austritt</dt>
            <dd>
              {patient.discharged_at ? formatClinicDate(patient.discharged_at) : 'in Behandlung'}
            </dd>
          </div>
          <div className="full-width">
            <dt>Diagnosen</dt>
            <dd>{patient.diagnoses?.length ? patient.diagnoses.join(', ') : '—'}</dd>
          </div>
        </dl>
      </section>

      <section className="card">
        <h3>Kennzahlen im Verlauf</h3>
        {!hasAnyScores ? (
          <p className="muted">Noch keine Befragung mit Kennzahlen.</p>
        ) : (
          <div className="table-wrap">
            <table className="score-table">
              <thead>
                <tr>
                  <th>Bereich</th>
                  {waveGroups.map((group) => (
                    <th key={group.wave || group.sessions[0].uuid}>{group.wave || '—'}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {SCALES.map((scale) => (
                  <tr key={scale.id}>
                    <th>{scale.label}</th>
                    {waveGroups.map((group) => {
                      const session = jipsiSession(group.sessions);
                      return (
                        <td key={group.wave || group.sessions[0].uuid}>
                          <div>{score(session, `${scale.id}_t`)}</div>
                          <Band session={session} name={`${scale.id}_band`} />
                        </td>
                      );
                    })}
                  </tr>
                ))}
                <tr>
                  <th>SSS-8</th>
                  {waveGroups.map((group) => {
                    const session = jipsiSession(group.sessions);
                    return (
                      <td key={group.wave || group.sessions[0].uuid}>
                        <div>{score(session, 'sss8_sum')}</div>
                        <Band session={session} name="sss8_band" />
                      </td>
                    );
                  })}
                </tr>
                <tr>
                  <th>Schmerzstärke</th>
                  {waveGroups.map((group) => (
                    <td key={group.wave || group.sessions[0].uuid}>
                      {score(jipsiSession(group.sessions), 'schmerzstaerke')}
                    </td>
                  ))}
                </tr>
                <tr>
                  <th>Gesamtwert z</th>
                  {waveGroups.map((group) => {
                    const session = jipsiSession(group.sessions);
                    return (
                      <td key={group.wave || group.sessions[0].uuid}>
                        <div>{score(session, 'gesamtwert_z')}</div>
                        <Band session={session} name="gesamtwert_band" />
                      </td>
                    );
                  })}
                </tr>
                {EXTRA_ROWS.map((row) => (
                  <tr key={row.id}>
                    <th>{row.label}</th>
                    {waveGroups.map((group) => {
                      const session = pickSession(group.sessions, row.questionnaireId);
                      return (
                        <td key={group.wave || group.sessions[0].uuid}>
                          <div>{score(session, row.scoreKey)}</div>
                          {row.bandKey ? <Band session={session} name={row.bandKey} /> : null}
                        </td>
                      );
                    })}
                  </tr>
                ))}
                <tr>
                  <th>{SCREENING_ADDICTION_ROW.label}</th>
                  {waveGroups.map((group) => {
                    const block = pickScreeningAddiction(group.sessions);
                    const cell = formatAddictionCell(block);
                    const quote = block?.raw_text?.trim();
                    return (
                      <td key={group.wave || group.sessions[0].uuid}>
                        <div className={block?.matches?.length ? 'addiction-hit' : undefined}>{cell}</div>
                        {quote ? (
                          <p className="addiction-quote muted" title={quote}>
                            {quote.length > 72 ? `${quote.slice(0, 72)}…` : quote}
                          </p>
                        ) : null}
                        {block ? (
                          <p className="addiction-ki-note">
                            Hinweis: Die Hervorhebung wurde durch KI erstellt und muss durch
                            Fachpersonal überprüft werden.
                          </p>
                        ) : null}
                      </td>
                    );
                  })}
                </tr>
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="card">
        <h3>Befragungen</h3>
        {patient.profile?.zusammenfassung ? (
          <div className="wave-actions">
            <button
              type="button"
              className="btn btn-secondary"
              disabled={openingKey !== null}
              aria-busy={openingKey === patient.profile?.zusammenfassung || undefined}
              onClick={() => onOpen(patient.id, patient.profile?.zusammenfassung ?? '')}
            >
              {openingKey === patient.profile?.zusammenfassung && <Spinner />}
              Zusammenfassung
            </button>
          </div>
        ) : null}
        {ordered.length === 0 ? (
          <p className="muted">Noch keine Befragung erfasst.</p>
        ) : (
          waveGroups.map((group) => {
            const source = jipsiSession(group.sessions) ?? group.sessions[0];
            const diagnosis = source.answers?.Hauptdiagnose;
            return (
              <article key={group.wave || group.sessions[0].uuid} className="wave-card">
                <h4>
                  Befragungszeitraum {group.wave || '—'}
                  {diagnosis ? ` · ${String(diagnosis)}` : ''}
                </h4>
                <ul className="score-pills">
                  {SCALES.map((scale) => (
                    <li key={scale.id}>
                      <span>{scale.label}</span>
                      <strong>{score(source, `${scale.id}_t`)}</strong>
                      <Band session={source} name={`${scale.id}_band`} />
                    </li>
                  ))}
                </ul>
                <ScreeningAddictionDetail sessions={group.sessions} />
                <ReportLinks
                  patientId={patient.id}
                  report={reportFor(group.wave)}
                  sessions={group.sessions}
                  onOpen={onOpen}
                  openingKey={openingKey}
                />
              </article>
            );
          })
        )}
      </section>
    </>
  );
}

function Band({
  session,
  name,
}: {
  session: SurveySessionSummary | undefined;
  name: string;
}) {
  const value = session?.metrics?.scores?.[name];
  if (value == null || value === '') {
    return null;
  }
  return <span className={bandClass(String(value))}>{String(value)}</span>;
}

/** Alte Berichte liegen unter „1“, die Akte zeigt denselben Zeitpunkt als „B1-MZ1“. */
function reportForWave(
  reports: Map<string, WaveReports>,
  wave: string,
): WaveReports | undefined {
  const direct = reports.get(wave);
  if (direct) {
    return direct;
  }
  const labeled = /^B\d+-MZ(\d+)$/.exec(wave);
  if (labeled) {
    return reports.get(labeled[1]) ?? reports.get(`B1-MZ${labeled[1]}`);
  }
  if (/^\d+$/.test(wave)) {
    return reports.get(`B1-MZ${wave}`);
  }
  return undefined;
}

function groupByWave(sessions: SurveySessionSummary[], waves: PatientWaveSummary[]) {
  const groups: { wave: string; sessions: SurveySessionSummary[] }[] = [];
  for (const session of sessions) {
    const wave = waveOf(session, waves);
    const existing = groups.find((group) => group.wave === wave);
    if (existing) {
      existing.sessions.push(session);
    } else {
      groups.push({ wave, sessions: [session] });
    }
  }
  return groups.sort((a, b) => waveSort(a.wave) - waveSort(b.wave));
}

function ScreeningAddictionDetail({ sessions }: { sessions: SurveySessionSummary[] }) {
  const block = pickScreeningAddiction(sessions);
  if (!block?.raw_text?.trim()) {
    return null;
  }
  const matches = block.matches ?? [];
  return (
    <div className="screening-addiction-card">
      <strong>Medien-Freitext (MEDIEN3)</strong>
      <p className="muted">„{block.raw_text.trim()}“</p>
      {matches.length > 0 ? (
        <ul className="addiction-match-list">
          {matches.map((m) => (
            <li key={m.id}>{m.label_de}</li>
          ))}
        </ul>
      ) : (
        <p className="muted">Kein Treffer im Sucht-/Medien-Katalog (Hinweis, keine Diagnose).</p>
      )}
      <p className="addiction-ki-note">
        Hinweis: Diese Einschätzung wurde durch KI (automatisierte Auswertung) erstellt und muss
        durch Fachpersonal überprüft werden.
      </p>
    </div>
  );
}

function ReportLinks({
  patientId,
  report,
  sessions,
  onOpen,
  openingKey,
}: {
  patientId: string;
  report: WaveReports | undefined;
  sessions: SurveySessionSummary[];
  onOpen: (patientId: string, key: string) => void;
  openingKey: string | null;
}) {
  if (!report) {
    return <p className="muted">Keine Berichte zu diesem Befragungszeitraum.</p>;
  }
  const hasJipsi = sessions.some((session) => session.questionnaire_id === 'jipsi');
  const links = (
    [
      { key: report.befragung, label: hasJipsi ? 'GIPSY / JIPSI' : 'Befragung' },
      { key: report.gesundheitsstatus, label: 'Gesundheitsstatus' },
      { key: report.screening, label: 'Screening' },
      { key: report.ace_d, label: 'ACE-D' },
      { key: report.ebi, label: 'EBI' },
      { key: report.scl_k9, label: 'SCL-K-9' },
      { key: report.opd_sf, label: 'OPD-SF' },
      { key: report.pds_icd11, label: 'PDS-ICD-11' },
      { key: report.lpfs_bf, label: 'LPFS-BF' },
    ] as { key: string | undefined; label: string }[]
  ).filter((item): item is { key: string; label: string } => Boolean(item.key));
  if (links.length === 0) {
    return <p className="muted">Keine Berichte zu diesem Befragungszeitraum.</p>;
  }
  return (
    <div className="wave-actions">
      {links.map((item) => (
        <button
          key={item.key}
          type="button"
          className="btn btn-secondary"
          disabled={openingKey !== null}
          aria-busy={openingKey === item.key || undefined}
          onClick={() => onOpen(patientId, item.key)}
        >
          {openingKey === item.key && <Spinner />}
          {item.label}
        </button>
      ))}
    </div>
  );
}
