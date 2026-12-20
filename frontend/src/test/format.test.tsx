import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { formatDateIN, formatGrams, formatINR } from '@/utils/format';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { StatsCard } from '@/components/ui/StatsCard';

describe('Indian formatting utilities', () => {
  it('formats INR currency with Indian grouping', () => {
    expect(formatINR(125000)).toContain('1,25,000.00');
  });

  it('formats gold weight in grams', () => {
    expect(formatGrams(12.5)).toBe('12.5000 g');
  });

  it('formats dates in DD-MM-YYYY', () => {
    expect(formatDateIN('2026-12-18')).toBe('18-12-2026');
  });
});

describe('Reusable UI components', () => {
  it('renders StatusBadge', () => {
    render(<StatusBadge status="Active" />);
    expect(screen.getByText('Active')).toBeInTheDocument();
  });

  it('renders StatsCard', () => {
    render(<StatsCard title="Total Gold" value="25.0000 g" subtitle="DEMO" />);
    expect(screen.getByText('Total Gold')).toBeInTheDocument();
    expect(screen.getByText('25.0000 g')).toBeInTheDocument();
  });
});
