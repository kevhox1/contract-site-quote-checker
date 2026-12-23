(() => {
const $ = id => document.getElementById(id);
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const usd0 = x => '$' + Math.round(x).toLocaleString('en-US');
const atStake = r => r.questions.reduce((a, x) => a + (x.amount || 0), 0);
const usd2 = x => '$' + Number(x).toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2});
const dt = s => s ? new Date(s + 'T12:00:00').toLocaleDateString('en-US', {month: 'short', day: 'numeric', year: 'numeric'}) : '';
const pct1 = (a, b) => b ? (Math.round(1000 * a / b) / 10) : 0;
const S = {set: null, data: null, index: [], filter: null, sel: null, cur: null, view: null};
const DOC = f => { const p = String(f || '').replace(/\.pdf$/, '').split('_'); return p[1] === 'Amendment' ? `${p[0]} Amendment ${p[2]}` : p[0]; };
const pdf = (folder, file, page) => ['data', S.set, folder, file].map(encodeURIComponent).join('/') + (page ? '#page=' + encodeURIComponent(page) : '');
const plural = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;

function clause(c) {
  if (!c) return '';
  return `<blockquote class="clause">“${esc(c.quote)}”<cite>${esc(DOC(c.file))}${c.section ? ', ' + esc(c.section) : ''} · <a href="${pdf('docs', c.file, c.page)}" target="_blank" rel="noopener">open PDF</a></cite></blockquote>`;
}
function lineSaving(q, line) { return q.findings.filter(f => f.line === line).reduce((a, f) => a + f.saving, 0); }
function chipFor(v, q) {
  if (v.status === 'challenge') return `<span class="chip bad" title="Challenge this amount">−${usd2(lineSaving(q, v.line))}</span>`;
  if (v.status === 'question') { const a = q.questions.filter(x => x.line === v.line).reduce((s, x) => s + (x.amount || 0), 0); return `<span class="chip ask">Ask${a ? ' · ' + usd2(a) : ''}</span>`; }
  return '<span class="chip ok">OK</span>';
}
function statusChips(r) {
  const a = [];
  if (r.findings.length) a.push(`<span class="chip bad">Revise ${plural(r.findings.length, 'line')}</span>`);
  if (r.questions.length) a.push(`<span class="chip ask">${plural(r.questions.length, 'question')}</span>`);
  if (!a.length) a.push('<span class="chip ok">Approve as written</span>');
  if ((r.conditions || []).length) a.push('<span class="chip mute">1 condition</span>');
  return a.join(' ');
}
const SAY = {
  pv_commercial: (f, r) => `The site charged ${usd2(f.saving)} for process validation support on ${r.lot}, a commercial lot.`,
  dis_over: (f, r) => `The site quoted dissolution Stages 1 to 3 up front on ${r.lot}. Routine testing is Stage 1 only.`,
  cu_not_required: (f, r) => `The site quoted HPLC content uniformity on ${r.lot}. Weight variation covers this lot under the protocol.`,
  micro_not_due: (f, r) => `The site quoted a microbial test on ${r.lot} that is not due under the skip-lot program.`,
  site_error_retest: (f, r) => `The site charged ${usd2(f.saving)} for a retest after an investigation its own lab caused.`,
  early_increase: (f, r) => `The site used the new conversion price on ${r.lot}, which starts before the increase takes effect.`,
  above_rate: (f, r) => `A line on ${r.lot} is priced above Schedule A.`,
  handling_over: (f, r) => `The materials handling fee on ${r.lot} is more than the agreed 5%.`,
  duplicate: (f, r) => `A test on ${r.lot} is charged twice.`,
  qty_over: (f, r) => `A per-lot item on ${r.lot} is charged more than once.`,
  math_error: (f, r) => `A line on ${r.lot} does not add up: the amount is more than quantity × price.`,
  expedite_unrequested: (f, r) => `The site charged an expedite fee on ${r.lot} with no written request on file.`,
  expedite_over: (f, r) => `The expedite fee on ${r.lot} is more than 25% of release testing.`
};
const say = (f, r) => (SAY[f.type] || ((f, r) => `${f.label} on ${r.lot}.`))(f, r);
function startQuote() {
  const R = S.data.results;
  return [...R].sort((a, b) => (b.findings.length - a.findings.length) || (b.saving - a.saving))[0] || R[0];
}

