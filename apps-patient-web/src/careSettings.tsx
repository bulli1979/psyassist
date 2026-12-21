import type { CareSetting } from './types';

export const CARE_SETTINGS: { id: CareSetting; label: string }[] = [
  { id: 'stationaer', label: 'Stationär' },
  { id: 'tagesklinik_tk', label: 'Tagesklinik (TK)' },
  { id: 'ambulant', label: 'Ambulant' },
];

export const CARE_LABEL: Record<CareSetting, string> = {
  stationaer: 'Stationär',
  tagesklinik_tk: 'Tagesklinik (TK)',
  ambulant: 'Ambulant',
};

export function careRank(setting?: string | null): number {
  const index = CARE_SETTINGS.findIndex((item) => item.id === setting);
  return index < 0 ? CARE_SETTINGS.length : index;
}

export function CareSettingOptions() {
  return CARE_SETTINGS.map((item) => (
    <option key={item.id} value={item.id}>
      {item.label}
    </option>
  ));
}
