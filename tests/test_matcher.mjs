// Az oldal (site/index.html) figyelő-szabályának tesztje ugyanazokkal az esetekkel, mint a Python-oldalé.
// Futtatás: node tests/test_matcher.mjs
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
const here = dirname(fileURLToPath(import.meta.url));
const html = readFileSync(join(here, '..', 'site', 'index.html'), 'utf8');
const m = html.match(/\/\*WATCH-CORE\*\/([\s\S]*?)\/\*\/WATCH-CORE\*\//);
if (!m) { console.error('Nincs WATCH-CORE blokk az index.html-ben'); process.exit(1); }
const core = new Function(m[1] + '\nreturn {wMakeRule,wMatch,wParseIssue,wPct};')();
const cases = JSON.parse(readFileSync(join(here, 'watch_cases.json'), 'utf8'));
let fail = 0, ok = 0;
const eq = (a, b) => JSON.stringify(a) === JSON.stringify(b);
for (const c of cases.cases) {
  const r = c.rule, rule = core.wMakeRule(r.term, r.max, r.minpct, r.stores || [], r.excl || []);
  const items = cases.items.map(x => ({ ...x }));
  const got = items.filter(d => core.wMatch(rule, d)).map(d => d.n).sort();
  const exp = [...c.expect].sort();
  if (eq(got, exp)) ok++; else { fail++; console.error(`HIBA [${c.name}]\n  várt: ${exp.join(' ; ')}\n  kapott: ${got.join(' ; ')}`); }
}
for (const c of cases.issues) {
  const got = core.wParseIssue({ title: c.title, body: c.body });
  const exp = c.expect;
  if (eq(got, exp)) ok++; else { fail++; console.error(`HIBA [issue: ${c.title}]\n  várt: ${JSON.stringify(exp)}\n  kapott: ${JSON.stringify(got)}`); }
}
console.log(`${ok} rendben, ${fail} hiba`);
process.exit(fail ? 1 : 0);
