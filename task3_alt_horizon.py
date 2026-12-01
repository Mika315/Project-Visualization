"""
Task 3 - Alternative design: horizon chart + linked detail view
"How did the Big Mac cost change over the years, and does the change match inflation?"

Reads ONLY bigmac_clean.csv (same folder as this file), writes
task3_alt_horizon.html next to it and opens it in the browser.

Idea
  One thin row per country = its whole history 2000-2023 at a glance.
  The value in each row is the cumulative GAP between the Big Mac price and
  inflation since the country's first year:
        gap = (price[t] / price[first]) / prod(1 + inflation) - 1
  > 0  Big Mac rose faster than inflation (orange)
  < 0  Big Mac rose slower than inflation (blue)
  Horizon chart: the area is cut into bands of BAND % and the bands are layered,
  darker = bigger gap; negative values are flipped up and drawn in blue.
  This keeps every row only 26 px tall, so all 69 countries fit and can be compared.

Interaction
  - hover: vertical guide line across all rows + exact values
  - click a row: the detail chart on top shows that country as two lines
    (dashed = expected price if it followed inflation, solid = actual price,
     index base year = 100, area between them coloured)
  - sort rows (final gap, name, region) and filter by region
"""
import os
import sys
import json
import webbrowser
import numpy as np
import pandas as pd

BAND = 20            # % per horizon band (3 bands -> darkest band = 40 % and more)

here = os.path.dirname(os.path.abspath(__file__))
csv = next((a for a in sys.argv[1:] if a.endswith('.csv')), os.path.join(here, 'data', 'processed', 'bigmac_clean.csv'))
out_html = os.path.join(os.path.dirname(os.path.abspath(csv)), 'task3_alt_horizon.html')
df = pd.read_csv(csv)

# ---------------------------------------------------------------- preparation (same as alternative B)
df = df[df['iso_a3'] != 'VEN']
df = df[~((df['iso_a3'] == 'SAU') & (df['year'] == 2004))]
yearly = (df.groupby(['iso_a3', 'name', 'region', 'currency_code', 'year'], as_index=False)
            .agg(local_price=('local_price', 'mean'),
                 cpi_inflation_pct=('cpi_inflation_pct', 'first')))
yearly = yearly[yearly['cpi_inflation_pct'].notna()].sort_values(['iso_a3', 'year'])

rows = []
for iso, g in yearly.groupby('iso_a3'):
    g = g.copy()
    run_id = (g['year'].diff() != 1).cumsum()
    g = g[run_id == run_id.value_counts().idxmax()]
    if len(g) < 5:
        continue
    act = g['local_price'] / g['local_price'].iloc[0] * 100
    growth = 1 + g['cpi_inflation_pct'] / 100
    growth.iloc[0] = 1
    exp = 100 * growth.cumprod()
    gap = (act / exp - 1) * 100
    rows.append(dict(iso=iso, name=g['name'].iloc[0], region=g['region'].iloc[0],
                     cur=g['currency_code'].iloc[0], base=int(g['year'].iloc[0]),
                     years=g['year'].astype(int).tolist(),
                     price=[round(v, 2) for v in g['local_price']],
                     act=[round(v, 2) for v in act], exp=[round(v, 2) for v in exp],
                     gap=[round(v, 1) for v in gap]))
year_min = min(r['years'][0] for r in rows)
year_max = max(r['years'][-1] for r in rows)
print(f'{len(rows)} countries, {year_min}-{year_max}')

