// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { SolutionRecommendations } from './SolutionRecommendations';
import type { Product, SolutionRecommendation } from '../../types';

const rec = (over: Partial<SolutionRecommendation> = {}): SolutionRecommendation => ({
  product_id: 'p1', product_name: 'Synthetic Suite', slug: 'synthetic', category: 'workforce',
  overview: 'A synthetic workforce product.', suitability: 'candidate', suitability_label: 'Candidate for evaluation',
  requirements: [{ id: 'timesheet', label: 'Timesheet management', level: 'documented', level_label: 'Documented' }],
  features: [{ title: 'Timesheet Entry', level: 'documented' }],
  missing: ['Capabilities have not yet been reviewed and approved by CALDIM'], approved_evidence: false, ...over,
});

const catalog = [{ id: 'p1', name: 'Synthetic Suite', description: 'Catalog description.',
  capabilities: [{ id: 'c1', name: 'Timesheet Entry', description: '', is_verified: true }] }] as unknown as Product[];

describe('SolutionRecommendations', () => {
  afterEach(cleanup);

  it('shows a readable card: why it is relevant, its features, and its limitation, without internal labels', () => {
    const item = rec({ why: 'Relevant to your needs for timesheets.', limitation: 'Our team can confirm the details.' });
    render(<SolutionRecommendations recommendations={[item]} catalogProducts={catalog} onExploreProductChat={() => {}} />);
    const card = within(screen.getByRole('article', { name: 'Synthetic Suite' }));
    expect(card.getByText('Relevant to your needs for timesheets.')).toBeTruthy();
    expect(card.getByText('Our team can confirm the details.')).toBeTruthy();
    expect(card.getByText('Timesheet Entry')).toBeTruthy();
    expect(card.queryByText(/Candidate for evaluation|Documented|not yet been reviewed/)).toBeNull();
    expect(screen.queryByText(/%/)).toBeNull();
  });

  it('keeps uncertainty visible for messages saved before the compact card', () => {
    render(<SolutionRecommendations recommendations={[rec()]} catalogProducts={catalog} onExploreProductChat={() => {}} />);
    expect(screen.getByText(/team can confirm/)).toBeTruthy();
  });

  it('uses the full width for detailed cards and two columns for minimal cards', () => {
    const props = { catalogProducts: catalog, onExploreProductChat: () => {} };
    const minimal = rec({ features: [] });
    const { rerender } = render(<SolutionRecommendations recommendations={[minimal]} {...props} />);
    const section = () => screen.getByRole('region', { name: 'Suggested CALDIM products' });
    expect(section().className).not.toContain('sm:grid-cols-2');
    rerender(<SolutionRecommendations recommendations={[minimal, rec({ product_id: 'p2', product_name: 'Other', features: [] })]} {...props} />);
    expect(section().className).toContain('sm:grid-cols-2');
  });

  it('opens the product chat for the card product', () => {
    const open = vi.fn();
    render(<SolutionRecommendations recommendations={[rec()]} catalogProducts={catalog} onExploreProductChat={open} />);
    fireEvent.click(screen.getByRole('button', { name: /Explore Product Chat/ }));
    expect(open).toHaveBeenCalledWith('p1');
  });

  it('lists catalogued modules without claiming they were reviewed', () => {
    render(<SolutionRecommendations recommendations={[rec()]} catalogProducts={catalog} onExploreProductChat={() => {}} />);
    fireEvent.click(screen.getByRole('button', { name: /View Architecture & Modules/ }));
    const dialog = within(screen.getByRole('dialog'));
    expect(dialog.getByText('Timesheet Entry')).toBeTruthy();
    expect(dialog.getByText(/listed in the product catalog/)).toBeTruthy();
    expect(dialog.queryByText(/Reviewed by CALDIM|verified/i)).toBeNull();
    fireEvent.keyDown(window, { key: 'Escape' });
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('renders nothing when there is no recommendation', () => {
    const { container } = render(<SolutionRecommendations recommendations={[]} catalogProducts={catalog} onExploreProductChat={() => {}} />);
    expect(container.innerHTML).toBe('');
  });
});
