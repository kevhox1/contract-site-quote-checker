(() => {
const $ = id => document.getElementById(id);
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const usd0 = x => '$' + Math.round(x).toLocaleString('en-US');
const atStake = r => r.questions.reduce((a, x) => a + (x.amount || 0), 0);
const usd2 = x => '$' + Number(x).toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2});
const dt = s => s ? new Date(s + 'T12:00:00').toLocaleDateString('en-US', {month: 'short', day: 'numeric', year: 'numeric'}) : '';
const pct1 = (a, b) => b ? (Math.round(1000 * a / b) / 10) : 0;
const S = {set: null, data: null, index: [], P: null, psort: 'challenge', bprod: null, filter: null, sel: null, cur: null, view: null};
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
  $('o-kicker').innerHTML = `<a href="#portfolio">Portfolio</a> · ${esc(D.site.name)}${D.city ? ', ' + esc(D.city) : ''} · lots starting ${dt(starts[0])} to ${dt(starts[starts.length - 1])}`;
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
  $('m-res').innerHTML = '<thead><tr><th>Site</th><th>Role</th><th class="num">Overcharges caught</th><th class="num">Exact $</th><th class="num">Allowed, wrongly flagged</th><th class="num">Other wrong</th><th class="num">Questions</th><th class="num">Extra questions</th><th class="num">Time</th><th class="num">Cost</th></tr></thead><tbody>' +
    S.index.map(x => { const s = x.score; return `<tr><td data-l="Site">${esc(x.site)}</td><td data-l="Role">${esc(x.role)}</td><td class="num" data-l="Caught">${s.caught} of ${s.issues}</td><td class="num" data-l="Exact to the cent">${s.exact_dollars} of ${s.issues}</td><td class="num" data-l="Allowed charges wrongly flagged">${s.decoys_flagged.length} of ${s.decoys}</td><td class="num" data-l="Other wrong findings">${s.false_positives.length}</td><td class="num" data-l="Questions found">${s.questions_found} of ${s.questions}</td><td class="num" data-l="Unneeded questions">${s.extra_questions.length}</td><td class="num" data-l="Run time">${Math.round(x.seconds)} s</td><td class="num" data-l="Cost">${usd2(x.cost_usd)}</td></tr>`; }).join('') + '</tbody>' +
    (S.P ? (pt => `<tfoot><tr><td data-l="Total">All ${pt.unseen_sites} unseen sites</td><td data-l="Role">run once each</td><td class="num" data-l="Caught">${pt.caught} of ${pt.issues}</td><td class="num" data-l="Exact to the cent">${pt.exact_dollars} of ${pt.issues}</td><td class="num" data-l="Allowed charges wrongly flagged">${pt.decoys_flagged} of ${pt.decoys}</td><td class="num" data-l="Other wrong findings">${pt.false_positives}</td><td class="num" data-l="Questions found">${pt.questions_found} of ${pt.questions}</td><td class="num" data-l="Unneeded questions">${pt.extra_questions}</td><td class="num" data-l="Run time">${Math.round(pt.seconds / 60)} min</td><td class="num" data-l="Cost">${usd2(pt.cost_usd)}</td></tr></tfoot>`)(S.P.test) : '');
  const k = S.data.key_summary, pt = S.P ? S.P.test : null, PT = S.P ? S.P.totals : null;
  $('m-notes').innerHTML = `<div class="mnotes">
    <article class="card"><h2>How it was tested</h2><ul>
      ${pt ? `<li>${PT.sites} fictional contract sites, ${PT.quotes} quotes. Sites differ in products (2 to 4 of ${PT.products}), prices, package size, clause wording and how many errors they make. Each package plants overcharges from 11 types, allowed charges that look wrong, and open questions. The answer key is never shown to the model.</li>
      <li>Brightwater was built alongside the tool. The other ${pt.unseen_sites} sites were each run once after the tool was frozen, with no changes after. On those ${pt.unseen_sites}: <b>${pt.caught} of ${pt.issues} planted overcharges caught</b> (${pt.exact_dollars} exact to the cent), ${pt.decoys_flagged} of ${pt.decoys} allowed charges wrongly flagged, ${pt.false_positives} other wrong findings, ${pt.questions_found} of ${pt.questions} questions raised, ${pt.extra_questions} unneeded questions. ${pt.gates_passed} of ${pt.unseen_sites} sites passed every check.</li>` :
      `<li>This data set has ${k.quotes} quotes with ${k.issues} planted overcharges, ${k.decoys} allowed charges that look wrong, and ${k.questions} open questions.</li>`}
      <li>The allowed charges: HPLC content uniformity in the first 3 lots after a change and on every lot of a low-dose product, micro on the 10th lot and on the first lot after a change, a requested expedite, the amended conversion price after its effective date, a retest whose root cause is Halden's, and validation support on the lots of a validation protocol.</li>
      <li>Every site comes from the same generator and issue types, so the unseen sites test reading and rule-following on new documents, not new kinds of error.</li>
      <li>A planted overcharge counts only if the tool finds the same quote, line, type and dollars. An allowed charge counts as wrongly flagged if the tool challenges it or asks about it. Any other finding or question also fails the test.</li>
    </ul></article>
    <article class="card"><h2>Design choices and limits</h2><ul>
      <li>A test the protocol does not list goes to the site as a question, not a challenge: the site may hold a written revision the documents here do not show.</li>
      <li>Materials are a pass-through at supplier cost. The tool checks the handling fee, not the supplier invoices; those are checked when the invoice arrives.</li>
      <li>Every document is synthetic. Real quotes are messier: scanned PDFs, free-text lines, bundled prices.</li>
      ${pt && pt.extra_questions ? `<li>Weak spot found in testing: investigation and retest lines. On the unseen sites, all ${pt.extra_questions} unneeded questions${pt.issues > pt.caught ? ` and the ${pt.issues - pt.caught} missed overcharge` : ''} were retest lines the checker held for a person, either because it could not match the printed line or because the deviation log named the cause differently from the clause ("Halden-supplied material" against "a material Halden supplied"). It held them instead of guessing. The next fix matches retest lines on the deviation number.</li>` : ''}
      <li>It never approves, rejects or sends a quote, and it never contacts the site. A person reviews every line.</li>
    </ul></article></div>`;
}

