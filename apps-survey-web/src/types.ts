export interface SurveyOption {
  value: string | number;
  label: string;
}

export interface SurveyItem {
  id: string;
  label: string;
  type?: 'scale' | 'select' | 'text' | string;
  options?: SurveyOption[];
  min?: number;
  max?: number;
}

export interface SurveyDefinition {
  id?: string;
  version?: string;
  title?: string;
  items: SurveyItem[];
}

export interface SurveySession {
  uuid: string;
  status: 'draft' | 'completed' | 'expired' | 'missed';
  /** Vom Frontend geladen; API liefert nur questionnaire_id + file. */
  definition?: SurveyDefinition;
  questionnaire_id?: string | null;
  file?: string | null;
  title?: string | null;
  answers: Record<string, string | number>;
  progress_index?: number;
  metrics?: Record<string, unknown>;
  after_complete?: 'read_only' | 'invalidate';
  /** Items, die in dieser Session nicht erneut gestellt werden (ask_once). */
  omit_item_ids?: string[];
}

export interface WaveQuestionnaireItem {
  questionnaire_id: string | null;
  title: string;
  file?: string | null;
  session_uuid: string;
  status: string;
  fillable: boolean;
}

export interface WaveAccessResponse {
  wave_number: number;
  label: string;
  valid_from: string;
  valid_until: string;
  window_open: boolean;
  window_state?: 'open' | 'not_yet' | 'expired' | 'no_wave';
  release_message?: string | null;
  access_code: string;
  questionnaires: WaveQuestionnaireItem[];
  all_done: boolean;
}
