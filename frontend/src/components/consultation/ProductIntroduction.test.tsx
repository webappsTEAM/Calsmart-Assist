// @vitest-environment jsdom
// P02/P10/P11/P22 (unit): the structured product introduction renders only what the server sent.
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';
import { ProductIntroduction } from './ProductIntroduction';

const intro = {
  title: 'Welcome to the Example product chat.',
  header: 'Category · Tagline',
  sections: [
    { key: 'overview', title: 'Product overview', summary: 'Overview text from the document.', sources: ['Example — Overview'] },
    { key: 'modules', title: 'Main modules', summary: '1. **Alpha** — first', detail: '### Alpha\n\nFull module text.' },
    { key: 'architecture', title: 'Architecture and technologies', summary: '- Layer one' },
    { key: 'empty', title: 'Unsupported section', summary: '' },
  ],
  note: 'This chat covers Example only. Pricing needs confirmation from the CALDIM team.',
};

afterEach(cleanup);

describe('ProductIntroduction', () => {
  it('renders each supported section as an expandable block, with the first sections open', () => {
    const { container } = render(<ProductIntroduction intro={intro} />);
    const blocks = container.querySelectorAll('details[data-section]');
    expect(blocks).toHaveLength(3);                       // sections without content are not shown
    expect((container.querySelector('details[data-section="overview"]') as HTMLDetailsElement).open).toBe(true);
    expect((container.querySelector('details[data-section="architecture"]') as HTMLDetailsElement).open).toBe(false);
    expect(screen.getByText('Overview text from the document.')).toBeTruthy();
    expect(screen.getByText('Show full documented detail')).toBeTruthy();
    expect(screen.getByText(/Source: Example — Overview/)).toBeTruthy();
  });

  it('keeps the limitations note as a quiet note, never an internal review warning', () => {
    render(<ProductIntroduction intro={intro} />);
    const note = screen.getByRole('note');
    expect(note.textContent).toMatch(/confirmation from the CALDIM team/);
    expect(document.body.textContent).not.toMatch(/completed documentation review/);
  });
});