// ---------- portfolio ----------
const SHORT = {cu_not_required: 'HPLC CU not required', micro_not_due: 'Micro test not due', dis_over: 'Extra dissolution stages', pv_commercial: 'Validation support, commercial lot',
  missing_required: 'Required test missing', above_rate: 'Above Schedule A', early_increase: 'Increase before effective date', handling_over: 'Handling fee above 5%',
  expedite_unrequested: 'Expedite not requested', expedite_over: 'Expedite above 25%', duplicate: 'Duplicate line', math_error: 'Amount ≠ qty × price', qty_over: 'Per-lot item charged twice',
  site_error_retest: 'Retest for a site error'};
const sgn = v => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v) + '%';
const pctS = (a, b) => b ? `${(100 * a / b).toFixed(1)}%` : '–';
function siteSort(xs, k) {
  const f = {name: x => x.short, quoted: x => -x.quoted, challenge: x => -x.challenge, rate: x => -x.challenge / x.quoted, fpa: x => x.clean / x.quotes, epl: x => -x.findings / x.lines}[k] || (x => -x.challenge);
  return [...xs].sort((a, b) => { const p = f(a), q = f(b); return typeof p === 'string' ? p.localeCompare(q) : p - q; });
}
function renderPortfolio() {
  const P = S.P, T = P.totals, X = P.sites, pt = P.test;
  $('p-kicker').textContent = 'Halden Consumer Health · external manufacturing portfolio · quote packages for 2027 lots';
  $('p-title').innerHTML = `Found <span class="bad nw">${usd0(T.challenge)}</span> to correct across ${T.sites} contract sites`;
  $('p-sub').textContent = `${T.sites} sites sent ${T.quotes} quotes worth ${usd0(T.quoted)} for ${T.products} products. Every line was checked against that site's supply agreement, Schedule A and testing protocols before the POs go out. ${T.clean} quotes can be approved as written; the rest need a revised quote or an answer first.`;
  $('p-cta').innerHTML = `<a class="btn primary" href="#site/${encodeURIComponent(siteSort(X, 'challenge')[0].set)}">Open the site with the most to correct</a> <a class="btn" href="#bench">Compare prices across sites</a>`;
  $('p-stats').innerHTML = [
    ['Contract sites', T.sites], ['Quotes checked', T.quotes], ['Approve as written', `${T.clean} (${pctS(T.clean, T.quotes)})`],
    ['Lines to correct', `${T.findings} of ${T.lines.toLocaleString('en-US')}`], ['Overcharge rate', pctS(T.challenge, T.quoted) + ' of quoted'], ['Questions for the sites', T.questions]
  ].map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('');
  // three insights, all computed from the findings and Schedule A prices
  const top = siteSort(X, 'challenge'), top5 = top.slice(0, 5).reduce((a, x) => a + x.challenge, 0);
  const cat = {}; X.forEach(x => Object.entries(x.by_cat).forEach(([c, v]) => { cat[c] = cat[c] || {n: 0, s: 0}; cat[c].n += v.n; cat[c].s += v.s; }));
  const [c1, cv] = Object.entries(cat).sort((a, b) => b[1].n - a[1].n)[0];
  const multi = Object.entries(P.bench).filter(([, b]) => b.sites.length > 1).sort((a, b) => b[1].spread_pct - a[1].spread_pct);
  const [bc, bb] = multi[0] || [];
  $('p-insights').innerHTML = `<p class="kicker">What stands out</p><ul class="ins">
    <li><b>${pctS(top5, T.challenge)} of the money sits at 5 sites.</b> ${esc(top.slice(0, 5).map(x => x.short).join(', '))}. Start the reviews there.</li>
    <li><b>${esc(c1)} is the most common error</b>: ${cv.n} of ${T.findings} lines, ${usd0(cv.s)}. It repeats across sites, so a fix in the quoting rules pays back everywhere.</li>
    ${bb ? `<li><b>${esc(bb.name)} costs ${bb.spread_pct}% more at the highest-cost site than at the lowest.</b> ${bb.sites.length} sites make it. <a href="#bench/${encodeURIComponent(bc)}">See the benchmark</a></li>` : ''}</ul>`;
  $('p-sites-note').textContent = `Overcharge rate: dollars to correct as a share of dollars quoted. First-pass approval: quotes that can be approved as written. Checker result: planted errors caught on that site's package, scored against an answer key the model never sees; "held for review" marks an item the checker sent to a person when it did not need to. Select a site to open its quotes.`;
  renderSiteTable();
  // heat map: sites x error types
  const types = P.categories.flatMap(c => Object.keys(SHORT).filter(t => P.category_of[t] === c && X.some(x => x.by_type[t])));
  const max = Math.max(1, ...X.flatMap(x => types.map(t => (x.by_type[t] || {}).n || 0)));
  const ord = siteSort(X, 'challenge');
  const span = P.categories.map(c => [c, types.filter(t => P.category_of[t] === c).length]).filter(([, n]) => n);
  $('p-heat').innerHTML = `<thead><tr><th rowspan="2" class="hs">Site</th>${span.map(([c, n]) => `<th colspan="${n}" class="hc">${esc(c)}</th>`).join('')}<th rowspan="2" class="num">Total</th></tr>
    <tr>${types.map(t => `<th class="ht" title="${esc(P.labels[t] || t)}">${esc(SHORT[t] || t)}</th>`).join('')}</tr></thead><tbody>` +
    ord.map(x => `<tr><th class="hs"><a href="#site/${encodeURIComponent(x.set)}">${esc(x.short)}</a></th>${types.map(t => {
      const v = x.by_type[t]; if (!v) return '<td class="h0"></td>';
      const a = Math.round(18 + 70 * v.n / max);
      return `<td style="--a:${a}%" class="${a > 55 ? 'hd' : ''}" title="${esc(x.short)} · ${esc(P.labels[t] || t)}: ${plural(v.n, 'line')}, ${usd2(v.s)}">${v.n}</td>`;
    }).join('')}<td class="num">${x.findings}</td></tr>`).join('') + '</tbody>';
}
function renderSiteTable() {
  const X = siteSort(S.P.sites, S.psort || 'challenge');
  const th = (k, l, n) => `<th${n ? ' class="num"' : ''}><button type="button" class="sortb" data-sort="${k}" aria-pressed="${(S.psort || 'challenge') === k}">${l}</button></th>`;
  $('p-sites').innerHTML = `<thead><tr>${th('name', 'Site')}<th>Products</th><th class="num">Quotes</th>${th('quoted', 'Quoted', 1)}${th('challenge', 'To correct', 1)}${th('rate', 'Overcharge rate', 1)}${th('fpa', 'First-pass approval', 1)}${th('epl', 'Lines in error', 1)}<th>Main error type</th><th class="num">Checker result</th></tr></thead><tbody>` +
    X.map(x => { const s = x.score; return `<tr class="go" data-site="${esc(x.set)}"><td data-l="Site"><a href="#site/${encodeURIComponent(x.set)}">${esc(x.short)}</a><span class="note"> · ${esc(x.city || '')}</span>${x.set === 'dev' ? '<span class="note"> · built against</span>' : ''}</td>
      <td data-l="Products" title="${esc(Object.values(x.product_names).join(', '))}">${esc(x.products.join(', '))}</td><td class="num" data-l="Quotes">${x.quotes}</td><td class="num" data-l="Quoted">${usd0(x.quoted)}</td>
      <td class="num" data-l="To correct">${x.challenge ? '−' + usd2(x.challenge) : '–'}</td><td class="num" data-l="Overcharge rate">${pctS(x.challenge, x.quoted)}</td>
      <td class="num" data-l="First-pass approval">${x.clean} of ${x.quotes} (${pctS(x.clean, x.quotes)})</td><td class="num" data-l="Lines in error">${x.findings} of ${x.lines}</td>
      <td data-l="Main error type">${esc(x.top_cat || '–')}</td><td class="num" data-l="Checker result"><span class="chip ${s.gate === 'PASS' ? 'ok' : 'ask'}">${s.caught} of ${s.issues} caught${s.gate === 'PASS' ? '' : ` · ${Math.max(s.decoys_flagged, s.extra_questions) + s.false_positives} held for review`}</span></td></tr>`; }).join('') + '</tbody>';
}

