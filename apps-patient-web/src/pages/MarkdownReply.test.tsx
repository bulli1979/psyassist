import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { MarkdownReply } from './MarkdownReply';

describe('MarkdownReply', () => {
  it('setzt Markdown um und lässt HTML aus', () => {
    render(<MarkdownReply text={'**Wichtig**\n\n<script>alert(1)</script>'} />);
    expect(screen.getByText('Wichtig').tagName).toBe('STRONG');
    expect(document.querySelector('script')).toBeNull();
  });
});
