// @vitest-environment jsdom
import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MarkdownRenderer } from './MarkdownRenderer';

const answer = '### What can you do with it?\n\nPlan work orders and track spare parts.\n\n| Category | Technology |\n|---|---|\n| Database | PostgreSQL |';

describe('MarkdownRenderer conversational variant', () => {
  it('renders readable body text, plain headings and a clean table', () => {
    const { container } = render(<MarkdownRenderer content={answer} variant="conversational" />);
    const heading = screen.getByRole('heading', { name: 'What can you do with it?' });
    expect(heading.className).toContain('text-[17px]');
    expect(heading.querySelector('svg')).toBeNull();            // no icon box decoration
    const paragraph = screen.getByText('Plan work orders and track spare parts.');
    expect(paragraph.className).toContain('text-[15px]');
    expect(screen.getByRole('table')).toBeTruthy();
    expect(container.querySelector('details')).toBeNull();       // no nested accordions
  });

  it('keeps the compact default style for general consultation', () => {
    render(<MarkdownRenderer content="Plain answer." />);
    expect(screen.getByText('Plain answer.').className).toContain('text-sm');
  });
});