// ---------- benchmarks ----------
function renderBench(code) {
  const P = S.P, B = P.bench;
  const multi = Object.entries(B).filter(([, b]) => b.sites.length > 1).sort((a, b) => b[1].sites.length - a[1].sites.length || b[1].spread_pct - a[1].spread_pct);
  if (!code || !B[code] || B[code].sites.length < 2) code = (multi[0] || [])[0];
  S.bprod = code;
  $('b-sub').textContent = `Prices as the checker read them from each site's Schedule A, for the ${multi.length} products made at more than one of the ${P.totals.sites} sites. Prices differ for real reasons: batch size, equipment, region and volume commitments. A gap is a question for the next price review or a backup-site decision, not a saving by itself.`;
  $('b-spread').innerHTML = `<thead><tr><th>Product</th><th class="num">Sites</th><th class="num">Lowest</th><th class="num">Median</th><th class="num">Highest</th><th class="num">Spread</th></tr></thead><tbody>` +
    multi.map(([c, b]) => `<tr class="go" data-prod="${esc(c)}" aria-selected="${c === code}"><td data-l="Product"><a href="#bench/${encodeURIComponent(c)}">${esc(b.name)}</a></td><td class="num" data-l="Sites">${b.sites.length}</td><td class="num" data-l="Lowest">${usd2(b.low)}</td><td class="num" data-l="Median">${usd2(b.median)}</td><td class="num" data-l="Highest">${usd2(b.high)}</td><td class="num" data-l="Spread">${b.spread_pct}%</td></tr>`).join('') + '</tbody>';
  if (!code) return;
  const b = B[code], mx = Math.max(...b.sites.map(x => x.total_per_k)) * 1.04;
  $('b-prod-h').innerHTML = `${esc(b.name)}: site cost per 1,000 units`;
  $('b-bars').innerHTML = `<div class="bench" role="img" aria-label="${esc(b.name)}: site cost per 1,000 units at ${b.sites.length} sites; the table below has the values">` +
    b.sites.map(x => `<a class="brow2" href="#site/${encodeURIComponent(x.set)}" title="${esc(x.short)}: ${usd2(x.total_per_k)} per 1,000 units (${sgn(x.vs_median_pct)} vs median)"><span class="lab">${esc(x.short)}</span><span class="track"><i style="width:${100 * x.total_per_k / mx}%"></i><b class="med" style="left:${100 * b.median / mx}%"></b></span><span class="num">${usd2(x.total_per_k)}</span></a>`).join('') +
    `<p class="note legend"><span class="medkey"></span> Portfolio median for this product: ${usd2(b.median)} per 1,000 units</p></div>` +
    (hi => `<p class="take">Highest-cost site: <b>${esc(hi.short)}</b>, ${sgn(hi.vs_median_pct)} against the median and ${usd0((hi.total_per_k - b.low) * hi.units / 1000)} a lot above the lowest-cost site. Raise it at ${esc(hi.short)}'s next price review, and check whether ${esc(b.sites[0].short)} has capacity as a backup site.</p>`)(b.sites[b.sites.length - 1]);
  $('b-table').innerHTML = `<thead><tr><th>Site</th><th class="num">Batch size</th><th class="num">Conversion per lot</th><th class="num">Packaging per lot</th><th class="num">Routine testing per lot</th><th class="num">Site cost per 1,000 units</th><th class="num">vs median</th></tr></thead><tbody>` +
    b.sites.map(x => `<tr><td data-l="Site"><a href="#site/${encodeURIComponent(x.set)}">${esc(x.short)}</a></td><td class="num" data-l="Batch size">${x.units.toLocaleString('en-US')}</td><td class="num" data-l="Conversion per lot">${usd0(x.conv)}${x.conv_new ? `<span class="note"> → ${usd0(x.conv_new)} from ${dt(x.conv_new_from)}</span>` : ''}</td><td class="num" data-l="Packaging per lot">${usd0(x.pkg_per_lot)}</td><td class="num" data-l="Routine testing per lot">${usd0(x.testing_per_lot)}</td><td class="num" data-l="Per 1,000 units"><b>${usd2(x.total_per_k)}</b></td><td class="num" data-l="vs median">${sgn(x.vs_median_pct)}</td></tr>`).join('') + '</tbody>';
  const TI = P.test_prices, tmax = Math.max(...TI.sites.map(x => x.index)) * 1.04;
  $('b-tindex').innerHTML = '<div class="bench">' + TI.sites.map(x => `<a class="brow2" href="#site/${encodeURIComponent(x.set)}" title="${esc(x.short)}: index ${x.index}"><span class="lab">${esc(x.short)}</span><span class="track"><i style="width:${100 * x.index / tmax}%"></i><b class="med" style="left:${100 * 100 / tmax}%"></b></span><span class="num">${x.index}</span></a>`).join('') + '<p class="note legend"><span class="medkey"></span> 100 = portfolio median</p></div>';
  $('b-tprices').innerHTML = `<thead><tr><th>Site</th>${TI.codes.map(c => `<th class="num" title="${esc(TI.names[c] || c)}">${esc(c)}</th>`).join('')}<th class="num">Index</th></tr></thead><tbody>` +
    `<tr class="medrow"><td>Median</td>${TI.codes.map(c => `<td class="num">${usd0(TI.median[c])}</td>`).join('')}<td class="num">100</td></tr>` +
    TI.sites.map(x => `<tr><td>${esc(x.short)}</td>${TI.codes.map(c => `<td class="num">${x.prices[c] != null ? usd0(x.prices[c]) : '–'}</td>`).join('')}<td class="num">${x.index}</td></tr>`).join('') + '</tbody>';
}