// ---------- overview ----------
function renderOverview() {
  const D = S.data, T = D.totals, R = D.results;
  const clean = R.filter(r => !r.findings.length && !r.questions.length).length;
  const nLines = R.reduce((a, r) => a + r.lines.length, 0);
  const withF = R.filter(r => r.findings.length).length, flagged = R.length - clean;
  const respond = R.map(r => r.respond_by).filter(Boolean).sort()[0];
  const starts = R.map(r => r.planned_start).sort();
  $('o-kicker').textContent = `${D.site.name} · quote package for lots starting ${dt(starts[0])} to ${dt(starts[starts.length - 1])}`;
  const stake = R.reduce((a, r) => a + atStake(r), 0);
  $('o-title').innerHTML = `Found <span class="bad nw">${usd2(T.challenge)}</span> to correct before the POs go out`;
  $('o-sub').textContent = `The site sent ${T.quotes} quotes worth ${usd2(T.quoted)}, one per planned lot, and every line was checked against the supply agreement, Schedule A and the testing protocols. ${clean} quotes can be approved as written. ${flagged} need a change first: ${withF} ${withF === 1 ? 'has' : 'have'} lines to correct${flagged > withF ? ` and ${flagged - withF} ${flagged - withF === 1 ? 'has' : 'have'} only a question` : ''} (${plural(T.questions, 'question')} in all${stake ? `, with ${usd2(stake)} more under question` : ''}). Each correction cites the clause, lot record or quote line behind it.`;
  const sq = startQuote();
  $('o-cta').innerHTML = `<a class="btn primary" href="#quote/${encodeURIComponent(sq.quote_no)}">See a quote, line by line</a> <a class="btn" href="#note">Read the letter to the site</a>`;
  $('o-stats').innerHTML = [
    ['Quotes in the package', T.quotes], ['Quotes to approve as written', clean], ['Quotes needing a Rev 1 or an answer', flagged],
    ['Lines to correct', `${T.findings} of ${nLines}`], ['Questions for the site', T.questions], ['Halden review deadline', respond ? dt(respond) : '–']
  ].map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('');
  const big = R.flatMap(r => r.findings.map(f => ({r, f}))).sort((a, b) => b.f.saving - a.f.saving)[0];
  const ex = $('o-example');
  if (big) {
    const c = big.f.cites[0];
    ex.hidden = false; ex.href = `#quote/${encodeURIComponent(big.r.quote_no)}`;
    const ln = big.r.lines.find(v => v.line === big.f.line) || {};
    const says = c ? (/^TP-/.test(c.file) ? 'The testing protocol says' : /^PV/.test(c.file) ? 'The validation document says' : /Amendment/.test(c.file) ? 'The amendment says' : 'The agreement says') : '';
    ex.innerHTML = `<span class="kicker">Example: the biggest correction</span><span class="exl">${esc(say(big.f, big.r))}</span>` +
      `<span class="exgrid"><span><small>The quote says</small>${esc(big.r.quote_no)}, line ${esc(big.f.line)}: ${esc(ln.description || big.f.label)} <b class="nw">${usd2(ln.amount ?? big.f.saving)}</b></span>` +
      (c ? `<span><small>${says}</small>“${esc(c.quote)}” <cite>${esc(DOC(c.file))}${c.section ? ', ' + esc(c.section) : ''}</cite></span>` : '') +
      `</span><span class="exgo">Ask for a Rev 1: <b class="bad nw">−${usd2(big.f.saving)}</b> · open this quote →</span>`;
  } else ex.hidden = true;
  $('o-explain').innerHTML = `
    <div><h3>The job</h3><p>Before each lot the contract site sends a quote: conversion, packaging, materials, release testing and other charges. The site manager checks every line against the supply agreement and the testing protocol, then approves it or asks for a revised quote before the PO goes out.</p></div>
    <div><h3>What it checks</h3><p>Prices against Schedule A and the amendment's effective date. Each test against the protocol and the lot's status: validation lot, lots since a process change, the skip-lot count. Retests against the deviation's root cause, expedites against written requests, and every line's math.</p></div>
    <div><h3>What you get</h3><p>A status on every line with the clause behind it, talking points for each quote, questions where the documents are silent, and one letter to the site listing every line to correct.</p></div>`;
  const by = {};
  R.forEach(r => r.findings.forEach(f => { (by[f.type] = by[f.type] || {label: f.label, n: 0, s: 0}); by[f.type].n++; by[f.type].s += f.saving; }));
  const rows = Object.entries(by).sort((a, b) => b[1].s - a[1].s);
  const max = rows.length ? rows[0][1].s : 1;
  $('o-bars').innerHTML = rows.length ? '<div class="bars">' + rows.map(([k, v]) =>
    `<button type="button" class="brow" data-t="${esc(k)}" aria-pressed="${S.filter === k}"><span class="lab">${esc(v.label)}<small>${plural(v.n, 'line')}</small></span><span class="track"><i style="width:${Math.max(2, 100 * v.s / max)}%"></i></span><span class="num">${usd2(v.s)}</span></button>`).join('') + '</div>'
    : '<p class="note">Nothing to challenge on these quotes.</p>';
  const sm = D.pack.summary;
  $('o-memo').innerHTML = Array.isArray(sm) ? sm.map(s => `<li>${esc(s)}</li>`).join('') : sm ? `<li>${esc(sm)}</li>` : '<li class="note">The summary failed its fact check, so it is not shown.</li>';
  $('o-patterns').innerHTML = (D.pack.patterns || []).map(p => typeof p === 'string' ? `<li>${esc(p)}</li>` : `<li>${esc(p.text)} <span class="note">${plural(p.finding_ids.length, 'item')}</span></li>`).join('') || '<li class="note">None shown.</li>';
  const days = D.rules.review_days;
  $('o-quotes-note').textContent = `Each quote is Rev 0. ${days ? `Halden approves it or asks for a revised quote within ${days.value} days of the quote date, and` : 'Halden'} issues the PO only for an approved quote.`;
  renderQuoteTable();
}
function renderQuoteTable() {
  const R = S.data.results;
  const show = S.filter ? R.filter(r => r.findings.some(f => f.type === S.filter)) : R;
  const lab = S.filter ? (R.flatMap(r => r.findings).find(f => f.type === S.filter) || {}).label : '';
  $('o-quotes-h').innerHTML = S.filter ? `Quotes with “${esc(lab)}” <a href="#overview" class="clear" id="o-clear">Show all</a>` : 'Every quote';
  $('o-quotes').innerHTML = `<thead><tr><th>Quote</th><th>Lot</th><th>Planned start</th><th class="num">Quoted</th><th class="num">To correct</th><th>Status</th></tr></thead><tbody>` +
    show.map(r => `<tr class="go" data-q="${esc(r.quote_no)}"><td data-l="Quote"><a href="#quote/${encodeURIComponent(r.quote_no)}">${esc(r.quote_no)}</a></td><td data-l="Lot">${esc(r.lot)}${r.plan && r.plan.batch_type !== 'commercial' ? '<span class="note"> · validation</span>' : ''}</td><td data-l="Planned start">${dt(r.planned_start)}</td><td class="num" data-l="Quoted">${usd2(r.total)}</td><td class="num" data-l="To correct">${r.saving ? '−' + usd2(r.saving) : '–'}</td><td data-l="Status">${statusChips(r)}</td></tr>`).join('') + '</tbody>';
}

