// Separate offline pages. The synthetic exercises never open the private study.
import { execFileSync } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

const frontend = fileURLToPath(new URL('.', import.meta.url));
const root = resolve(frontend, '..');
const run = (...args) => JSON.parse(execFileSync(resolve(root, '.venv/bin/python'),
  ['-B', '-m', ...args], { cwd: root, encoding: 'utf8' }));

function exercise() {
  const examples = run('backend.app.behaviour_demo', '--json');
  const synthetic = source => typeof source === 'string' && source.startsWith('SYNTHETIC');
  if (examples.length < 2 || !examples.every(item => item.mode === 'synthetic' && synthetic(item.calendar_source) &&
      [item.current, ...item.observations].every(row =>
        [row.source, row.instrument_source, row.listing_source, row.actions_source].every(synthetic) &&
        (!row.filings || (synthetic(row.filings.source) &&
          (!row.filings.release_source || synthetic(row.filings.release_source)))) &&
        (!row.later_window || synthetic(row.later_window.source))))) {
    throw Error('Only the bundled fictional stocks may be displayed.');
  }
  // Keep the per-session audit trail in the CLI output. Only summaries go to the display.
  const profiles = examples.map(({ observations, ...summary }) => summary);
  return { component: 'StockBehaviour', props: { profiles }, directory: 'stock-behaviour',
    title: 'Stock behaviour · Synthetic exercise' };
}

function historical() {
  const report = run('backend.app.earnings_behaviour', '--events', ...process.argv.slice(3));
  return { component: 'EarningsGapStudy', props: { report }, directory: 'earnings-gaps',
    title: 'Quarterly results · Private historical study' };
}

function news() {
  const examples = run('backend.app.opening_news_demo');
  if (!examples.length || !examples.every(row => row.mode === 'synthetic' && row.symbol.startsWith('DEMO_') &&
      [row.news.original, row.news.later].every(note => !note ||
        ((!note.lead || (!note.lead.url && note.lead.source_label.startsWith('Synthetic'))) &&
          note.checks.every(check => check.source_label.startsWith('Synthetic')))))) {
    throw Error('Only fictional news examples may be displayed.');
  }
  return { component: 'OpeningNewsDemo', props: { examples }, directory: 'opening-news',
    title: 'Opening moves and news · Synthetic exercise' };
}

function combined() {
  const examples = run('backend.app.combined_demo', '--json');
  const synthetic = source => typeof source === 'string' && source.startsWith('SYNTHETIC');
  if (!examples.length || !examples.every(row => row.mode === 'synthetic' && row.symbol.startsWith('DEMO_') &&
      row.sources.length && row.sources.every(synthetic) && synthetic(row.stock.price_source) &&
      (!row.market.source || synthetic(row.market.source)) && (!row.level || synthetic(row.level.source)) &&
      (!row.later.indicators || synthetic(row.later.source)) &&
      (!row.news.lead || (!row.news.lead.url && row.news.lead.source_label.startsWith('Synthetic'))) &&
      row.news.checks.every(check => check.source_label.startsWith('Synthetic')))) {
    throw Error('Only bundled fictional assessments may be displayed.');
  }
  return { component: 'CombinedAssessment', props: { examples }, directory: 'combined-assessment',
    title: 'Combined opening assessment · Synthetic exercise' };
}

if (process.argv.length > 2 && !['--earnings', '--news', '--combined'].includes(process.argv[2])) {
  throw Error('Usage: node frontend/build-behaviour.mjs [--combined | --news | --earnings [--as-of TIMESTAMP]]');
}
const { component, directory, title, props } = process.argv[2] === '--earnings' ? historical()
  : process.argv[2] === '--news' ? news() : process.argv[2] === '--combined' ? combined() : exercise();
const result = await build({
  stdin: {
    contents: `
      import {createRoot} from 'react-dom/client';
      import View from './src/components/${component}';
      createRoot(document.getElementById('root')).render(<View {...${JSON.stringify(props)}} />);
    `,
    loader: 'tsx', resolveDir: frontend,
  },
  bundle: true, write: false, minify: true, jsx: 'automatic', loader: { '.css': 'local-css' },
  outfile: 'behaviour.js', target: 'es2022', define: { 'process.env.NODE_ENV': '"production"' },
});
const asset = ext => result.outputFiles.find(file => file.path.endsWith(ext)).text;
const html = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>${title} · Trade Research Desk</title>
<style>body{margin:0;background:#0b121b}${asset('.css')}</style>
</head>
<body><div id="root"></div><script>${asset('.js')}</script></body>
</html>`;
const output = resolve(root, 'artifacts/desk', directory);
mkdirSync(output, { recursive: true });
writeFileSync(resolve(output, 'index.html'), html, { mode: 0o600 });
console.log(`Built ${title} in ${output}/index.html`);
