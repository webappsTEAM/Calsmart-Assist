// @vitest-environment jsdom
import { afterEach, describe, expect, it } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import { VisualRepresentationCard } from './VisualRepresentationCard';
import type { VisualRepresentationSpec } from '../../types';

const base = { should_generate: true, type: 'workflow', title: 'Synthetic workflow' } as unknown as VisualRepresentationSpec;
const show = (visual: VisualRepresentationSpec) => render(<VisualRepresentationCard visual={visual} />);

describe('VisualRepresentationCard highlights and approach', () => {
  afterEach(cleanup);

  it('adds no default claims or product names when the server supplies none', () => {
    const { container } = show(base);
    expect(screen.queryByText('Key Solution Highlights')).toBeNull();
    expect(screen.queryByText('Recommended System Approach')).toBeNull();
    expect(container.textContent).not.toMatch(/ERP, QC|TMS & Fleet|CAL Logistics|receiving to dispatch/);
  });

  it('shows exactly what the server supplies', () => {
    show({ ...base, key_highlights: ['Synthetic highlight'], recommended_approach: { product_name: 'Synthetic Suite' } } as VisualRepresentationSpec);
    expect(screen.getByText('Synthetic highlight')).toBeTruthy();
    expect(screen.getByText('Synthetic Suite')).toBeTruthy();
    expect(screen.queryByText(/Extend with/)).toBeNull();
  });
});