HTML = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Big Mac vs. inflation — every country, every year</title>
<script src="https://cdn.jsdelivr.net/npm/d3@7/dist/d3.min.js"></script>
<style>
 body{font-family:"Segoe UI",Arial,sans-serif;margin:20px;color:#222;width:1000px}
 h2{margin:0 0 4px;font-weight:600;font-size:22px}
 .sub{color:#555;margin:0 0 10px;font-size:14px;line-height:1.45}
 .bar{display:flex;gap:16px;align-items:center;flex-wrap:wrap;font-size:13px;margin:10px 0}
 select,button{font-size:13px;padding:3px 9px;border:1px solid #bbb;border-radius:6px;background:#fff;cursor:pointer}
 button.on{background:#222;color:#fff;border-color:#222}
 #detail{border:1px solid #e3e3e3;border-radius:8px;padding:6px 6px 0;margin-bottom:8px;background:#fff}
 .legend{display:flex;align-items:center;gap:4px;font-size:12px;color:#444}
 .sw{width:22px;height:12px;display:inline-block}
 #rowsWrap{position:relative}
 .tip{position:absolute;pointer-events:none;background:rgba(255,255,255,.97);border:1px solid #ccc;border-radius:6px;
      padding:6px 8px;font-size:12px;line-height:1.4;box-shadow:0 2px 6px rgba(0,0,0,.12);display:none;white-space:nowrap}
 .rowlab{font-size:12px;cursor:pointer} .rowlab.sel{font-weight:700}
 .final{font-size:11.5px;font-variant-numeric:tabular-nums}
 .axis text{font-size:11px;fill:#555} .axis path,.axis line{stroke:#ccc}
</style></head><body>
<h2>Did the Big Mac price keep up with inflation? Every country, every year</h2>
<p class="sub">Each row is one country, from its first year in the data. The coloured area shows how far the Big Mac
price has moved away from where inflation alone would have taken it:
<b style="color:#d95f0e">orange</b> = the Big Mac rose <b>faster</b> than inflation,
<b style="color:#2b6cb0">blue</b> = <b>slower</b>. Darker shades = a bigger gap.
<b>Click a country</b> to see its two price lines in the chart on top.</p>

<div id="detail"></div>

<div class="bar">
 <span>Sort by <select id="sort">
   <option value="gapDesc">Final gap (high → low)</option>
   <option value="gapAsc">Final gap (low → high)</option>
   <option value="name">Name</option>
   <option value="region">Region</option>
 </select></span>
 <span id="regions"></span>
</div>
<div class="bar legend" id="legend"></div>
<div id="rowsWrap"><svg id="rows"></svg><div class="tip" id="tip"></div></div>

<script>
const ROWS = __ROWS__, BAND = __BAND__, Y0 = __Y0__, Y1 = __Y1__;
const POS = ['#fdd0a2','#fd8d3c','#d94801'], NEG = ['#c6dbef','#6baed6','#2171b5'];
const W = 1000, LAB = 150, FIN = 70, RH = 24, GAP = 3, CW = W - LAB - FIN;
const x = d3.scaleLinear().domain([Y0, Y1]).range([0, CW]);
let sortBy = 'gapDesc', region = 'All', selected = ROWS.find(r => r.iso === 'ISR') ? 'ISR' : ROWS[0].iso;
const last = r => r.gap[r.gap.length - 1];
const fmtPct = v => (v > 0 ? '+' : '') + v.toFixed(0) + '%';

// ---------------- legend
(() => {
  const L = d3.select('#legend');
  L.append('span').html('<b>Big Mac vs. inflation:</b>&nbsp; slower');
  [...NEG].reverse().forEach((c, i) => L.append('span').attr('class','sw').style('background', c)
       .attr('title', ['−40% or more','−20% to −40%','0 to −20%'][i]));
  L.append('span').text('0');
  POS.forEach((c, i) => L.append('span').attr('class','sw').style('background', c)
       .attr('title', ['0 to +20%','+20% to +40%','+40% or more'][i]));
  L.append('span').text('faster');
  L.append('span').style('margin-left','12px').style('color','#777')
   .text(`each shade = ${BAND} percentage points (darkest = ${2*BAND}% or more) · the grey tick marks the country's first year`);
})();

// ---------------- region filter
const regs = ['All', ...Array.from(new Set(ROWS.map(r => r.region))).sort()];
d3.select('#regions').selectAll('button').data(regs).join('button')
  .text(d => d).attr('class', d => d === region ? 'on' : '')
  .on('click', (e, d) => { region = d; d3.selectAll('#regions button').attr('class', b => b === region ? 'on' : ''); drawRows(); });
d3.select('#sort').on('change', e => { sortBy = e.target.value; drawRows(); });

// ---------------- horizon rows
function bandArea(sign, k) {
  const y = d3.scaleLinear().domain([0, BAND]).range([RH, 0]);
  return d3.area().x((d, i) => d.x).y0(RH)
    .y1(d => y(Math.max(0, Math.min(BAND, sign * d.v - k * BAND))));
}
function drawRows() {
  let data = ROWS.filter(r => region === 'All' || r.region === region);
  const cmp = {gapDesc:(a,b)=>last(b)-last(a), gapAsc:(a,b)=>last(a)-last(b),
               name:(a,b)=>a.name.localeCompare(b.name),
               region:(a,b)=>a.region.localeCompare(b.region)||last(b)-last(a)}[sortBy];
  data = data.slice().sort(cmp);
  const H = 26 + data.length * (RH + GAP);
  const svg = d3.select('#rows').attr('width', W).attr('height', H);
  svg.selectAll('*').remove();
  svg.append('g').attr('class','axis').attr('transform', `translate(${LAB},20)`)
     .call(d3.axisTop(x).tickFormat(d3.format('d')).ticks(Y1 - Y0 > 15 ? 12 : Y1 - Y0));
  svg.append('text').attr('x', W - 4).attr('y', 14).attr('text-anchor','end')
     .style('font-size','11px').style('fill','#555').text(`gap in ${Y1}`);
  const g = svg.selectAll('g.row').data(data, d => d.iso).join('g').attr('class','row')
     .attr('transform', (d, i) => `translate(0,${26 + i * (RH + GAP)})`)
     .style('cursor','pointer').on('click', (e, d) => { selected = d.iso; drawRows(); drawDetail(); });
  g.append('rect').attr('x', LAB).attr('width', CW).attr('height', RH)
     .attr('fill', d => d.iso === selected ? '#fff8e6' : '#f6f6f6');
  g.append('text').attr('class', d => 'rowlab' + (d.iso === selected ? ' sel' : ''))
     .attr('x', LAB - 8).attr('y', RH / 2 + 4).attr('text-anchor','end').text(d => d.name);
  g.each(function (d) {
    const pts = d.years.map((yr, i) => ({x: LAB + x(yr), v: d.gap[i]}));
    const s = d3.select(this);
    [0,1,2].forEach(k => {
      s.append('path').attr('d', bandArea(1, k)(pts)).attr('fill', POS[k]);
      s.append('path').attr('d', bandArea(-1, k)(pts)).attr('fill', NEG[k]);
    });
    s.append('line').attr('x1', LAB + x(d.base)).attr('x2', LAB + x(d.base))
     .attr('y1', 0).attr('y2', RH).attr('stroke','#999').attr('stroke-width', 1);
  });
  g.append('text').attr('class','final').attr('x', W - 4).attr('y', RH / 2 + 4).attr('text-anchor','end')
     .attr('fill', d => last(d) >= 0 ? '#a63603' : '#08519c').text(d => fmtPct(last(d)));
  if (d3.select(`#rows g.row`).empty()) return;

  // hover guide
  const guide = svg.append('line').attr('y1', 22).attr('y2', H).attr('stroke','#222')
     .attr('stroke-width', 1).attr('stroke-dasharray','2,2').style('display','none').style('pointer-events','none');
  const tip = d3.select('#tip');
  svg.on('mousemove', e => {
    const [mx, my] = d3.pointer(e);
    const yr = Math.round(x.invert(mx - LAB)), idx = Math.floor((my - 26) / (RH + GAP));
    if (mx < LAB || mx > LAB + CW || idx < 0 || idx >= data.length) { guide.style('display','none'); tip.style('display','none'); return; }
    guide.style('display', null).attr('x1', LAB + x(yr)).attr('x2', LAB + x(yr));
    const d = data[idx], j = d.years.indexOf(yr);
    tip.style('display', null).style('left', (mx + 14) + 'px').style('top', (my - 10) + 'px')
       .html(j < 0 ? `<b>${d.name}</b> ${yr}: no data` :
         `<b>${d.name}</b> · ${yr} (since ${d.base})<br>` +
         `Big Mac price: ${d.price[j]} ${d.cur} (×${(d.act[j]/100).toFixed(2)})<br>` +
         `If it had followed inflation: ×${(d.exp[j]/100).toFixed(2)}<br>` +
         `<b>Gap: ${fmtPct(d.gap[j])}</b> ${d.gap[j] >= 0 ? 'faster' : 'slower'} than inflation`);
  }).on('mouseleave', () => { guide.style('display','none'); tip.style('display','none'); });
}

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
drawRows(); drawDetail();
</script></body></html>"""

page = (HTML.replace('__ROWS__', json.dumps(rows, ensure_ascii=False))
            .replace('__BAND__', str(BAND)).replace('__Y0__', str(year_min))
            .replace('__Y1__', str(year_max)))
with open(out_html, 'w', encoding='utf-8') as f:
    f.write(page)
print('Saved:', out_html)
if '--no-open' not in sys.argv:
    webbrowser.open('file://' + out_html)