// ---------- one quote ----------
function renderQuote(no) {
  const R = S.data.results, i = R.findIndex(r => r.quote_no === no);
  if (i < 0) { location.replace('#quotes'); return; }
  const q = R[i], D = S.data, prod = D.rules.products[q.product_code] || {}, fx = q.facts || {};
  $('q-pos').textContent = `· ${i + 1} of ${R.length}`;
  $('q-title').textContent = `${q.quote_no} · ${q.lot}`;
  $('q-sub').innerHTML = `${esc(prod.product_name || q.product_code)}. Quoted ${usd2(q.total)}` + (q.saving ? `; ask for a revised quote: <b class="bad nw">−${usd2(q.saving)}</b>, for a total of <b class="nw">${usd2(q.total - q.saving)}</b>` + (q.questions.length ? `${atStake(q) ? ' or less' : ''}, and get an answer to ${plural(q.questions.length, 'question')}${atStake(q) ? ` (${usd2(atStake(q))} at stake)` : ''} first.` : '.') : (q.questions.length ? `. Nothing to correct; get an answer to ${plural(q.questions.length, 'question')}${atStake(q) ? ` (${usd2(atStake(q))} at stake)` : ''} before approving.` : '. Every line matches the agreement and the protocol: approve as written.'));
  $('q-prev').href = '#quote/' + encodeURIComponent(R[(i - 1 + R.length) % R.length].quote_no);
  $('q-next').href = '#quote/' + encodeURIComponent(R[(i + 1) % R.length].quote_no);
  $('q-pdf').href = pdf('quotes', q.file, 1);
  const facts = [
    ['Lot type', ((q.plan || {}).batch_type || '') + ((q.plan || {}).notes ? `, ${q.plan.notes}` : '')], ['Planned start', dt(q.planned_start)], ["Quote", `${/^rev/i.test(String(q.revision || "")) ? q.revision : "Rev " + (q.revision ?? 0)}, ${dt(q.quote_date)}`], ['Halden review deadline', dt(q.respond_by)],
    ['Halden PO', /approv/i.test(q.halden_po || '') ? 'on approval of this quote' : q.halden_po], ['Testing protocol', prod.protocol],
    ['Micro test', microFact(fx, prod)],
    ['Last change control', fx.change ? `${fx.change}, ${/^yes/i.test(fx.change_validation || '') ? 'revalidation: ' + String(fx.change_validation).split(':').pop().trim() : 'no revalidation required'}` + (fx.batch_type === 'commercial' && fx.since_change != null ? `; this is the ${ord(fx.since_change)} commercial lot after it` : '') : 'none on record']
  ];
  $('q-facts').innerHTML = facts.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('');
  let sect = null, body = '';
  q.lines.forEach(v => {
    if (v.section !== sect) { sect = v.section; body += `<tr class="sect"><td colspan="7">${esc(sect)}</td></tr>`; }
    const f = q.findings.filter(x => x.line === v.line);
    const why = f.length ? f.map(x => x.label).join('; ') : v.status === 'question' ? 'Needs an answer from the site' : '';
    const struck = v.status === 'challenge' && lineSaving(q, v.line) >= v.amount - .005;
    body += `<tr class="go${S.sel === v.line ? ' sel' : ''}" data-line="${esc(v.line)}" tabindex="0" role="button" aria-label="Line ${esc(v.line)}, ${esc(v.description)}"${S.sel === v.line ? ' aria-current="true"' : ''}><td data-l="#">${esc(v.line)}</td><td class="mono" data-l="Code">${esc(v.code || '–')}</td><td data-l="Line">${esc(v.description)}${why ? `<span class="why">${esc(why)}</span>` : ''}</td><td class="num" data-l="Qty">${esc(Number(v.qty).toLocaleString('en-US'))}</td><td class="num" data-l="Unit">${usd2(v.unit_price)}</td><td class="num" data-l="Amount"><span class="${struck ? 'strike' : ''}">${usd2(v.amount)}</span><span class="qxu">${esc(Number(v.qty).toLocaleString('en-US'))} × ${usd2(v.unit_price)}</span></td><td data-l="Status">${chipFor(v, q)}</td></tr>`;
  });
  const cond = (q.conditions || []).map(c => `<p class="cond"><span class="chip ask">Condition</span> ${esc(c)}</p>`).join('');
  $('q-fix').innerHTML = q.findings.length || q.questions.length ? `<h2>To raise on this quote</h2>${cond}<ul>` +
    q.findings.map(f => `<li><button type="button" class="fixb" data-line="${esc(f.line)}"><span>Line ${esc(f.line)}: ${esc(f.label)}</span><b class="bad nw">−${usd2(f.saving)}</b></button></li>`).join('') +
    q.questions.map(x => x.line ? `<li><button type="button" class="fixb" data-line="${esc(x.line)}"><span>Line ${esc(x.line)}: ${esc(x.label)}</span><span class="chip ask">Ask${x.amount ? ' · ' + usd2(x.amount) : ''}</span></button></li>` : `<li><span class="fixb"><span>Whole quote: ${esc(x.label)}</span><span class="chip ask">Ask</span></span></li>`).join('') + '</ul>'
    : '<p class="okline"><span class="chip ok">Approve as written</span> Every line matches the agreement and the protocol.</p>' + cond;
  $('q-lines').innerHTML = `<thead><tr><th>#</th><th>Code</th><th>Line</th><th class="num">Qty</th><th class="num">Unit</th><th class="num">Amount</th><th>Status</th></tr></thead><tbody>${body}<tr class="tot"><td></td><td></td><td><b>Total</b></td><td></td><td></td><td class="num"><b>${usd2(q.total)}</b></td><td></td></tr></tbody>`;
  $('q-questions').innerHTML = q.questions.length ? `<ul class="qs">${q.questions.map(x => `<li><b>${esc(x.label)}${x.line ? ', line ' + esc(x.line) : ''}.</b> ${esc(x.text)}</li>`).join('')}</ul>` : '<p class="note">None. The documents answer every line on this quote.</p>';
  if (S.sel == null || !q.lines.some(v => v.line === S.sel)) { const top = [...q.findings].sort((a, b) => b.saving - a.saving)[0]; S.sel = top ? top.line : (q.lines.find(v => v.status !== 'ok') || q.lines[0]).line; }
  [...$('q-lines').querySelectorAll('tr[data-line]')].forEach(tr => { const on = +tr.dataset.line === S.sel; tr.classList.toggle('sel', on); if (on) tr.setAttribute('aria-current', 'true'); else tr.removeAttribute('aria-current'); });
  renderPanel(q);
  const pts = (D.pack.points || {})[q.quote_no];
  const failed = (D.pack.rejected || []).some(x => x.part === q.quote_no);
  $('q-points').innerHTML = pts ? pts.map(p => `<li>${esc(p.text)}</li>`).join('')
    : (q.findings.length || q.questions.length) ? `<li class="note">${failed ? 'The draft failed its fact check, so it is not shown. Write these by hand from the lines above.' : 'No draft for this quote.'}</li>`
    : '<li class="note">Nothing to raise. Approve the quote as written and issue the PO.</li>';
}
function ord(n) { const s = ['th', 'st', 'nd', 'rd'], v = n % 100; return n + (s[(v - 20) % 10] || s[v] || s[0]); }
function microFact(fx, prod) {
  if (fx.batch_type !== 'commercial') return 'due (validation lot)';
  if (fx.first_after_change && prod.micro_after_change) return 'due (first commercial lot after a change)';
  const n = prod.micro_every_nth ? prod.micro_every_nth.value : null;
  const last = fx.last_micro_lot ? `, last tested ${fx.last_micro_lot}` : '';
  return n && fx.since_micro >= n ? `lot ${fx.since_micro} of ${n}, due${last ? ' (' + last.slice(2) + ')' : ''}` : `lot ${fx.since_micro} of ${n || '?'}, not due${last ? ' (' + last.slice(2) + ')' : ''}`;
}
function renderPanel(q) {
  const D = S.data, v = q.lines.find(x => x.line === S.sel), prod = D.rules.products[q.product_code] || {}, fx = q.facts || {};
  if (!v) { $('q-panel').innerHTML = ''; return; }
  const fs = q.findings.filter(f => f.line === v.line), qs = q.questions.filter(x => x.line === v.line);
  let h = `<p class="kicker">Line ${esc(v.line)} · <span class="mono">${esc(v.code || 'no code')}</span></p><h2>${esc(v.description)}</h2>`;
  const rec = code => {
    if (code === 'T-MIC' && fx.batch_type === 'commercial') return `<h3>Lot record</h3><dl class="kv"><dt>Commercial lots since the last micro test</dt><dd class="hit">${esc(fx.since_micro)}</dd><dt>Last tested lot</dt><dd>${esc(fx.last_micro_lot || 'none since transfer')}</dd><dt>First lot after a process change</dt><dd${fx.first_after_change ? ' class="hit"' : ''}>${fx.first_after_change ? 'yes, ' + esc(fx.change) : 'no'}</dd></dl><p class="note">From the release history. Released lots use the recorded result; planned lots assume each test runs when it is due.</p>`;
    if (code === 'T-CU' && fx.batch_type === 'commercial') { const c = (D.changes || []).find(x => x.change_id === fx.change); return `<h3>Lot record</h3><dl class="kv"><dt>Last approved process change</dt><dd>${esc(fx.change || 'none')}${c ? ', ' + esc(c.description.toLowerCase()) : ''}</dd><dt>First affected lot</dt><dd>${esc(fx.change_lot || 'n/a')}</dd><dt>This lot's position after it</dt><dd class="hit">${esc(fx.since_change ?? 'n/a')}</dd></dl>`; }
    if (code === 'S-PVX') return `<h3>Lot record</h3><dl class="kv"><dt>Lot type in the batch plan</dt><dd class="hit">${esc((q.plan || {}).batch_type)}</dd>${fx.change ? `<dt>Last change control</dt><dd>${esc(fx.change)}: ${/^no/i.test(fx.change_validation || '') ? 'no revalidation (' + esc(String(fx.change_validation).split(':').pop().trim()) + ')' : esc(fx.change_validation || 'not stated')}</dd>` : ''}</dl>`;
    if (code === 'S-RET') { const m = /DEV-\d+/.exec(v.description), dv = m && (D.deviations || []).find(x => x.deviation_id === m[0]); return dv ? `<h3>Deviation log</h3><dl class="kv"><dt>${esc(dv.deviation_id)}</dt><dd>${esc(dv.description)}</dd><dt>Root cause</dt><dd>${esc(dv.root_cause)}</dd><dt>Assigned to</dt><dd class="hit">${esc(dv.root_cause_party)}</dd></dl>` : ''; }
    return '';
  };
  if (fs.length) {
    fs.forEach(f => {
      h += `<p class="big">−${usd2(f.saving)}</p><p><b>${esc(f.label)}.</b> ${esc(f.why)}</p>`;
      if (f.cites.length) h += '<h3>Source</h3>' + f.cites.map(clause).join('');
      h += rec(f.code);
      if (f.type === 'expedite_unrequested') h += `<h3>Expedite request log</h3><p class="note">No written request for ${esc(q.lot)}. ${plural((D.requests || []).length, 'request')} on file, none for this lot.</p>`;
      if (f.type === 'math_error') h += `<h3>Math</h3><p class="mono">${esc(v.qty)} × ${usd2(v.unit_price)} = ${usd2(v.qty * v.unit_price)}</p>`;
    });
  } else if (qs.length) {
    h += `<p class="big ask">Ask the site</p>` + qs.map(x => `<p>${esc(x.text)}</p>` + (x.cites || []).map(clause).join('')).join('');
  } else {
    h += `<p class="big ok">OK</p><p>${esc(v.notes.map(s => s.charAt(0).toUpperCase() + s.slice(1)).join('. '))}.</p>`;
    const rk = {'T-CU': 'cu_rule', 'T-MIC': fx.first_after_change && prod.micro_after_change ? 'micro_rule' : 'micro_every_nth', 'T-DIS': 'dissolution_rule', 'S-PVX': 'pv_rule'}[v.code] || ((prod.every_lot_codes || []).includes(v.code) ? 'release_rule' : null);
    if (rk && prod[rk]) h += '<h3>Rule</h3>' + clause(prod[rk]);
    if (v.code === 'S-RET') h += '<h3>Rule</h3>' + clause(D.rules.retest_rule);
    h += rec(v.code);
    if (v.code === 'MAT-H' || v.code === 'MAT') h += '<h3>Rule</h3>' + clause(D.rules.materials_rule);
    const rate = D.rules.rate_card[v.code];
    if (rate) { const ch = D.rules.price_changes.filter(c => c.code === v.code && c.effective <= q.planned_start).pop(); h += '<h3>Price</h3>' + clause(ch ? ch.cite : rate.price); }
    if (v.code === 'F-EXP') { const r = (D.requests || []).find(x => x.lot === q.lot); if (r) h += `<h3>Written request</h3><p>${esc(r.request_id)} on ${dt(r.date)} by ${esc(r.requested_by)} (${esc(r.method)}), reason: ${esc(r.reason)}.</p>` + clause(D.rules.expedite_rule); }
  }
  $('q-panel').innerHTML = h;
}

