"""
Task 3 - Alternative design: heatmap (country x year) + linked detail view
"How did the Big Mac cost change over the years, and does the change match inflation?"

Reads ONLY data/processed/bigmac_clean.csv, writes task3_alt_heatmap.html in the
project folder (next to dashboard.py) and opens it in the browser.

Encoding
  row    = country, column = year (from the country's first year in the data)
  colour = cumulative GAP between the Big Mac price and inflation since that first year
           gap = (price[t] / price[first]) / prod(1 + inflation) - 1
           diverging: blue = Big Mac rose slower than inflation, white = same, orange = faster
  bar next to the name = GDP per capita (latest year with data), length
  optional marker in a cell: the local currency weakened (▼) / strengthened (▲) by more
           than CUR_THRESHOLD % against the US dollar compared with the previous year

Interaction
  - choose countries (search, by region, select all / clear)
  - sort rows (final gap, GDP per capita, name, region)
  - show / hide the currency markers
  - hover: guide line + exact values; click a row: detail chart on top
    (dashed = expected price if it followed inflation, solid = actual price)
"""
import os
import sys
import json
import webbrowser
import numpy as np
import pandas as pd

CLIP_HEAT = 60        # colour scale limit, +-%  (darker beyond that does not change)
CUR_THRESHOLD = 10    # currency markers: change vs. USD bigger than this, in %

here = os.path.dirname(os.path.abspath(__file__))
csv = next((a for a in sys.argv[1:] if a.endswith('.csv')), os.path.join(here, 'data', 'processed', 'bigmac_clean.csv'))
out_html = os.path.join(here, 'task3_alt_heatmap.html')            # project folder, next to dashboard.py
df = pd.read_csv(csv)

# ---------------------------------------------------------------- preparation
df = df[df['iso_a3'] != 'VEN']
df = df[~((df['iso_a3'] == 'SAU') & (df['year'] == 2004))]
yearly = (df.groupby(['iso_a3', 'name', 'region', 'currency_code', 'year'], as_index=False)
            .agg(local_price=('local_price', 'mean'),
                 dollar_ex=('dollar_ex', 'mean'),
                 cpi_inflation_pct=('cpi_inflation_pct', 'first'),
                 gdp_per_capita=('gdp_per_capita', 'first')))
yearly = yearly.sort_values(['iso_a3', 'year'])
# currency vs. USD compared with the previous year (value of 1 local unit = 1 / dollar_ex)
prev_ex = yearly.groupby('iso_a3')['dollar_ex'].shift()
prev_year = yearly.groupby('iso_a3')['year'].shift()
yearly['cur'] = np.where(prev_year == yearly['year'] - 1,
                         (prev_ex / yearly['dollar_ex'] - 1) * 100, np.nan)
yearly = yearly[yearly['cpi_inflation_pct'].notna()]


def r1(v):
    return None if pd.isna(v) else round(float(v), 1)


rows = []
for iso, g in yearly.groupby('iso_a3'):
    g = g.copy()
    run_id = (g['year'].diff() != 1).cumsum()
    g = g[run_id == run_id.value_counts().idxmax()]          # longest consecutive run
    if len(g) < 5:
        continue
    act = g['local_price'] / g['local_price'].iloc[0] * 100
    growth = 1 + g['cpi_inflation_pct'] / 100
    growth.iloc[0] = 1
    exp = 100 * growth.cumprod()
    gap = (act / exp - 1) * 100
    gdp_known = g.dropna(subset=['gdp_per_capita'])
    rows.append(dict(iso=iso, name=g['name'].iloc[0], region=g['region'].iloc[0],
                     cur_code=g['currency_code'].iloc[0], base=int(g['year'].iloc[0]),
                     years=g['year'].astype(int).tolist(),
                     price=[round(v, 2) for v in g['local_price']],
                     act=[round(v, 2) for v in act], exp=[round(v, 2) for v in exp],
                     gap=[round(v, 1) for v in gap],
                     cur=[r1(v) for v in g['cur']],
                     gdp=[r1(v) for v in g['gdp_per_capita']],
                     gdp_last=r1(gdp_known['gdp_per_capita'].iloc[-1]) if len(gdp_known) else None,
                     gdp_year=int(gdp_known['year'].iloc[-1]) if len(gdp_known) else None))
