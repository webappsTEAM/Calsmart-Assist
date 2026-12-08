// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('../../services/api', () => ({
  api: {
    getProductKnowledgeReadiness: vi.fn(),
    getProductKnowledgeDetail: vi.fn(),
    reviewCapabilityEvidence: vi.fn(),
    updateProductKnowledge: vi.fn(),
    addSharedDocument: vi.fn(),
  },
}));

import { api } from '../../services/api';
import { ProductKnowledgeReview } from './ProductKnowledgeReview';

const readiness = (over: Record<string, unknown> = {}) => ({
  product_id: 'p1', name: 'CALBUY', status: 'approved', documents_total: 1, documents_published: 0,
  documents_pending: 1, capabilities_total: 2, capabilities_reviewed: 0, capabilities_awaiting_review: 1,
  capabilities_eligible: 0, capabilities_missing_evidence: 1, chat_readiness: 'no_published_documents',
  chat_readiness_label: 'No approved or published documents', ...over,
});

const detail = {
  product: { id: 'p1', name: 'CALBUY', category: 'Procurement', tagline: 't', description: 'd', industries: ['Manufacturing'], supported_problems: [] },
  readiness: readiness(),
  documents: [{ id: 'd1', title: 'CALBUY Architecture', status: 'pending_approval', version: 1, chunks_count: 3, association: 'product' }],
  capabilities: [
    { id: 'c1', name: 'RFQ & Comparative Matrix', description: '', eligible: false, missing_information: '', related_source: '',
      evidence: [{ id: 'e1', status: 'proposed', document_id: 'd1', document_title: 'CALBUY Architecture', document_status: 'pending_approval',
        section: 'Module 2', excerpt: 'Builds side-by-side vendor evaluations.', limitations: 'Scoring weights are configured manually.',
        prepared_by: 'prepare_capability_evidence', reviewed_by: '', review_notes: 'Awaiting administrator review.',
        valid: true, problem: '', eligible: false }] },
    { id: 'c2', name: 'Supplier Portal', description: '', eligible: false, evidence: [],
      missing_information: 'A reviewed document describing the supplier portal.', related_source: '' },
  ],
};

const openProduct = async () => {
  render(<ProductKnowledgeReview />);
  await screen.findByText('No approved or published documents');
  fireEvent.change(screen.getByLabelText('Select product to review'), { target: { value: 'p1' } });
  await screen.findByText('Builds side-by-side vendor evaluations.');
};

describe('ProductKnowledgeReview', () => {
  beforeEach(() => {
    vi.mocked(api.getProductKnowledgeReadiness).mockResolvedValue({ generated_at: '', products: [readiness()] });
    vi.mocked(api.getProductKnowledgeDetail).mockResolvedValue(detail);
    vi.mocked(api.reviewCapabilityEvidence).mockResolvedValue({ success: true });
  });
  afterEach(() => { cleanup(); vi.clearAllMocks(); });

  it('shows real readiness counts and never labels a product with no approved evidence as ready', async () => {
    render(<ProductKnowledgeReview />);
    const row = (await screen.findByText('CALBUY', { selector: 'td' })).closest('tr')!;
    expect(within(row).getByText('0 / 1')).toBeTruthy();
    expect(within(row).getByText('No approved or published documents')).toBeTruthy();
    expect(row.textContent).not.toMatch(/ready|%/i);
  });

  it('shows evidence, limitations and missing documentation, and approves only on an explicit click', async () => {
    await openProduct();
    expect(screen.getByText(/Scoring weights are configured manually/)).toBeTruthy();
    expect(screen.getByText(/Missing evidence: A reviewed document describing the supplier portal/)).toBeTruthy();
    expect(api.reviewCapabilityEvidence).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: /Approve evidence/ }));
    await waitFor(() => expect(api.reviewCapabilityEvidence).toHaveBeenCalledWith('e1', 'approve', ''));
  });

  it('requires a note before rejecting evidence', async () => {
    await openProduct();
    fireEvent.click(screen.getByRole('button', { name: /Reject/ }));
    expect((await screen.findByRole('alert')).textContent).toMatch(/needs a note/);
    expect(api.reviewCapabilityEvidence).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText('Review notes for RFQ & Comparative Matrix'), { target: { value: 'Excerpt overstates scoring.' } });
    fireEvent.click(screen.getByRole('button', { name: /Reject/ }));
    await waitFor(() => expect(api.reviewCapabilityEvidence).toHaveBeenCalledWith('e1', 'reject', 'Excerpt overstates scoring.'));
  });
});