// ---------- note ----------
function noteTotal(n) { return n.table.filter(r => r.amount != null).reduce((a, r) => a + r.amount, 0); }
function noteText() {
  const n = S.data.pack.note;
  if (!n) return '';
  const rows = n.table.map(r => `${r.quote_no}  ${r.lot}  ${r.line ? 'line ' + r.line : 'all lines'}  ${r.issue}  ${r.amount != null ? usd2(r.amount) : 'question' + (r.at_stake ? ' (' + usd2(r.at_stake) + ')' : '')}  Rev 1 by ${dt(r.rev1_by)}  (${r.source})`);
  const st = n.table.reduce((a, r) => a + (r.at_stake || 0), 0);
  return `To: ${n.to}\nSubject: ${n.subject}\n\n${n.opening}\n\n${rows.join('\n')}\nTotal to correct: ${usd2(noteTotal(n))}${st ? `; under question: ${usd2(st)}` : ''}\n\n${approvedLine(n)}\n\n${n.asks}`;
}
function approvedLine(n) {
  if (!(n.approved || []).length) return '';
  const c = S.data.results.filter(r => n.approved.includes(r.quote_no) && (r.conditions || []).length);
  return `Approved as written, POs to follow: ${n.approved.join(', ')}.` + c.map(r => ` The PO for ${r.quote_no} (${r.lot}) follows once the validation report is approved.`).join('');
}
function renderNote() {
  const n = S.data.pack.note;
  if (!n) { $('n-body').innerHTML = '<p class="note">The note failed its fact check, so it is not shown.</p>'; $('n-copy').hidden = true; return; }
  $('n-copy').hidden = false;
  const tidy = s => String(s || '').replace(/^((?:Hi|Dear|Hello) [^,\n]{1,40},)\s*/, '$1\n').replace(/\s*((?:Best|Kind) regards,|Regards,|Thank you,)\s*/g, '\n$1\n');
  const para = s => esc(tidy(s)).split(/\n+/).map(x => `<p>${x}</p>`).join('');
  $('n-body').innerHTML = `<dl class="hdrs"><dt>To</dt><dd>${esc(n.to)}, ${esc(S.data.site.am_title)}, ${esc(S.data.site.name)}</dd><dt>Subject</dt><dd>${esc(n.subject)}</dd></dl>${para(n.opening)}
    <div class="scroll"><table class="tbl stack"><thead><tr><th>Quote</th><th>Lot</th><th>Line</th><th>Issue</th><th>Source</th><th>Rev 1 by</th><th class="num">Amount</th></tr></thead><tbody>` +
    n.table.map(r => `<tr><td data-l="Quote"><a href="#quote/${encodeURIComponent(r.quote_no)}">${esc(r.quote_no)}</a></td><td data-l="Lot">${esc(r.lot)}</td><td data-l="Line">${r.line ? esc(r.line) : 'all'}</td><td data-l="Issue">${esc(r.issue)}</td><td data-l="Source">${esc(r.source)}</td><td data-l="Rev 1 by" class="nw">${r.rev1_by ? dt(r.rev1_by) : '–'}</td><td class="num" data-l="Amount">${r.amount != null ? usd2(r.amount) : `<span class="chip ask">Question${r.at_stake ? ' · ' + usd2(r.at_stake) : ''}</span>`}</td></tr>`).join('') +
    `<tr class="tot"><td colspan="6"><b>Total to correct</b>${(() => { const st = n.table.reduce((a, r) => a + (r.at_stake || 0), 0); return st ? ` <span class="note">plus ${usd2(st)} under question</span>` : ''; })()}</td><td class="num"><b>${usd2(noteTotal(n))}</b></td></tr></tbody></table></div><p class="appr">${esc(approvedLine(n))}</p>${para(n.asks)}`;
}

