/** Lädt Fragebogen-JSON aus public/questionnaires und löst option_sets auf. */

export interface ResolvedOption {
  value: string | number;
  label: string;
}

export interface ResolvedItem {
  id: string;
  label: string;
  type: string;
  options: ResolvedOption[];
  min?: number;
  max?: number;
  required?: boolean;
  note?: string;
}

export interface ResolvedDefinition {
  id: string;
  version: string;
  title: string;
  items: ResolvedItem[];
}

type RawOption = { value: string | number; label: string; label_short?: string | null };
type RawItem = {
  id: string;
  label: string;
  type: string;
  option_set?: string | null;
  options?: RawOption[];
  min?: number | null;
  max?: number | null;
  required?: boolean;
  note?: string | null;
};
type RawDefinition = {
  id: string;
  version: string;
  title: string;
  items: RawItem[];
};
type OptionSetsFile = {
  sets: Record<string, { options: RawOption[] }>;
};
type QuestionTypesFile = {
  types: Array<{
    id: string;
    aliases?: string[];
    default_min?: number | null;
    default_max?: number | null;
    ui_hint?: string;
  }>;
};

const cache = new Map<string, Promise<ResolvedDefinition>>();

async function fetchJson<T>(path: string): Promise<T> {
  const res = await fetch(path);
  if (!res.ok) {
    throw new Error(`Fragebogen-Datei nicht ladbar: ${path} (${res.status})`);
  }
  return (await res.json()) as T;
}

function typeLookup(types: QuestionTypesFile) {
  const map = new Map<string, QuestionTypesFile['types'][number]>();
  for (const t of types.types) {
    map.set(t.id, t);
    for (const alias of t.aliases ?? []) {
      map.set(alias, t);
    }
  }
  return map;
}

export function resolveDefinition(
  raw: RawDefinition,
  optionSets: OptionSetsFile,
  questionTypes: QuestionTypesFile,
): ResolvedDefinition {
  const types = typeLookup(questionTypes);
  const items: ResolvedItem[] = raw.items.map((item) => {
    const typeDef = types.get(item.type);
    const canonical = typeDef?.id ?? item.type;
    let options: ResolvedOption[] = [];
    if (item.option_set && optionSets.sets[item.option_set]) {
      options = optionSets.sets[item.option_set].options.map((o) => ({
        value: o.value,
        label: o.label_short || o.label,
      }));
    } else if (item.options?.length) {
      options = item.options.map((o) => ({
        value: o.value,
        label: o.label_short || o.label,
      }));
    }
    let min = item.min ?? undefined;
    let max = item.max ?? undefined;
    if (canonical === 'scale10') {
      if (min == null) min = typeDef?.default_min ?? 0;
      if (max == null) max = typeDef?.default_max ?? 10;
      if (!options.length && min != null && max != null) {
        for (let v = Math.trunc(min); v <= Math.trunc(max); v += 1) {
          options.push({ value: v, label: String(v) });
        }
      }
    }
    return {
      id: item.id,
      label: item.label,
      type: canonical,
      options,
      min: min ?? undefined,
      max: max ?? undefined,
      required: item.required !== false,
      note: item.note?.trim() || undefined,
    };
  });
  return {
    id: raw.id,
    version: `${raw.id}-${raw.version}`,
    title: raw.title,
    items,
  };
}

export function loadQuestionnaireDefinition(file: string): Promise<ResolvedDefinition> {
  const safe = file.replace(/^\/+/, '');
  if (safe.includes('..') || safe.includes('/') || safe.includes('\\')) {
    return Promise.reject(new Error('Ungültiger Fragebogen-Dateiname'));
  }
  const cached = cache.get(safe);
  if (cached) {
    return cached;
  }
  const promise = (async () => {
    const base = `${import.meta.env.BASE_URL}questionnaires`.replace(/\/+$/, '');
    const [raw, optionSets, questionTypes] = await Promise.all([
      fetchJson<RawDefinition>(`${base}/${safe}`),
      fetchJson<OptionSetsFile>(`${base}/option_sets.json`),
      fetchJson<QuestionTypesFile>(`${base}/question_types.json`),
    ]);
    return resolveDefinition(raw, optionSets, questionTypes);
  })();
  cache.set(safe, promise);
  return promise;
}

export function clearQuestionnaireCache() {
  cache.clear();
}