// ---------- routing ----------
const VIEWS = ['portfolio', 'bench', 'overview', 'quotes', 'note', 'rules', 'method'];
function route() {
  const h = location.hash.slice(1) || 'portfolio';
  const [view, arg] = h.split('/');
  if (view === 'main') return;
  if (view === 'site') {
    const s = decodeURIComponent(arg || '');
    if (!S.index.some(x => x.set === s)) { location.replace('#portfolio'); return; }
    if (S.set !== s || !S.data) { $('set').value = s; load(s, 'overview'); } else { history.replaceState(null, '', '#overview'); route(); }
    return;
  }
  const v = view === 'quote' ? 'quotes' : (VIEWS.includes(view) ? view : 'portfolio');
  if (view && view !== 'quote' && !VIEWS.includes(view)) { location.replace('#portfolio'); return; }
  if (['portfolio', 'bench'].includes(v) ? !S.P : !S.data) return;
  $('demo').textContent = ['portfolio', 'bench'].includes(v) || !S.data ? 'Demo on fictional data. Halden Consumer Health, all 24 contract sites and every document here are made up.' : `Demo on fictional data. Halden Consumer Health, ${S.data.site.name} and every document here are made up.`;
  if (v === 'bench' && (arg ? decodeURIComponent(arg) : S.bprod) !== S.bprod) renderBench(decodeURIComponent(arg));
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
  const sb = e.target.closest('button.sortb');
  if (sb) { S.psort = sb.dataset.sort; renderSiteTable(); const again = $('p-sites').querySelector(`button[data-sort="${S.psort}"]`); if (again) again.focus(); return; }
  const tr = e.target.closest('tr.go');
  if (tr && tr.dataset.site && !e.target.closest('a')) { location.hash = 'site/' + encodeURIComponent(tr.dataset.site); return; }
  if (tr && tr.dataset.prod && !e.target.closest('a')) { location.hash = 'bench/' + encodeURIComponent(tr.dataset.prod); return; }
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
$('set').addEventListener('change', e => { const v = (location.hash.slice(1) || 'portfolio').split('/')[0]; load(e.target.value, ['portfolio', 'bench'].includes(v) ? 'overview' : null); });
window.addEventListener('hashchange', route);

async function load(set, go) {
  S.set = set; S.filter = null; S.sel = null; S.cur = null; S.view = null;
  const cv = (location.hash.slice(1) || 'portfolio').split('/')[0];
  if (!['portfolio', 'bench'].includes(cv) || go) { $('loading').hidden = false; $('loading').textContent = 'Loading the site…'; document.querySelectorAll('.view').forEach(s => s.hidden = true); }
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
    if (go) history.replaceState(null, '', '#' + go);
    else if (h.startsWith('quote/') && !S.data.results.some(x => x.quote_no === decodeURIComponent(h.split('/')[1]))) history.replaceState(null, '', '#quotes');
    route();
  } catch (err) { $('loading').textContent = 'Could not load the run (' + err.message + '). Reload the page to try again.'; }
}
(async () => {
  try {
    const r = await fetch('app/data/index.json');
    if (!r.ok) throw new Error('HTTP ' + r.status);
    S.index = await r.json();
  } catch (err) { $('loading').textContent = 'Could not load the list of runs (' + err.message + '). Reload the page to try again.'; return; }
  const opt = x => `<option value="${esc(x.set)}">${esc(x.label)}</option>`;
  const built = S.index.filter(x => x.set === 'dev'), unseen = S.index.filter(x => x.set !== 'dev').sort((a, b) => a.short.localeCompare(b.short));
  $('set').innerHTML = `<optgroup label="Built against">${built.map(opt).join('')}</optgroup><optgroup label="Unseen, run once">${unseen.map(opt).join('')}</optgroup>`;
  try {
    const r = await fetch('app/data/portfolio.json');
    if (!r.ok) throw new Error('HTTP ' + r.status);
    S.P = await r.json();
    renderPortfolio(); renderBench();
  } catch (err) { $('v-portfolio').insertAdjacentHTML('afterbegin', `<p class="note">The portfolio could not be loaded: ${esc(err.message)}</p>`); }
  const h0 = location.hash.slice(1);
  const want = h0.startsWith('site/') ? decodeURIComponent(h0.split('/')[1]) : null;
  const pref = (S.index.find(x => x.set === want) || S.index.find(x => x.set === 'blind') || S.index[0] || {}).set;
  if (!h0 || h0.startsWith('portfolio') || h0.startsWith('bench')) { $('loading').hidden = true; route(); }
  if (pref) { $('set').value = pref; load(pref, want ? 'overview' : null); }
})();
})();