// ---------- rules ----------
function renderRules() {
  const R = S.data.rules;
  const rule = (t, c) => `<div class="rule"><b>${esc(t)}</b>${c ? clause(c) : '<p class="note">Not verified, so not used.</p>'}</div>`;
  const v = x => x ? x.value : '?';
  let h = '<div class="rgrid"><article class="card"><h2>Agreement and Schedule A</h2><p class="note">From the signed supply agreement and Amendment 1.</p><div class="scroll"><table class="tbl"><thead><tr><th>Code</th><th>Item</th><th class="num">Price</th></tr></thead><tbody>' +
    Object.entries(R.rate_card).map(([c, x]) => `<tr><td class="mono">${esc(c)}</td><td>${esc(x.name)} <span class="note">${esc(x.unit)}</span></td><td class="num">${usd2(x.price.value)}</td></tr>`).join('') + '</tbody></table></div>';
  R.price_changes.forEach(c => { h += rule(`${c.code} changes to ${usd2(c.price.value)} for lots starting on or after ${dt(c.effective)}`, c.cite); });
  h += rule(`Prices are fixed through ${dt(R.price_fixed_through)}`, R.price_term) + rule('The price on the lot\'s start date applies', R.price_date_rule) +
    rule(`Materials at cost plus ${v(R.handling_pct)}% handling`, R.materials_rule) + rule(`Expedite: ${v(R.expedite_pct)}% of release testing, only with a written request`, R.expedite_rule) +
    rule('Retests: free when the Site caused them', R.retest_rule) + rule(`Approve or ask for a revised quote within ${v(R.review_days)} days; POs only for approved quotes`, R.review_rule) +
    rule('The testing protocol governs what testing is required', R.precedence_rule) + '</article>';
  Object.values(R.products).forEach(p => {
    h += `<article class="card"><h2>${esc(p.product_name)}</h2><p class="note">Testing protocol ${esc(p.protocol)}. Every lot: ${esc((p.every_lot_codes || []).join(', '))}.</p>` +
      rule('Release tests on every lot', p.release_rule) + rule('Dissolution: Stage 1 only, unless it fails', p.dissolution_rule) +
      rule(p.cu_every_lot ? 'Content uniformity: every lot (dose below 25 mg)' : `Content uniformity: validation lots and the first ${v(p.cu_first_n_after_change)} commercial lots after a change`, p.cu_rule) +
      rule(`Microbial limits: validation lots, ${p.micro_after_change ? 'the first lot after a change, ' : ''}and every ${v(p.micro_every_nth)}th commercial lot`, p.micro_rule) +
      rule('Process validation support: designated lots only', p.pv_rule) + rule('No other tests without a written revision', p.other_tests_rule) + '</article>';
  });
  h += '</div>';
  if (R.dropped.length) h += `<p class="note">Thrown away because the quote was not found as written: ${esc(R.dropped.join('; '))}</p>`;
  $('r-body').innerHTML = h;
}

