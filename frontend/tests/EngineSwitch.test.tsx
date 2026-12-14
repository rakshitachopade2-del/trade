import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import EngineSwitch from '../src/components/EngineSwitch';

const engines = [
  { id: 'claude-code', label: 'Claude', models: [{ id: 'claude-opus-5-5', label: 'Opus 5.5' }] },
  { id: 'codex', label: 'ChatGPT', models: [{ id: 'gpt-6.2-sol', label: 'GPT-6.2-Sol' }] },
];
const reply = (body: object, status = 200) => Promise.resolve(new Response(JSON.stringify(body), { status }));

afterEach(() => vi.unstubAllGlobals());

it('distinguishes an unavailable setting from a confirmed Off', async () => {
  vi.stubGlobal('fetch', vi.fn().mockReturnValue(reply({ detail: 'Not Found' }, 404)));
  render(<EngineSwitch />);
  const select = screen.getByLabelText('AI model');
  expect(select).toHaveDisplayValue('Loading settings…');
  await waitFor(() => expect(select).toHaveDisplayValue('Settings unavailable'));
  expect(select).toBeDisabled();
});

it('starts off and saves the chosen engine and model', async () => {
  const fetchMock = vi.fn()
    .mockReturnValueOnce(reply({ ai_enabled: false, engine: 'claude-code', model: null, engines }))
    .mockReturnValueOnce(reply({ ai_enabled: true, engine: 'codex', model: 'gpt-6.2-sol', engines }));
  vi.stubGlobal('fetch', fetchMock);
  render(<EngineSwitch />);
  const select = screen.getByLabelText('AI model');
  await waitFor(() => expect(select).toBeEnabled());
  expect(select).toHaveValue('off');
  fireEvent.change(select, { target: { value: 'codex|gpt-6.2-sol' } });
  await waitFor(() => expect(select).toHaveValue('codex|gpt-6.2-sol'));
  const [url, init] = fetchMock.mock.calls[1];
  expect(url).toBe('/api/ideas/settings');
  expect(JSON.parse(init.body)).toEqual({ ai_enabled: true, engine: 'codex', model: 'gpt-6.2-sol' });
});

it('keeps the saved choice and shows why a change failed', async () => {
  vi.stubGlobal('fetch', vi.fn()
    .mockReturnValueOnce(reply({ ai_enabled: true, engine: 'claude-code', model: 'claude-opus-5-5', engines }))
    .mockReturnValueOnce(reply({ detail: 'Open this desk using its loopback address.' }, 403)));
  render(<EngineSwitch />);
  const select = screen.getByLabelText('AI model');
  await waitFor(() => expect(select).toHaveValue('claude-code|claude-opus-5-5'));
  fireEvent.change(select, { target: { value: 'off' } });
  expect(await screen.findByRole('alert')).toHaveAttribute('title', 'Open this desk using its loopback address.');
  expect(select).toHaveValue('claude-code|claude-opus-5-5');
});
