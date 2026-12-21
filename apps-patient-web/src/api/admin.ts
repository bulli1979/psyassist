import type { CareSetting } from '../types';
import { apiFetch } from './client';

export type { CareSetting };

export interface AdminQuestionnaire {
  id: string;
  title: string;
  status: string;
  file?: string;
  is_default?: boolean;
}

export interface WavePlanEntry {
  wave_number: number;
  label: string;
  description?: string;
  questionnaire_ids: string[];
  offset_days_from_admission?: number | null;
  offset_days_from_wave_5?: number | null;
}

export interface WavePlan {
  version: number;
  description?: string;
  care_setting?: CareSetting | null;
  open_days: number;
  waves: WavePlanEntry[];
}

export interface WavePlanResponse {
  plan: WavePlan;
  bundle?: Record<string, WavePlan>;
  care_setting?: CareSetting;
  questionnaires: AdminQuestionnaire[];
  source: 'defaults' | 'seed' | 'override' | string;
  assignable_status?: 'active' | string;
}

export function fetchWavePlan(
  getToken?: () => Promise<string | null>,
  careSetting: CareSetting = 'stationaer',
) {
  const q = encodeURIComponent(careSetting);
  return apiFetch<WavePlanResponse>(`/admin/wave-plan?care_setting=${q}`, { method: 'GET' }, getToken);
}

export function saveWavePlan(
  body: {
    care_setting?: CareSetting;
    open_days?: number;
    sync_wave1_questionnaires?: boolean;
    waves: {
      wave_number: number;
      questionnaire_ids: string[];
      offset_days_from_admission?: number | null;
      label?: string;
      description?: string;
    }[];
  },
  getToken?: () => Promise<string | null>,
) {
  return apiFetch<WavePlanResponse>(
    '/admin/wave-plan',
    { method: 'PUT', body: JSON.stringify(body) },
    getToken,
  );
}

export interface Therapy {
  id: string;
  name: string;
}

export interface CareGroup {
  id: string;
  name: string;
  care_setting: CareSetting;
  therapy_ids: string[];
  assignment_params: string[];
}

export interface AssignmentParam {
  id: string;
  title: string;
  domain?: string | null;
}

export function fetchTherapies(getToken?: () => Promise<string | null>) {
  return apiFetch<{ items: Therapy[] }>('/admin/therapies', { method: 'GET' }, getToken);
}

export function createTherapy(name: string, getToken?: () => Promise<string | null>) {
  return apiFetch<Therapy>(
    '/admin/therapies',
    { method: 'POST', body: JSON.stringify({ name }) },
    getToken,
  );
}

export function updateTherapy(id: string, name: string, getToken?: () => Promise<string | null>) {
  return apiFetch<Therapy>(
    `/admin/therapies/${id}`,
    { method: 'PATCH', body: JSON.stringify({ name }) },
    getToken,
  );
}

export function deleteTherapy(id: string, getToken?: () => Promise<string | null>) {
  return apiFetch<void>(`/admin/therapies/${id}`, { method: 'DELETE' }, getToken);
}

export function fetchGroups(getToken?: () => Promise<string | null>) {
  return apiFetch<{ items: CareGroup[] }>('/admin/groups', { method: 'GET' }, getToken);
}

export function createGroup(
  body: {
    name: string;
    care_setting: CareSetting;
    therapy_ids: string[];
    assignment_params: string[];
  },
  getToken?: () => Promise<string | null>,
) {
  return apiFetch<CareGroup>(
    '/admin/groups',
    { method: 'POST', body: JSON.stringify(body) },
    getToken,
  );
}

export function updateGroup(
  id: string,
  body: Partial<{
    name: string;
    care_setting: CareSetting;
    therapy_ids: string[];
    assignment_params: string[];
  }>,
  getToken?: () => Promise<string | null>,
) {
  return apiFetch<CareGroup>(
    `/admin/groups/${id}`,
    { method: 'PATCH', body: JSON.stringify(body) },
    getToken,
  );
}

export function deleteGroup(id: string, getToken?: () => Promise<string | null>) {
  return apiFetch<void>(`/admin/groups/${id}`, { method: 'DELETE' }, getToken);
}

export function fetchAssignmentParams(getToken?: () => Promise<string | null>) {
  return apiFetch<{ items: AssignmentParam[] }>(
    '/admin/assignment-params',
    { method: 'GET' },
    getToken,
  );
}

export interface EmiMember {
  id: string;
  patient_number?: string | null;
  first_name?: string | null;
  last_name?: string | null;
  display_name: string;
}

export interface EmiParticipant {
  patient_id: string;
  patient_number?: string | null;
  first_name?: string | null;
  last_name?: string | null;
  status: 'open' | 'done';
  emi_score?: number | null;
}

