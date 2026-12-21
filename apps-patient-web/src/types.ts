export type PatientSex = 'm' | 'f' | 'd' | 'u';
export type CareSetting = 'tagesklinik_tk' | 'stationaer' | 'ambulant';

export interface Medication {
  id?: string;
  name: string;
  dose?: string | null;
  regimen?: string | null;
  notes?: string | null;
  started_on?: string | null;
  ended_on?: string | null;
}

export type DiagnosisKind = 'primary' | 'secondary_organic' | 'secondary_psychic';

export interface DiagnosisEntry {
  id: string;
  kind: DiagnosisKind;
  text: string;
}

export interface WaveReports {
  messzeitpunkt: string;
  befragung?: string;
  gesundheitsstatus?: string;
  screening?: string;
  ace_d?: string;
  ebi?: string;
  scl_k9?: string;
  opd_sf?: string;
  pds_icd11?: string;
  lpfs_bf?: string;
}

export interface Patient {
  id: string;
  external_ref?: string | null;
  patient_number?: string | null;
  first_name?: string | null;
  last_name?: string | null;
  care_setting?: CareSetting | null;
  age?: number | null;
  sex?: PatientSex | null;
  birth_date?: string | null;
  primary_diagnosis?: string | null;
  secondary_diagnosis_organic?: string | null;
  secondary_diagnosis_psychic?: string | null;
  diagnosis_entries?: DiagnosisEntry[];
  diagnoses: string[];
  medications: Medication[];
  profile?: { reports?: WaveReports[]; zusammenfassung?: string };
  group_id?: string | null;
  emi_score?: number | null;
  admitted_at?: string | null;
  discharged_at?: string | null;
  discharge_notes?: string | null;
  created_at?: string;
  updated_at?: string;
  is_admitted?: boolean;
  waves?: PatientWaveSummary[];
}

export type WaveAttentionStatus = 'attention' | 'pending' | 'done' | 'closed';

export interface PatientWaveSummary {
  id?: string;
  wave_number: number;
  treatment_number?: number;
  code_label?: string;
  label: string;
  description?: string;
  access_code: string;
  valid_from: string;
  valid_until: string;
  questionnaire_ids: string[];
  session_uuids?: string[];
  code_entry_url?: string;
  window_state?: 'open' | 'not_yet' | 'expired' | 'no_wave';
  status?: WaveAttentionStatus;
  needs_attention?: boolean;
  total_count?: number;
  completed_count?: number;
  open_incomplete_count?: number;
}

/** Listenantwort von GET /graph/patients (Patient + Kennzahlen). */
export interface PatientListItem extends Patient {
  survey_count: number;
  completed_survey_count: number;
  in_treatment: boolean;
  is_admitted: boolean;
  needs_attention?: boolean;
  attention_wave_numbers?: number[];
  group_name?: string | null;
  omega_count?: number;
}

export type PatientListStatus = 'active' | 'discharged' | 'all';

export interface SurveySessionCreateResponse {
  uuid: string;
  deeplink: string;
}

export interface SurveySessionSummary {
  uuid: string;
  status: string;
  questionnaire_id?: string | null;
  wave_id?: string | null;
  answers?: Record<string, unknown>;
  metrics?: {
    scores?: Record<string, number | string | null>;
    addiction_free_text?: {
      raw_text?: string;
      matches?: { id: string; label_de: string; kind?: string }[];
      low_risk_only?: boolean;
    };
  };
  completed_at?: string | null;
}