// ---------- method ----------
function renderMethod() {
  $('m-flow').innerHTML = [
    ['Model', 'Read the rules', 'The agreement, Schedule A, the amendment, each testing protocol and the validation summary become rules, each with a word-for-word quote.'],
    ['Code', 'Check the rules', 'Every quote must be found on its page with its number inside it. Anything not found is thrown away and never used.'],
    ['Model + code', 'Read each quote', 'The model reads every line. Code matches each line to the printed row before it is used.'],
    ['Code', 'Work out each lot, check every line', 'Release history, change controls, the deviation log and the expedite log decide what each lot needs. Code does every dollar of math.'],
    ['Model + code', 'Draft the letter', 'A summary, likely causes, talking points and one letter to the site. Code rejects any amount, document, section, lot, line or count that is not in the findings.']
  ].map(([w, t, p]) => `<li><span class="who">${esc(w)}</span><b>${esc(t)}</b><p>${esc(p)}</p></li>`).join('');
  $('m-res').innerHTML = '<thead><tr><th>Sample</th><th>Role</th><th class="num">Overcharges caught</th><th class="num">Exact $</th><th class="num">Allowed, wrongly flagged</th><th class="num">Other wrong</th><th class="num">Questions</th><th class="num">Extra questions</th><th class="num">Time</th><th class="num">Cost</th></tr></thead><tbody>' +
    S.index.map(x => { const s = x.score; return `<tr><td data-l="Site">${esc(x.site)}</td><td data-l="Role">${esc(x.role)}</td><td class="num" data-l="Caught">${s.caught} of ${s.issues}</td><td class="num" data-l="Exact to the cent">${s.exact_dollars} of ${s.issues}</td><td class="num" data-l="Allowed charges wrongly flagged">${s.decoys_flagged.length} of ${s.decoys}</td><td class="num" data-l="Other wrong findings">${s.false_positives.length}</td><td class="num" data-l="Questions found">${s.questions_found} of ${s.questions}</td><td class="num" data-l="Unneeded questions">${s.extra_questions.length}</td><td class="num" data-l="Run time">${Math.round(x.seconds)} s</td><td class="num" data-l="Cost">${usd2(x.cost_usd)}</td></tr>`; }).join('') + '</tbody>';
  const blind = S.index.find(x => x.set === 'blind');
  const k = S.data.key_summary;
  $('m-notes').innerHTML = `<div class="mnotes">
    <article class="card"><h2>How it was tested</h2><ul>
      <li>Each data set has ${k.quotes} quotes with ${k.issues} planted overcharges across ${k.types || 11} types, ${k.decoys} allowed charges that look wrong, and ${k.questions} open questions. The answer key is never shown to the model.</li>
      <li>The allowed charges: HPLC content uniformity in the first 3 lots after a change and on every lot of a low-dose product, micro on the 10th lot and on the first lot after a change, a requested expedite, the amended conversion price after its effective date, a retest whose root cause is Halden's, and validation support on the 3 lots of a validation protocol.</li>
      <li>The Brightwater set was built alongside the tool. ${blind ? 'The Northfield set has a different site, products, prices (7% higher), clause wording and placement of issues, and was run once after the tool was final, with no changes after.' : 'A blind set with a different site is held out and has not been run yet.'} Both come from the same generator and issue types, so the blind test checks reading and rule-following on unseen documents, not new kinds of error.</li>
      <li>A planted overcharge counts only if the tool finds the same quote, line, type and dollars. An allowed charge counts as wrongly flagged if the tool challenges it or asks about it. Any other finding or question also fails the test.</li>
    </ul></article>
    <article class="card"><h2>Design choices and limits</h2><ul>
      <li>A test the protocol does not list goes to the site as a question, not a challenge: the site may hold a written revision the documents here do not show.</li>
      <li>Materials are a pass-through at supplier cost. The tool checks the handling fee, not the supplier invoices; those are checked when the invoice arrives.</li>
      <li>Every document is synthetic. Real quotes are messier: scanned PDFs, free-text lines, bundled prices.</li>
      <li>It never approves, rejects or sends a quote, and it never contacts the site. A person reviews every line.</li>
    </ul></article></div>`;
}