export interface EmiSession {
  id: string;
  group_id: string;
  group_name: string;
  therapy_id: string;
  therapy_name: string;
  therapist_id?: string | null;
  therapist_name?: string | null;
  session_date: string;
  group_hour_label?: string | null;
  status: 'draft' | 'in_progress' | 'completed';
  participants: EmiParticipant[];
  completed_count: number;
  participant_count: number;
}

export interface GroupEmiContext {
  group: CareGroup;
  therapies: Therapy[];
  all_therapies: Therapy[];
  members: EmiMember[];
  sessions: EmiSession[];
}

export function fetchGroupEmiContext(groupId: string, getToken?: () => Promise<string | null>) {
  return apiFetch<GroupEmiContext>(`/admin/groups/${groupId}/emi`, { method: 'GET' }, getToken);
}

export function createEmiSession(
  groupId: string,
  body: {
    therapy_id: string;
    session_date: string;
    group_hour_label?: string;
  },
  getToken?: () => Promise<string | null>,
) {
  return apiFetch<EmiSession>(
    `/admin/groups/${groupId}/emi-sessions`,
    { method: 'POST', body: JSON.stringify(body) },
    getToken,
  );
}

export function fetchEmiSession(sessionId: string, getToken?: () => Promise<string | null>) {
  return apiFetch<EmiSession>(`/admin/emi-sessions/${sessionId}`, { method: 'GET' }, getToken);
}

export function saveEmiScores(
  sessionId: string,
  scores: Array<{ patient_id: string; emi_score: number | null }>,
  getToken?: () => Promise<string | null>,
) {
  return apiFetch<EmiSession>(
    `/admin/emi-sessions/${sessionId}/scores`,
    { method: 'PUT', body: JSON.stringify({ scores }) },
    getToken,
  );
}

export interface SocioQuestion {
  id: string;
  kind: 'scale' | 'votes';
  role?: 'alpha' | 'beta' | 'omega';
  text: string;
  hint?: string;
}

export interface SocioSheet {
  person_id: string;
  kind: 'patient' | 'therapist';
  name: string;
  patient_number?: string | null;
  frage_1: number | null;
  frage_2: number | null;
  einfluss: number;
  wirklichkeit: number;
  gestoert: number;
  zusammen: number;
  kontakt: number;
  wahl_einfluss?: string | null;
  wahl_wirklichkeit?: string | null;
  wahl_gestoert?: string | null;
  wahl_zusammen?: string | null;
  wahl_kontakt?: string | null;
  alpha: boolean;
  beta: boolean;
  omega: boolean;
}

export interface SocioSession {
  id: string;
  group_id: string;
  group_name: string;
  therapy_id: string;
  therapy_name: string;
  session_date: string;
  group_hour_label?: string | null;
  status: 'in_progress' | 'completed';
  rows: SocioSheet[];
  questions: SocioQuestion[];
  row_count: number;
}

export interface GroupSocioContext {
  group: CareGroup;
  therapies: Therapy[];
  all_therapies: Therapy[];
  rows: Array<Pick<SocioSheet, 'person_id' | 'kind' | 'name' | 'patient_number'>>;
  sessions: SocioSession[];
}

export function fetchGroupSocioContext(groupId: string, getToken?: () => Promise<string | null>) {
  return apiFetch<GroupSocioContext>(`/admin/groups/${groupId}/sozio`, { method: 'GET' }, getToken);
}

export function createSocioSession(
  groupId: string,
  body: { therapy_id: string; session_date: string; group_hour_label?: string },
  getToken?: () => Promise<string | null>,
) {
  return apiFetch<SocioSession>(
    `/admin/groups/${groupId}/sozio-sessions`,
    { method: 'POST', body: JSON.stringify(body) },
    getToken,
  );
}

export function fetchSocioSession(sessionId: string, getToken?: () => Promise<string | null>) {
  return apiFetch<SocioSession>(`/admin/sozio-sessions/${sessionId}`, { method: 'GET' }, getToken);
}

export function saveSocioSheets(
  sessionId: string,
  rows: Array<{
    person_id: string;
    frage_1: number;
    frage_2: number;
    wahl_einfluss: string | null;
    wahl_wirklichkeit: string | null;
    wahl_gestoert: string | null;
    wahl_zusammen: string | null;
    wahl_kontakt: string | null;
  }>,
  getToken?: () => Promise<string | null>,
) {
  return apiFetch<SocioSession>(
    `/admin/sozio-sessions/${sessionId}/sheets`,
    { method: 'PUT', body: JSON.stringify({ rows }) },
    getToken,
  );
}
