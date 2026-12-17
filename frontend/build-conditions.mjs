// Assemble an offline, synthetic-only walkthrough. No server, fetches or live desk imports.
import { execFileSync } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

const frontend = fileURLToPath(new URL('.', import.meta.url));
const root = resolve(frontend, '..');
const examples = JSON.parse(execFileSync(resolve(root, '.venv/bin/python'),
  ['-B', '-m', 'backend.app.condition_study', '--examples'], { cwd: root, encoding: 'utf8' }));
if (!examples.length || !examples.every(item => item.mode === 'synthetic' && item.stocks.length === 2 &&
    item.sources.every(source => source.startsWith('SYNTHETIC')))) {
  throw Error('Only the bundled synthetic opening scenarios may be displayed.');
}
const result = await build({
  stdin: {
    contents: `
      import {createRoot} from 'react-dom/client';
      import ConditionWalkthrough from './src/components/ConditionWalkthrough';
      createRoot(document.getElementById('root')).render(<ConditionWalkthrough cases={${JSON.stringify(examples)}} />);
    `,
    loader: 'tsx', resolveDir: frontend,
  },
  bundle: true, write: false, minify: true, jsx: 'automatic', loader: { '.css': 'local-css' },
  outfile: 'conditions.js', target: 'es2022', define: { 'process.env.NODE_ENV': '"production"' },
});
const asset = ext => result.outputFiles.find(file => file.path.endsWith(ext)).text;
const html = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>Opening conditions · Synthetic exercise · Trade Research Desk</title>
<style>${asset('.css')}</style>
</head>
<body><div id="root"></div><script>${asset('.js')}</script></body>
</html>`;
const output = resolve(root, 'artifacts/desk/opening-conditions');
mkdirSync(output, { recursive: true });
writeFileSync(resolve(output, 'index.html'), html);
console.log(`Built ${examples.length} synthetic scenarios in ${output}/index.html`);
