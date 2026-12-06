import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { formatCurrency, formatTimeRemaining } from '@/utils/format';
import { CountdownBadge } from '@/components/CountdownBadge';

describe('format utilities', () => {
  it('formats INR currency properly', () => {
    expect(formatCurrency(26500)).toBe('₹26,500');
  });

  it('returns Ended when target time is in the past', () => {
    const past = new Date(Date.now() - 60_000).toISOString();
    expect(formatTimeRemaining(past).isExpired).toBe(true);
    expect(formatTimeRemaining(past).label).toBe('Ended');
  });

  it('marks urgent when under 1 hour remaining', () => {
    const soon = new Date(Date.now() + 15 * 60_000).toISOString();
    const res = formatTimeRemaining(soon);
    expect(res.isExpired).toBe(false);
    expect(res.isUrgent).toBe(true);
  });
});

describe('CountdownBadge component', () => {
  it('renders SOLD badge for sold auctions', () => {
    render(<CountdownBadge endsAt={new Date().toISOString()} status="sold" />);
    expect(screen.getByText('SOLD')).toBeInTheDocument();
  });

  it('renders Starts in badge for scheduled auctions', () => {
    const future = new Date(Date.now() + 7200_000).toISOString();
    render(<CountdownBadge endsAt={future} startsAt={future} status="scheduled" />);
    expect(screen.getByText(/Starts in/i)).toBeInTheDocument();
  });
});