// ---------- routing ----------
const VIEWS = ['overview', 'quotes', 'note', 'rules', 'method'];
function route() {
  if (!S.data) return;
  const h = location.hash.slice(1) || 'overview';
  const [view, arg] = h.split('/');
  const v = view === 'quote' ? 'quotes' : (VIEWS.includes(view) ? view : 'overview');
  if (view === 'main') return;
  if (view && view !== 'quote' && !VIEWS.includes(view)) { location.replace('#overview'); return; }
  document.querySelectorAll('.view').forEach(s => s.hidden = s.id !== 'v-' + v);
  document.querySelectorAll('#tabs a').forEach(a => { if (a.getAttribute('href') === '#' + v) { a.setAttribute('aria-current', 'page'); a.scrollIntoView({inline: 'nearest', block: 'nearest'}); } else a.removeAttribute('aria-current'); });
  let key = v;
  if (v === 'quotes') {
    const no = arg ? decodeURIComponent(arg) : startQuote().quote_no;
    if (S.cur !== no) { S.sel = null; S.cur = no; }
    key = 'q:' + no;
    renderQuote(no);
  }
  if (S.view !== key) {
    window.scrollTo(0, 0);
    if (S.view != null) { const h1 = document.querySelector(`#v-${v} h1`); if (h1) h1.focus({preventScroll: true}); }
  }
  S.view = key;
}
document.addEventListener('click', e => {
  const b = e.target.closest('.brow');
  if (b) { S.filter = S.filter === b.dataset.t ? null : b.dataset.t; renderOverview(); $('o-quotes-h').scrollIntoView({behavior: 'smooth', block: 'start'}); return; }
  if (e.target.id === 'o-clear') { e.preventDefault(); S.filter = null; renderOverview(); return; }
  const sk = e.target.closest('.skip');
  if (sk) { e.preventDefault(); $('main').focus(); return; }
  const fb = e.target.closest('button.fixb');
  if (fb) { S.sel = +fb.dataset.line; renderQuote(S.cur); const row = $('q-lines').querySelector(`tr[data-line="${S.sel}"]`); if (row) row.focus({preventScroll: true}); $(innerWidth < 1040 ? 'q-panel' : 'q-lines').scrollIntoView({behavior: 'smooth', block: 'start'}); return; }
  const tr = e.target.closest('tr.go');
  if (tr && tr.dataset.q && !e.target.closest('a')) { location.hash = 'quote/' + encodeURIComponent(tr.dataset.q); return; }
  if (tr && tr.dataset.line) {
    S.sel = +tr.dataset.line; renderQuote(S.cur);
    const again = $('q-lines').querySelector(`tr[data-line="${S.sel}"]`);
    if (again) again.focus({preventScroll: true});
    if (innerWidth < 1040) $('q-panel').scrollIntoView({behavior: 'smooth', block: 'start'});
  }
});
document.addEventListener('keydown', e => {
  const tr = e.target.closest && e.target.closest('tr.go');
  if (tr && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); tr.click(); }
});
$('n-copy').addEventListener('click', async () => {
  const t = noteText();
  try { await navigator.clipboard.writeText(t); $('n-copy').textContent = 'Copied'; }
  catch (err) { const r = document.createRange(); r.selectNodeContents($('n-body')); getSelection().removeAllRanges(); getSelection().addRange(r); $('n-copy').textContent = 'Press Ctrl+C or Cmd+C'; }
  setTimeout(() => $('n-copy').textContent = 'Copy as text', 1600);
});
$('set').addEventListener('change', e => load(e.target.value));
window.addEventListener('hashchange', route);

