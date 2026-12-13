const fs = require('fs');
const path = require('path');
const assert = require('node:assert/strict');
const standalone = require('./model.js');
const html = fs.readFileSync(path.join(__dirname, 'index.html'), 'utf8');
const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)];
const browser = {};
new Function('window', scripts[0][1])(browser);
const cases = require('./js_reference_cases.json');
function comparable(result) {
  if (typeof result?.time?.ngd !== 'function') return result;
  const {ngd, ...time} = result.time;
  return {...result, time: {...time, ngd: [0, 1, 12, 60, 120].map(months => ngd(months))}};
}
for (const [index, {c}] of cases.entries()) {
  assert.deepStrictEqual(comparable(browser.ODC.evaluate(c)), comparable(standalone.evaluate(c)), 'Case ' + index);
}
console.log('Exact browser/standalone agreement:', cases.length, 'cases');
