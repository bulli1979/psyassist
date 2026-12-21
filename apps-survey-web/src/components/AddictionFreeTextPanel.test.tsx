import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { AddictionFreeTextPanel } from './AddictionFreeTextPanel';

describe('AddictionFreeTextPanel', () => {
  it('zeigt bei der Medien-Angabe den roten Hinweis auf die KI-Einschätzung', () => {
    render(
      <AddictionFreeTextPanel
        data={{
          item_id: 'MEDIEN3',
          raw_text: 'Fortnite und Playstation zocken',
          matches: [{ id: 'gaming', label_de: 'Computerspiele / Gaming' }],
        }}
      />,
    );

    expect(screen.getByText(/Fortnite und Playstation zocken/)).toBeInTheDocument();
    expect(screen.getByText(/Computerspiele \/ Gaming/)).toBeInTheDocument();
    const note = screen.getByText(
      'Hinweis: Diese Einschätzung wurde durch KI (automatisierte Auswertung) erstellt und muss durch Fachpersonal überprüft werden.',
    );
    expect(note).toHaveClass('addiction-panel-ki');
  });

  it('bleibt ohne Medien-Angabe ausgeblendet', () => {
    const { container } = render(<AddictionFreeTextPanel data={null} />);
    expect(container).toBeEmptyDOMElement();
  });
});
