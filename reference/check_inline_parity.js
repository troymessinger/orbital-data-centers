const fs = require('fs');
const path = require('path');
const assert = require('node:assert/strict');
const standalone = require('./model.js');
const html = fs.readFileSync(path.join(__dirname, 'index.html'), 'utf8');
const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)];
const browser = {};
new Function('window', scripts[0][1])(browser);
const cases = require('./js_reference_cases.json');
for (const {c} of cases) {
  assert.deepStrictEqual(browser.ODC.evaluate(c), standalone.evaluate(c));
}
console.log('Exact browser/standalone agreement:', cases.length, 'cases');
