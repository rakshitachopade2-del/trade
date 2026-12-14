import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import StockSearch from '../src/components/StockSearch';

// Local name-matching fixtures only.
const stocks = [
  { symbol: 'UNIONBANK', name: 'Union Bank of India' },
  { symbol: 'M&M', name: 'Mahindra & Mahindra Limited' },
  { symbol: 'BANKINDIA', name: 'Bank of India' },
  { symbol: 'AXISBANK', name: 'Axis Bank Limited' },
];

function setup() {
  const user = userEvent.setup();
  const onSelect = vi.fn();
  const view = render(<StockSearch stocks={stocks} onSelect={onSelect} />);
  const input = screen.getByRole('combobox', { name: 'Find a company or symbol' });
  return { user, input, onSelect, ...view };
}

it.each(['Union Bank', 'uNiOn BaNk Of India', 'nse: UNIONBANK'])(
  'finds %s locally and waits for selection', async query => {
    const fetch = vi.fn();
    vi.stubGlobal('fetch', fetch);
    const { user, input, onSelect } = setup();
    await user.type(input, query);
    expect(input).toHaveAttribute('aria-controls', screen.getByRole('listbox').id);
    expect(screen.getByRole('option', { name: /UNIONBANK Union Bank of India/ })).toBeVisible();
    expect(onSelect).not.toHaveBeenCalled();
    await user.keyboard('{Enter}');
    expect(onSelect).toHaveBeenCalledExactlyOnceWith('UNIONBANK');
    expect(input).toHaveValue('');
    expect(input).toHaveAttribute('aria-expanded', 'false');
    expect(fetch).not.toHaveBeenCalled();
  },
);

it('never defaults to the first ambiguous match and keeps keyboard focus in the field', async () => {
  const { user, input, onSelect } = setup();
  await user.type(input, 'bank{Enter}');
  expect(onSelect).not.toHaveBeenCalled();
  expect(screen.getByRole('status')).toHaveTextContent('Select a stock');
  expect(input).not.toHaveAttribute('aria-activedescendant');
  const options = screen.getAllByRole('option');
  await user.keyboard('{ArrowUp}');
  expect(input).toHaveAttribute('aria-activedescendant', options.at(-1)!.id);
  await user.keyboard('{ArrowDown}');
  expect(input).toHaveAttribute('aria-activedescendant', options[0].id);
  expect(options[0]).toHaveAttribute('aria-selected', 'true');
  expect(input).toHaveFocus();
  await user.keyboard('{Enter}');
  expect(onSelect).toHaveBeenCalledExactlyOnceWith('BANKINDIA');
});

it('preserves the actual trading symbol after a pointer selection', async () => {
  const { user, input, onSelect } = setup();
  await user.type(input, 'M & M');
  await user.click(screen.getByRole('option', { name: /Mahindra/ }));
  expect(onSelect).toHaveBeenCalledExactlyOnceWith('M&M');
  expect(input).toHaveFocus();
  expect(screen.queryByRole('listbox')).toBeNull();
});

it('dismisses unmatched input and suggestions with Escape or Tab without selecting', async () => {
  const { user, input, onSelect } = setup();
  await user.type(input, 'missing{Enter}');
  expect(screen.getByRole('status')).toHaveTextContent('No match in the 4 saved stocks');
  await user.keyboard('{Escape}');
  expect(input).toHaveValue('');
  expect(screen.queryByRole('status')).toBeNull();
  await user.type(input, 'bank{ArrowDown}');
  await user.tab();
  expect(screen.queryByRole('listbox')).toBeNull();
  expect(onSelect).not.toHaveBeenCalled();
});

it('does not substitute a different stock if the selected suggestion leaves the roster', async () => {
  const { user, input, onSelect, rerender } = setup();
  await user.type(input, 'bank{ArrowDown}');
  rerender(<StockSearch stocks={[stocks[0]]} onSelect={onSelect} />);
  expect(input).not.toHaveAttribute('aria-activedescendant');
  await user.keyboard('{Enter}');
  expect(onSelect).not.toHaveBeenCalled();
  rerender(<StockSearch stocks={stocks} onSelect={onSelect} disabled />);
  expect(input).toBeDisabled();
  expect(screen.queryByRole('listbox')).toBeNull();
});