async function load(set) {
  S.set = set; S.filter = null; S.sel = null; S.cur = null; S.view = null;
  $('loading').hidden = false; $('loading').textContent = 'Loading the run…';
  try {
    const r = await fetch(`app/data/${encodeURIComponent(set)}.json`);
    if (!r.ok) throw new Error('HTTP ' + r.status);
    S.data = await r.json();
    $('demo').textContent = `Demo on fictional data. Halden Consumer Health, ${S.data.site.name} and every document here are made up.`;
    for (const [n, f] of [['overview', renderOverview], ['note', renderNote], ['rules', renderRules], ['method', renderMethod]]) {
      try { f(); } catch (err) { $('v-' + n).insertAdjacentHTML('afterbegin', `<p class="note">This view could not be drawn: ${esc(err.message)}</p>`); }
    }
    $('loading').hidden = true;
    const h = location.hash.slice(1);
    if (h.startsWith('quote/') && !S.data.results.some(x => x.quote_no === decodeURIComponent(h.split('/')[1]))) location.replace('#quotes');
    route();
  } catch (err) { $('loading').textContent = 'Could not load the run (' + err.message + '). Reload the page to try again.'; }
}
(async () => {
  try {
    const r = await fetch('app/data/index.json');
    if (!r.ok) throw new Error('HTTP ' + r.status);
    S.index = await r.json();
  } catch (err) { $('loading').textContent = 'Could not load the list of runs (' + err.message + '). Reload the page to try again.'; return; }
  $('set').innerHTML = S.index.map(x => `<option value="${esc(x.set)}">${esc(x.label)}</option>`).join('');
  const pref = (S.index.find(x => x.set === 'blind') || S.index[0] || {}).set;
  if (pref) { $('set').value = pref; load(pref); }
})();
})();
