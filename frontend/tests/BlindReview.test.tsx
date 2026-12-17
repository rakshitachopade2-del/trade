import { fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import StrategyResearch from '../src/components/StrategyResearch';
import { rounds } from '../src/reviewFixtures.json';
import { createTrial, restoreTrial } from '../src/reviewTrial';

const key = 'trade:blind-chart-review-v1';
function show() {
  window.history.replaceState(null, '', '/desk#strategies/blind');
  return render(<StrategyResearch />);
}
const button = (name: RegExp | string) => screen.getByRole('button', { name });
const click = (name: RegExp | string) => fireEvent.click(button(name));
const open = (index: number) => fireEvent.click(within(
  screen.getByRole('group', { name: 'Five ranked charts' }),
).getAllByRole('button')[index]);

afterEach(() => {
  window.history.replaceState(null, '', '/');
  window.localStorage.removeItem(key);
});

it('keeps assignments hidden, measures only distinct opens and locks four rounds before revealing the methods', () => {
  const network = vi.fn();
  vi.stubGlobal('fetch', network);
  localStorage.setItem(key, JSON.stringify(createTrial('desk')));
  show();
  expect(screen.getByRole('link', { name: 'Blind review' })).toHaveAttribute('aria-current', 'page');
  expect(screen.getByText(/Synthetic charts/)).toBeVisible();
  for (let i = 0; i < 4; i++) {
    const lock = i === 3 ? 'Lock and compare' : 'Lock round';
    click(new RegExp('Start round ' + (i + 1)));
    expect(screen.queryByText('Desk ranking')).toBeNull();
    expect(screen.queryByText('Distance only')).toBeNull();
    expect(button(lock)).toBeDisabled();
    const names = rounds[i][i === 0 || i === 3 ? 'desk' : 'distance'];
    const list = within(screen.getByRole('group', { name: 'Five ranked charts' }));
    expect(list.getAllByRole('button').map(row => row.querySelector('strong')?.textContent)).toEqual(names);
    open(0);
    expect(screen.getByRole('img', { name: /^Synthetic prices/ })).toBeVisible();
    click('Worth a look');
    open(1);
    expect(button(lock)).toBeDisabled();
    click('Pass');
    open(0);
    expect(button('Worth a look')).toHaveAttribute('aria-pressed', 'true');
    if (i === 0) click('Pass');
    expect(screen.getByRole('status')).toHaveTextContent('2 rated · 3 unopened');
    click(lock);
  }
  const report = within(screen.getByRole('table'));
  expect(report.getByRole('row', { name: 'Worth a look 1 2' })).toBeVisible();
  expect(report.getByRole('row', { name: 'Unopened 6 6' })).toBeVisible();
  const href = screen.getByRole('link', { name: /Save results/ }).getAttribute('href')!;
  const result = JSON.parse(decodeURIComponent(href.split(',')[1]));
  expect(result.mode).toBe('synthetic');
  expect(result.rounds[0]).toMatchObject({ method: 'desk', shown: rounds[0].desk });
  expect(result.totals.distance).toMatchObject({ opened: 4, useful: 2, passed: 2 });
  expect(network).not.toHaveBeenCalled();
  const original = localStorage.getItem(key);
  click('Practice again');
  click(/Start round 1/);
  expect(screen.getByText(/Synthetic charts · Practice/)).toBeVisible();
  expect(localStorage.getItem(key)).toBe(original);
});

it('resumes pending votes without reopening or reassigning the round', () => {
  const view = show();
  click(/Start round 1/);
  open(2);
  const id = restoreTrial(localStorage.getItem(key)!, rounds)!.current.opened[0];
  click('Pause');
  expect(screen.queryByText(id)).toBeNull();
  view.unmount();
  show();
  click(/Resume round/);
  expect(button('Lock round')).toBeDisabled();
  open(2);
  expect(screen.getByRole('group', { name: 'Your decision for ' + id })).toBeVisible();
  click('Pass');
  expect(button('Lock round')).toBeEnabled();
});
