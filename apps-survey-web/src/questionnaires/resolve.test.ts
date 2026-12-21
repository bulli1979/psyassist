import { describe, expect, it } from 'vitest';
import { resolveDefinition } from './resolve';

const TYPES = {
  version: 1,
  types: [
    {
      id: 'likert',
      requires_options: true,
      answer_value: 'scalar' as const,
      ui_hint: 'radio_scale' as const,
      aliases: [],
    },
    {
      id: 'choice',
      requires_options: true,
      answer_value: 'scalar' as const,
      ui_hint: 'radio' as const,
      aliases: [],
    },
    {
      id: 'scale10',
      requires_options: false,
      answer_value: 'number' as const,
      ui_hint: 'numeric_scale' as const,
      aliases: ['scale'],
      default_min: 0,
      default_max: 10,
    },
  ],
};

const OPTION_SETS = {
  sets: {
    likert5: {
      options: [
        { value: 1, label: 'Nie' },
        { value: 5, label: 'Immer' },
      ],
    },
  },
};

describe('resolveDefinition', () => {
  it('löst option_set auf und behält Labels', () => {
    const resolved = resolveDefinition(
      {
        id: 'demo',
        version: '1.0.0',
        title: 'Demo',
        items: [
          {
            id: 'A1',
            label: 'Frage A',
            type: 'likert',
            option_set: 'likert5',
          },
        ],
      },
      OPTION_SETS,
      TYPES,
    );
    expect(resolved.version).toBe('demo-1.0.0');
    expect(resolved.items).toHaveLength(1);
    expect(resolved.items[0].options).toEqual([
      { value: 1, label: 'Nie' },
      { value: 5, label: 'Immer' },
    ]);
  });

  it('erzeugt scale10-Optionen aus min/max', () => {
    const resolved = resolveDefinition(
      {
        id: 'demo',
        version: '1',
        title: 'Demo',
        items: [{ id: 'S1', label: 'Skala', type: 'scale10', min: 0, max: 2 }],
      },
      { sets: {} },
      TYPES,
    );
    expect(resolved.items[0].options.map((o) => o.value)).toEqual([0, 1, 2]);
  });

  it('nutzt inline options wenn kein option_set', () => {
    const resolved = resolveDefinition(
      {
        id: 'demo',
        version: '1',
        title: 'Demo',
        items: [
          {
            id: 'C1',
            label: 'Wahl',
            type: 'choice',
            options: [{ value: 'ja', label: 'Ja', label_short: 'J' }],
          },
        ],
      },
      { sets: {} },
      TYPES,
    );
    expect(resolved.items[0].options[0]).toEqual({ value: 'ja', label: 'J' });
  });
});
