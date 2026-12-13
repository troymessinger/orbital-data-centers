// Read design input array from stdin; emit current onboard-model outputs.
const fs = require('fs');
const model = require('./model.js');
const cases = JSON.parse(fs.readFileSync(0, 'utf8'));
const output = cases.map(c => {
  const r = model.evaluate(c);
  if (r.infeasible) return {c, inf: r.infeasible};
  const o = {};
  for (const k of ['m_wet','A_sa','A_rad','T_hbm','dT_jc','afr_eff','avail','launches',
    'usd_per_kWyr','g_usd_per_kWyr','usd_bus','m_prop','P_array','iters']) o[k] = r[k];
  for (const k of ['npv_s','npv_g','lcoc_s','lcoc_g']) o[k] = r.time[k];
  o.be = r.time.be_delay.kind; o.obj = r.objective; o.nviol = r.viol.length;
  return {c,o};
});
process.stdout.write(JSON.stringify(output, (_, v) => typeof v === 'number' && !Number.isFinite(v) ? String(v) : v));