year_min = min(r['years'][0] for r in rows)
year_max = max(r['years'][-1] for r in rows)
print(f'{len(rows)} countries, {year_min}-{year_max}')

HTML = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Did the Big Mac price keep up with inflation? Every country, every year</title>
<script src="https://cdn.jsdelivr.net/npm/d3@7/dist/d3.min.js"></script>
<style>
 body{font-family:"Segoe UI",Arial,sans-serif;margin:20px;color:#222}
 .page{display:flex;gap:18px;align-items:flex-start}
 .main{width:1000px;flex:none}
 h2{margin:0 0 4px;font-weight:600;font-size:22px}
 .sub{color:#555;margin:0 0 10px;font-size:14px;line-height:1.45;max-width:1000px}
 .bar{display:flex;gap:16px;align-items:center;flex-wrap:wrap;font-size:13px;margin:10px 0}
 select,button{font-size:13px;padding:3px 9px;border:1px solid #bbb;border-radius:6px;background:#fff;cursor:pointer}
 button.on{background:#222;color:#fff;border-color:#222}
 #detail{border:1px solid #e3e3e3;border-radius:8px;padding:6px 6px 0;margin-bottom:8px;background:#fff}
 .legend{display:flex;align-items:center;gap:6px;font-size:12px;color:#444}
 .sw{width:22px;height:12px;display:inline-block}
 #rowsWrap{position:relative}
 .tip{position:absolute;pointer-events:none;background:rgba(255,255,255,.97);border:1px solid #ccc;border-radius:6px;
      padding:6px 8px;font-size:12px;line-height:1.4;box-shadow:0 2px 6px rgba(0,0,0,.12);display:none;white-space:nowrap;z-index:5}
 .rowlab{font-size:12px;cursor:pointer} .rowlab.sel{font-weight:700}
 .final{font-size:11.5px;font-variant-numeric:tabular-nums}
 .axis text{font-size:11px;fill:#555} .axis path,.axis line{stroke:#ccc}
 .panel{width:230px;border:1px solid #ddd;border-radius:8px;padding:10px;font-size:13px;flex:none;position:sticky;top:10px}
 .panel h4{margin:0 0 6px;font-size:14px}
 .panel input[type=text]{width:100%;box-sizing:border-box;padding:5px 7px;border:1px solid #bbb;border-radius:6px;margin-bottom:6px}
 .list{height:520px;overflow-y:auto;border-top:1px solid #eee;padding-top:4px;margin-top:6px}
 .region{font-weight:600;margin:8px 0 2px;display:flex;align-items:center;gap:5px;cursor:pointer}
 .item{display:flex;align-items:center;gap:5px;padding:1px 0 1px 14px;cursor:pointer}
 .count{color:#666;margin-top:6px}
 label.tog{display:flex;align-items:center;gap:5px;cursor:pointer}
</style></head><body>
<h2>Did the Big Mac price keep up with inflation? Every country, every year</h2>
<p class="sub">Each row is one country, each cell one year (from the country's first year in the data).
The colour shows how far the Big Mac price has moved away from where inflation alone would have taken it:
<b style="color:#d94801">orange</b> = the Big Mac rose <b>faster</b> than inflation,
<b style="color:#2171b5">blue</b> = <b>slower</b>, white = about the same. Darker = bigger gap.
The grey bar next to each name shows the country's GDP per capita.
<b>Click a country</b> to see its two price lines in the chart on top.</p>
<div class="page">
<div class="main">
 <div id="detail"></div>
 <div class="bar">
  <span>Sort by <select id="sort">
    <option value="gapDesc">Final gap (high → low)</option>
    <option value="gapAsc">Final gap (low → high)</option>
    <option value="gdpDesc">GDP per capita (rich → poor)</option>
    <option value="gdpAsc">GDP per capita (poor → rich)</option>
    <option value="name">Name</option>
    <option value="region">Region</option>
  </select></span>
  <label class="tog"><input type="checkbox" id="curTog"> Show currency moves vs. US dollar
    (▼ weakened / ▲ strengthened by more than __CURT__% that year)</label>
 </div>
 <div class="bar legend" id="legend"></div>
 <div id="rowsWrap"><svg id="rows"></svg><div class="tip" id="tip"></div></div>
</div>
<div class="panel">
 <h4>Countries</h4>
 <input type="text" id="search" placeholder="Search a country…">
 <div><button id="all">Select all</button> <button id="none">Clear</button></div>
 <div class="list" id="list"></div>
 <div class="count" id="count"></div>
</div>
</div>

<script>
const ROWS = __ROWS__, Y0 = __Y0__, Y1 = __Y1__, CLIP_HEAT = __CLIPH__, CUR_T = __CURT__;
const W = 1000, NAMEW = 112, GDPW = 46, LAB = NAMEW + GDPW + 12, FIN = 74, CW = W - LAB - FIN, RH = 20, GAP = 2;
const x = d3.scaleLinear().domain([Y0 - 0.5, Y1 + 0.5]).range([0, CW]);
const COLORS = ['#2171b5','#6baed6','#f7f7f7','#fd8d3c','#a63603'];
const heat = d3.scaleDiverging([-CLIP_HEAT, 0, CLIP_HEAT], d3.interpolateRgbBasis(COLORS)).clamp(true);
const GDP_MAX = d3.max(ROWS, r => r.gdp_last);
const gdpLen = d3.scaleLinear().domain([0, GDP_MAX]).range([0, GDPW]);
const chosen = new Set(ROWS.map(r => r.iso));
let sortBy = 'gapDesc', showCur = false, selected = ROWS.find(r => r.iso === 'ISR') ? 'ISR' : ROWS[0].iso;
const last = r => r.gap[r.gap.length - 1];
const fmtPct = v => (v > 0 ? '+' : '') + v.toFixed(0) + '%';
const fmtGdp = v => v == null ? 'no data' : '$' + Math.round(v).toLocaleString('en-US');
const META = Object.fromEntries(ROWS.map(r => [r.iso, r]));
const REGIONS = Array.from(new Set(ROWS.map(r => r.region))).sort();

// ---------------- legend
(() => {
  const L = d3.select('#legend');
  L.append('b').text('Big Mac vs. inflation:');
  const lw = 340, sv = L.append('svg').attr('width', lw + 60).attr('height', 34);
  const grad = sv.append('defs').append('linearGradient').attr('id', 'lg');
  d3.range(0, 1.001, 0.1).forEach(t => grad.append('stop').attr('offset', t)
      .attr('stop-color', heat(-CLIP_HEAT + t * 2 * CLIP_HEAT)));
  sv.append('rect').attr('x', 30).attr('y', 2).attr('width', lw).attr('height', 12).attr('fill', 'url(#lg)');
  [-CLIP_HEAT, -CLIP_HEAT/2, 0, CLIP_HEAT/2, CLIP_HEAT].forEach((v, i) => sv.append('text')
      .attr('x', 30 + (i / 4) * lw).attr('y', 28).attr('text-anchor', 'middle').style('font-size', '11px')
      .text(v === 0 ? '0' : (v > 0 ? '+' : '−') + Math.abs(v) + '%' + (Math.abs(v) === CLIP_HEAT ? '+' : '')));
  L.append('span').html('← slower · faster → &nbsp;');
  L.append('span').attr('class', 'sw').style('background', '#e9e9e9').style('border', '1px solid #ccc');
  L.append('span').html('no data &nbsp;&nbsp;');
  L.append('span').attr('class', 'sw').style('background', '#9a9a9a').style('width', '30px').style('height', '8px');
  L.append('span').text('GDP per capita');
})();

// ---------------- heatmap rows
function drawRows() {
  let data = ROWS.filter(r => chosen.has(r.iso));
  const cmp = {gapDesc:(a,b)=>last(b)-last(a), gapAsc:(a,b)=>last(a)-last(b),
               gdpDesc:(a,b)=>(b.gdp_last??-1)-(a.gdp_last??-1), gdpAsc:(a,b)=>(a.gdp_last??1e9)-(b.gdp_last??1e9),
               name:(a,b)=>a.name.localeCompare(b.name),
               region:(a,b)=>a.region.localeCompare(b.region)||last(b)-last(a)}[sortBy];
  data = data.slice().sort(cmp);
  const H = 26 + Math.max(1, data.length) * (RH + GAP);
  const svg = d3.select('#rows').attr('width', W).attr('height', H);
  svg.selectAll('*').remove(); svg.on('mousemove', null).on('mouseleave', null);
  svg.append('g').attr('class','axis').attr('transform', `translate(${LAB},20)`)
     .call(d3.axisTop(x).tickFormat(d3.format('d')).ticks(12));
  svg.append('text').attr('x', NAMEW + 6).attr('y', 14).style('font-size','11px').style('fill','#555').text('GDP/cap');
  svg.append('text').attr('x', W - 4).attr('y', 14).attr('text-anchor','end')
     .style('font-size','11px').style('fill','#555').text(`gap in ${Y1}`);
  if (!data.length) {
    svg.append('text').attr('x', LAB).attr('y', 42).style('fill', '#888').text('No countries selected — choose countries in the list on the right.');
    return;
  }
  const g = svg.selectAll('g.row').data(data, d => d.iso).join('g').attr('class','row')
     .attr('transform', (d, i) => `translate(0,${26 + i * (RH + GAP)})`)
     .style('cursor','pointer').on('click', (e, d) => { selected = d.iso; drawRows(); drawDetail(); });
  g.append('rect').attr('x', LAB).attr('width', CW).attr('height', RH)
     .attr('fill', '#e9e9e9').attr('stroke', d => d.iso === selected ? '#222' : 'none').attr('stroke-width', 1.5);
  g.append('text').attr('class', d => 'rowlab' + (d.iso === selected ? ' sel' : ''))
     .attr('x', NAMEW).attr('y', RH / 2 + 4).attr('text-anchor','end').text(d => d.name);
  // GDP per capita bar (length)
  g.append('rect').attr('x', NAMEW + 6).attr('y', RH / 2 - 4).attr('width', GDPW).attr('height', 8).attr('fill', '#efefef');
  g.append('rect').attr('x', NAMEW + 6).attr('y', RH / 2 - 4).attr('height', 8).attr('fill', '#9a9a9a')
     .attr('width', d => d.gdp_last == null ? 0 : gdpLen(d.gdp_last));
  g.each(function (d) {
    const cells = d.years.map((yr, i) => ({yr, v: d.gap[i], c: d.cur[i]}));
    const s = d3.select(this);
    s.selectAll('rect.cell').data(cells).join('rect').attr('class', 'cell')
     .attr('x', p => LAB + x(p.yr - 0.5) + 0.5).attr('y', 0)
     .attr('width', x(1) - x(0) - 1).attr('height', RH).attr('fill', p => heat(p.v));
    if (showCur) {
      s.selectAll('text.cur').data(cells.filter(p => p.c != null && Math.abs(p.c) > CUR_T)).join('text')
       .attr('class', 'cur').attr('x', p => LAB + x(p.yr)).attr('y', RH / 2 + 4).attr('text-anchor', 'middle')
       .style('font-size', '11px').style('pointer-events', 'none')
       .attr('fill', p => Math.abs(p.v) > CLIP_HEAT * 0.55 ? '#fff' : '#111')
       .text(p => p.c < 0 ? '▼' : '▲');
    }
  });
  g.append('text').attr('class','final').attr('x', W - 4).attr('y', RH / 2 + 4).attr('text-anchor','end')
     .attr('fill', d => last(d) >= 0 ? '#a63603' : '#08519c')
     .text(d => fmtPct(last(d)) + (d.years[d.years.length-1] < Y1 ? ` ('${String(d.years[d.years.length-1]).slice(2)})` : ''));

  // hover guide + tooltip
  const guide = svg.append('line').attr('y1', 22).attr('y2', H).attr('stroke','#222')
     .attr('stroke-width', 1).attr('stroke-dasharray','2,2').style('display','none').style('pointer-events','none');
  const tip = d3.select('#tip');
  svg.on('mousemove', e => {
    const [mx, my] = d3.pointer(e);
    const idx = Math.floor((my - 26) / (RH + GAP));
    if (idx < 0 || idx >= data.length || mx < NAMEW + 4) { guide.style('display','none'); tip.style('display','none'); return; }
    const d = data[idx];
    if (mx < LAB) {                                       // over the GDP bar
      guide.style('display','none');
      tip.style('display', null).style('left', (mx + 14) + 'px').style('top', (my - 10) + 'px')
         .html(`<b>${d.name}</b><br>GDP per capita: ${fmtGdp(d.gdp_last)}${d.gdp_year ? ' (' + d.gdp_year + ')' : ''}`);
      return;
    }
    const yr = Math.round(x.invert(mx - LAB));
    if (yr < Y0 || yr > Y1) { guide.style('display','none'); tip.style('display','none'); return; }
    guide.style('display', null).attr('x1', LAB + x(yr)).attr('x2', LAB + x(yr));
    const j = d.years.indexOf(yr);
    const cur = j < 0 || d.cur[j] == null ? 'no data' :
      `${d.cur[j] > 0 ? '+' : ''}${d.cur[j].toFixed(1)}% ${d.cur[j] < 0 ? '(weakened)' : d.cur[j] > 0 ? '(strengthened)' : ''}`;
    tip.style('display', null).style('left', Math.min(mx + 14, W - 260) + 'px').style('top', (my + 14) + 'px')
       .html(j < 0 ? `<b>${d.name}</b> ${yr}: no data` :
         `<b>${d.name}</b> · ${yr} (since ${d.base})<br>` +
         `Big Mac price: ${d.price[j]} ${d.cur_code} (×${(d.act[j]/100).toFixed(2)})<br>` +
         `If it had followed inflation: ×${(d.exp[j]/100).toFixed(2)}<br>` +
         `<b>Gap: ${fmtPct(d.gap[j])}</b> ${d.gap[j] >= 0 ? 'faster' : 'slower'} than inflation<br>` +
         `Currency vs. USD (vs. previous year): ${cur}<br>GDP per capita: ${fmtGdp(d.gdp[j])}`);
  }).on('mouseleave', () => { guide.style('display','none'); tip.style('display','none'); });
}

// ---------------- country list
function buildList() {
  const list = d3.select('#list'); list.selectAll('*').remove();
  const q = document.getElementById('search').value.trim().toLowerCase();
  REGIONS.forEach(reg => {
    const isos = ROWS.filter(r => r.region === reg && r.name.toLowerCase().includes(q))
                     .sort((a, b) => a.name.localeCompare(b.name)).map(r => r.iso);
    if (!isos.length) return;
    const n = isos.filter(i => chosen.has(i)).length;
    const head = list.append('label').attr('class', 'region');
    head.append('input').attr('type', 'checkbox').property('checked', n === isos.length)
        .property('indeterminate', n > 0 && n < isos.length)
        .on('change', function () { isos.forEach(i => this.checked ? chosen.add(i) : chosen.delete(i)); update(); });
    head.append('span').text(`${reg} (${isos.length})`);
    isos.forEach(i => {
      const row = list.append('label').attr('class', 'item');
      row.append('input').attr('type', 'checkbox').property('checked', chosen.has(i))
         .on('change', function () { this.checked ? chosen.add(i) : chosen.delete(i); update(); });
      row.append('span').text(META[i].name);
    });
  });
  document.getElementById('count').textContent = `${chosen.size} of ${ROWS.length} countries shown`;
}
function update() { buildList(); drawRows(); }
document.getElementById('search').oninput = buildList;
document.getElementById('all').onclick  = () => { ROWS.forEach(r => chosen.add(r.iso)); update(); };
document.getElementById('none').onclick = () => { chosen.clear(); update(); };
d3.select('#sort').on('change', e => { sortBy = e.target.value; drawRows(); });
d3.select('#curTog').on('change', e => { showCur = e.target.checked; drawRows(); });

// ---------------- detail view (dashed = expected, solid = actual)
function drawDetail() {
  const d = ROWS.find(r => r.iso === selected);
  const w = 986, h = 250, m = {t: 34, r: 205, b: 28, l: 60}, iw = w - m.l - m.r, ih = h - m.t - m.b;
  const box = d3.select('#detail'); box.selectAll('*').remove();
  const svg = box.append('svg').attr('width', w).attr('height', h);
  const xs = d3.scaleLinear().domain([Y0, Y1]).range([0, iw]);
  const ext = d3.extent([...d.act, ...d.exp]);
  const lo = Math.min(ext[0] * 0.92, 90), hi = Math.max(ext[1] * 1.08, 115);
  const ys = d3.scaleLog().domain([lo, hi]).range([ih, 0]);
  const tickC = [50,60,70,80,90,100,110,120,130,150,175,200,250,300,400,500,700,1000,2000,3000,5000,10000,20000,50000];
  // keep 100, then add ticks only where there is at least 24 px of space
  const yt = [100];
  tickC.filter(v => v >= lo && v <= hi && v !== 100).forEach(v => {
    if (yt.every(t => Math.abs(ys(t) - ys(v)) >= 24)) yt.push(v);
  });
  const g = svg.append('g').attr('transform', `translate(${m.l},${m.t})`);
  svg.append('text').attr('x', m.l).attr('y', 18).style('font-size','15px').style('font-weight',600)
     .text(`${d.name}: Big Mac price vs. inflation since ${d.base}`);
  svg.append('text').attr('x', m.l + iw).attr('y', 18).attr('text-anchor','end').style('font-size','13px')
     .attr('fill', last(d) >= 0 ? '#a63603' : '#08519c')
     .text(`${d.years[d.years.length-1]}: ${fmtPct(last(d))} ${last(d) >= 0 ? 'faster' : 'slower'} than inflation`);
  g.append('g').attr('class','axis').attr('transform', `translate(0,${ih})`)
     .call(d3.axisBottom(xs).tickFormat(d3.format('d')).ticks(12));
  g.append('g').attr('class','axis').call(d3.axisLeft(ys).tickValues(yt).tickFormat(d3.format('~s')));
  g.append('line').attr('x1', 0).attr('x2', iw).attr('y1', ys(100)).attr('y2', ys(100)).attr('stroke', '#ddd');
  g.append('text').attr('x', -ih / 2).attr('y', -44).attr('transform','rotate(-90)').attr('text-anchor','middle')
     .style('font-size','11px').style('fill','#555').text(`index (${d.base} = 100, log)`);
  const pts = d.years.map((yr, i) => ({yr, a: d.act[i], e: d.exp[i]}));
  // coloured area between the lines
  g.append('path').attr('fill','#fd8d3c').attr('opacity',.35)
   .attr('d', d3.area().x(p => xs(p.yr)).y0(p => ys(p.e)).y1(p => ys(Math.max(p.a, p.e)))(pts));
  g.append('path').attr('fill','#6baed6').attr('opacity',.4)
   .attr('d', d3.area().x(p => xs(p.yr)).y0(p => ys(p.e)).y1(p => ys(Math.min(p.a, p.e)))(pts));
  g.append('path').attr('fill','none').attr('stroke','#555').attr('stroke-width',2).attr('stroke-dasharray','6,4')
   .attr('d', d3.line().x(p => xs(p.yr)).y(p => ys(p.e))(pts));
  g.append('path').attr('fill','none').attr('stroke','#111').attr('stroke-width',2.5)
   .attr('d', d3.line().x(p => xs(p.yr)).y(p => ys(p.a))(pts));
  g.selectAll('circle').data(pts).join('circle').attr('r', 2.5).attr('cx', p => xs(p.yr)).attr('cy', p => ys(p.a));
  const lg = svg.append('g').attr('transform', `translate(${m.l + iw + 18},${m.t + 10})`).style('font-size','12px');
  [['Actual Big Mac price', '#111', null, 2.5], ['If it followed inflation', '#555', '6,4', 2]].forEach(([t, c, dash, sw], i) => {
    lg.append('line').attr('x1', 0).attr('x2', 24).attr('y1', i * 20).attr('y2', i * 20)
      .attr('stroke', c).attr('stroke-width', sw).attr('stroke-dasharray', dash);
    lg.append('text').attr('x', 30).attr('y', i * 20 + 4).text(t);
  });
  [['Rose faster than inflation', '#fd8d3c', .35], ['Rose slower than inflation', '#6baed6', .4]].forEach(([t, c, o], i) => {
    lg.append('rect').attr('x', 0).attr('y', 44 + i * 20 - 6).attr('width', 24).attr('height', 12).attr('fill', c).attr('opacity', o);
    lg.append('text').attr('x', 30).attr('y', 44 + i * 20 + 4).text(t);
  });
}

update(); drawDetail();
</script></body></html>"""

page = (HTML.replace('__ROWS__', json.dumps(rows, ensure_ascii=False))
            .replace('__Y0__', str(year_min)).replace('__Y1__', str(year_max))
            .replace('__CLIPH__', str(CLIP_HEAT)).replace('__CURT__', str(CUR_THRESHOLD)))
with open(out_html, 'w', encoding='utf-8') as f:
    f.write(page)
print('Saved:', out_html)
if '--no-open' not in sys.argv:
    webbrowser.open('file://' + out_html)
