// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('../../services/api', () => ({
  api: { updateApiLimits: vi.fn().mockResolvedValue({ success: true, message: 'ok' }) },
}));

import { api } from '../../services/api';
import { ManageLimitModal } from './ManageLimitModal';

const renderModal = () => render(
  <ManageLimitModal isOpen onClose={() => {}} currentQuota={100000} currentWarningPct={75} onUpdated={() => {}} />,
);

describe('ManageLimitModal quota truthfulness', () => {
  afterEach(() => { cleanup(); vi.clearAllMocks(); });

  it('submits the token budget the admin entered', async () => {
    renderModal();
    fireEvent.change(screen.getByRole('combobox'), { target: { value: 'gemini' } });
    const tokenInput = screen.getByText('Token Budget (Tokens)').parentElement!.querySelector('input')!;
    fireEvent.change(tokenInput, { target: { value: '123000' } });
    fireEvent.submit(tokenInput.closest('form')!);
    await waitFor(() => expect(api.updateApiLimits).toHaveBeenCalledTimes(1));
    expect(api.updateApiLimits).toHaveBeenCalledWith(expect.objectContaining({ provider: 'gemini', token_quota: 123000 }));
  });

  it('labels SMTP and OTP limits as not enforced', () => {
    renderModal();
    const note = () => screen.getByTestId('limit-enforcement-note').textContent ?? '';
    fireEvent.change(screen.getByRole('combobox'), { target: { value: 'smtp' } });
    expect(note()).toMatch(/not enforced/);
    fireEvent.change(screen.getByRole('combobox'), { target: { value: 'otp' } });
    expect(note()).toMatch(/not enforced/);
    fireEvent.change(screen.getByRole('combobox'), { target: { value: 'gemini' } });
    expect(note()).toMatch(/^Enforced/);
    expect(screen.getByText(/no automatic email or dashboard alerts/)).toBeTruthy();
  });
});
