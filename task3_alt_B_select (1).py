"""
Task 3 - Alternative B (colour = currency vs. USD, size = GDP per capita,
                         + choose which countries to show)
"How did the Big Mac cost change over the years, and does the change match inflation?"

Reads ONLY bigmac_clean.csv (same folder as this file), writes
task3_alt_B_select.html next to it and opens it in the browser.

Encoding
  x      = cumulative inflation since the country's first year (growth factor, log)
  y      = Big Mac local price growth since that year (growth factor, log)
  dashed diagonal y = x  ->  price grew exactly like inflation
  colour = change in the value of the local currency against the US dollar
           (diverging: red = weakened, white = no change, blue = strengthened)
  size   = GDP per capita (circle AREA proportional to GDP per capita)
Controls: country list (search, by region, select all / clear), year slider + play,
          zoom buttons.

Currency change: value of local currency in USD = 1 / dollar_ex (yearly average)
  CURRENCY_MODE = 'yoy'        -> change vs. the previous year
  CURRENCY_MODE = 'cumulative' -> change since the country's first year
"""
import os
import sys
import json
import webbrowser
import numpy as np
import pandas as pd

CURRENCY_MODE = 'yoy'          # 'yoy' or 'cumulative'
CLIP = 25 if CURRENCY_MODE == 'yoy' else 60
FIRST_YEAR = 2005
MAX_D = 42                     # circle diameter (px) of the richest country

here = os.path.dirname(os.path.abspath(__file__))
csv = next((a for a in sys.argv[1:] if a.endswith('.csv')), os.path.join(here, 'data', 'processed', 'bigmac_clean.csv'))
out_html = os.path.join(here, 'task3_alt_B_select.html')          # project folder, next to dashboard.py
df = pd.read_csv(csv)

# ---------------------------------------------------------------- preparation
df = df[df['iso_a3'] != 'VEN']
df = df[~((df['iso_a3'] == 'SAU') & (df['year'] == 2004))]
yearly = (df.groupby(['iso_a3', 'name', 'region', 'year'], as_index=False)
            .agg(local_price=('local_price', 'mean'),
                 dollar_ex=('dollar_ex', 'mean'),
                 cpi_inflation_pct=('cpi_inflation_pct', 'first'),
                 gdp_per_capita=('gdp_per_capita', 'first')))
yearly = yearly.sort_values(['iso_a3', 'year'])
prev_ex = yearly.groupby('iso_a3')['dollar_ex'].shift()
prev_year = yearly.groupby('iso_a3')['year'].shift()
yearly['cur_yoy'] = np.where(prev_year == yearly['year'] - 1,
                             (prev_ex / yearly['dollar_ex'] - 1) * 100, np.nan)
yearly = yearly[yearly['cpi_inflation_pct'].notna()]

parts = []
for iso, g in yearly.groupby('iso_a3'):
    g = g.copy()
    run_id = (g['year'].diff() != 1).cumsum()
    g = g[run_id == run_id.value_counts().idxmax()]          # longest consecutive run
    if len(g) < 5:
        continue
    g['base_year'] = g['year'].iloc[0]
    g['y'] = g['local_price'] / g['local_price'].iloc[0]
    growth = 1 + g['cpi_inflation_pct'] / 100
    growth.iloc[0] = 1
    g['x'] = growth.cumprod()
    g['cur_cum'] = (g['dollar_ex'].iloc[0] / g['dollar_ex'] - 1) * 100
    parts.append(g)
d = pd.concat(parts, ignore_index=True)
d = d[(d['year'] > d['base_year']) & (d['year'] >= FIRST_YEAR)]
d['cur'] = d['cur_yoy'] if CURRENCY_MODE == 'yoy' else d['cur_cum']
gdp_max = float(d['gdp_per_capita'].max())


def num(v, k=4):
    return None if pd.isna(v) else round(float(v), k)


frames = {}
for yr, f in d.groupby('year'):
    frames[int(yr)] = [dict(iso=r.iso_a3, x=num(r.x), y=num(r.y), cur=num(r.cur, 1),
                            gdp=num(r.gdp_per_capita, 0)) for r in f.itertuples()]
countries = (d.drop_duplicates('iso_a3')[['iso_a3', 'name', 'region', 'base_year']]
               .sort_values(['region', 'name']))
meta = {r.iso_a3: dict(name=r.name, region=r.region, base=int(r.base_year))
        for r in countries.itertuples()}
regions = list(dict.fromkeys(countries['region']))
print(f'{len(meta)} countries, years {min(frames)}-{max(frames)}, currency mode = {CURRENCY_MODE}')

HTML = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Did the Big Mac price keep up with inflation?</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<style>
 body{font-family:"Segoe UI",Arial,sans-serif;margin:20px;color:#222}
 h2{margin:0 0 4px;font-weight:600;font-size:22px}
 .sub{color:#555;margin:0 0 12px;font-size:14px;max-width:1000px;line-height:1.45}
 .wrap{display:flex;gap:16px;align-items:flex-start}
 #chart{width:900px;height:720px;flex:none}
 .controls{display:flex;gap:14px;align-items:center;font-size:14px;margin:6px 0 0 60px}
 button{font-size:13px;padding:4px 10px;border:1px solid #bbb;border-radius:6px;background:#fff;cursor:pointer}
 button.on{background:#222;color:#fff;border-color:#222}
 input[type=range]{width:420px} #yearLbl{font-weight:600}
 .panel{width:240px;border:1px solid #ddd;border-radius:8px;padding:10px;font-size:13px;flex:none}
 .panel h4{margin:0 0 6px;font-size:14px}
 .panel input[type=text]{width:100%;box-sizing:border-box;padding:5px 7px;border:1px solid #bbb;border-radius:6px;margin-bottom:6px}
 .list{height:560px;overflow-y:auto;border-top:1px solid #eee;padding-top:4px}
 .region{font-weight:600;margin:8px 0 2px;display:flex;align-items:center;gap:5px}
 .item{display:flex;align-items:center;gap:5px;padding:1px 0 1px 14px;cursor:pointer}
 .item.nodata{color:#aaa}
 .count{color:#666;margin-top:6px}
</style></head><body>
<h2>Did the Big Mac price keep up with inflation?</h2>
<p class="sub">Each circle is a country, measured from its first year in the data.
<b>Position</b>: how much prices in general rose (→) vs. how much the Big Mac price rose (↑).
Circles <b>above the dashed line</b> got more expensive than inflation explains.
<b>Colour</b>: local currency against the US dollar __CURTXT__
(<span style="color:#b2182b;font-weight:600">red = weakened</span>,
<span style="color:#2166ac;font-weight:600">blue = strengthened</span>).
<b>Size</b>: GDP per capita (bigger = richer).</p>
<div class="wrap">
 <div>
  <div id="chart"></div>
  <div class="controls">
   <button id="play">▶ Play</button>
   <span>Year <input type="range" id="year"> <span id="yearLbl"></span></span>
   <button id="zMain" class="on">Main group</button><button id="zAll">Show all</button>
  </div>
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
const FRAMES = __FRAMES__, META = __META__, REGIONS = __REGIONS__;
const CLIP = __CLIP__, GDP_MAX = __GDPMAX__, MAX_D = __MAXD__, CURTXT = "__CURTXT__";
const SCALE = [[0,'#b2182b'],[0.25,'#ef8a62'],[0.5,'#f7f7f7'],[0.75,'#67a9cf'],[1,'#2166ac']];
const YEARS = Object.keys(FRAMES).map(Number).sort((a,b)=>a-b);
const selected = new Set(Object.keys(META));
let year = YEARS[YEARS.length-1], zoomAll = false, timer = null;

// fixed axis ranges (all countries, all years) so circles move smoothly
const allv = Object.values(FRAMES).flat().flatMap(p=>[p.x,p.y]).sort((a,b)=>a-b);
const LO = allv[0]*0.85, HI_ALL = allv[allv.length-1]*1.2, HI_MAIN = allv[Math.floor(allv.length*0.95)]*1.3;
const diam = g => g===null ? 9 : MAX_D*Math.sqrt(g/GDP_MAX);
function ticks(r){
  const c = (r[1]-r[0] > 1.3) ? [0.5,1,2,5,10,20,50,100,200,500,1000] : [0.5,0.7,0.8,0.9,1,1.2,1.5,2,3,5,10,20,50];
  const v = c.filter(x=>Math.log10(x)>=r[0]-0.01 && Math.log10(x)<=r[1]+0.01);
  return {tickvals:v, ticktext:v.map(x=>'×'+x)};
}
const fmtCur = v => v===null ? 'no data' : (v>0?'+':'')+v.toFixed(1)+'% '+(v<0?'(weakened)':v>0?'(strengthened)':'(no change)');
const fmtGdp = v => v===null ? 'no data' : '$'+Math.round(v).toLocaleString('en-US');

function draw(){
  let pts = (FRAMES[year]||[]).filter(p=>selected.has(p.iso));
  pts = pts.slice().sort((a,b)=>(b.gdp??0)-(a.gdp??0));          // big circles first, small on top
  const w = pts.filter(p=>p.cur!==null), nw = pts.filter(p=>p.cur===null);
  const r = [Math.log10(LO), Math.log10(zoomAll?HI_ALL:HI_MAIN)], tk = ticks(r);
  const hov = p => `<b>${META[p.iso].name}</b> (since ${META[p.iso].base})<br>`+
    `Prices in general: ×${p.x.toFixed(2)}<br>Big Mac price: ×${p.y.toFixed(2)}<br>`+
    `Big Mac vs. inflation: ${((p.y/p.x-1)*100).toFixed(0)}%<br>`+
    `Currency vs. USD (${CURTXT}): ${fmtCur(p.cur)}<br>GDP per capita: ${fmtGdp(p.gdp)}`;
  const ref = [5000,20000,60000];
  const labels = selected.size <= 10;                               // names only when few countries
  const lbl = arr => labels ? arr.map(p=>META[p.iso].name) : [];
  const traces = [
    {x:[LO,HI_ALL], y:[LO,HI_ALL], mode:'lines', hoverinfo:'skip', name:'Price rose exactly like inflation',
     line:{color:'#888',dash:'dash',width:1.5}},
    {x:w.map(p=>p.x), y:w.map(p=>p.y), mode:labels?'markers+text':'markers', text:lbl(w), textposition:'top center',
     textfont:{size:11,color:'#333'}, showlegend:false, hoverinfo:'text', hovertext:w.map(hov),
     marker:{size:w.map(p=>diam(p.gdp)), color:w.map(p=>Math.max(-CLIP,Math.min(CLIP,p.cur))),
       cmin:-CLIP, cmax:CLIP, colorscale:SCALE, opacity:0.9, line:{width:1,color:'#555'},
       colorbar:{title:{text:`Local currency<br>vs. US dollar<br><span style="font-size:11px">(${CURTXT})</span>`,side:'top'},
         len:0.45, y:0.76, x:0.8, tickvals:[-CLIP,-CLIP/2,0,CLIP/2,CLIP],
         ticktext:[`≤−${CLIP}% weakened`,`−${CLIP/2}%`,'0',`+${CLIP/2}%`,`≥+${CLIP}% strengthened`]}}},
    {x:nw.map(p=>p.x), y:nw.map(p=>p.y), mode:labels?'markers+text':'markers', text:lbl(nw), textposition:'top center',
     textfont:{size:11,color:'#333'}, name:'No currency data', hoverinfo:'text',
     hovertext:nw.map(hov), marker:{size:nw.map(p=>diam(p.gdp)), color:'#fff', line:{width:1.5,color:'#aaa'}}},
    {x:[0,0,0], y:[2,1,0], xaxis:'x2', yaxis:'y2', mode:'markers+text', hoverinfo:'skip', showlegend:false,
     text:ref.map(v=>'  $'+v/1000+'K'), textposition:'middle right',
     marker:{size:ref.map(diam), color:'#e6e6e6', line:{width:1,color:'#555'}}}
  ];
  const layout = {
    margin:{t:20,r:10,b:60,l:70}, plot_bgcolor:'#fcfcfc', paper_bgcolor:'#fff', hovermode:'closest', font:{size:12},
    showlegend:true, legend:{x:0.8,y:0.42,yanchor:'top'},
    xaxis:{domain:[0,0.74], type:'log', range:r, gridcolor:'#eee', zeroline:false,
           title:'Prices in general rose by (cumulative inflation, log)', ...tk},
    yaxis:{type:'log', range:r, gridcolor:'#eee', zeroline:false, title:'Big Mac price rose by (log)',
           scaleanchor:'x', scaleratio:1, ...tk},
    xaxis2:{domain:[0.83,1], range:[-0.5,2], visible:false, fixedrange:true},
    yaxis2:{domain:[0.02,0.24], range:[-0.6,2.6], visible:false, fixedrange:true},
    annotations:[
      {xref:'paper',yref:'paper',x:0.01,y:0.99,xanchor:'left',showarrow:false,
       text:'↖ Big Mac rose faster than inflation',font:{color:'#666',size:12}},
      {xref:'paper',yref:'paper',x:0.73,y:0.01,xanchor:'right',showarrow:false,
       text:'Big Mac rose slower than inflation ↘',font:{color:'#666',size:12}},
      {xref:'paper',yref:'paper',x:0.83,y:0.27,xanchor:'left',showarrow:false,align:'left',
       text:'<b>Circle size</b><br>GDP per capita'}]
  };
  Plotly.react('chart', traces, layout, {displaylogo:false});
  const off = pts.filter(p => Math.log10(Math.max(p.x,p.y)) > r[1]).map(p=>META[p.iso].name);
  document.getElementById('count').innerHTML =
    `${selected.size} of ${Object.keys(META).length} countries selected · ${pts.length} have data in ${year}` +
    (off.length ? `<br><span style="color:#b2182b">Outside the view: ${off.join(', ')} — press “Show all”</span>` : '');
}

// ---------- country list
const list = document.getElementById('list');
function buildList(){
  list.innerHTML = '';
  const q = document.getElementById('search').value.trim().toLowerCase();
  REGIONS.forEach(reg => {
    const isos = Object.keys(META).filter(i => META[i].region===reg && META[i].name.toLowerCase().includes(q));
    if (!isos.length) return;
    const head = document.createElement('label'); head.className = 'region';
    const rc = document.createElement('input'); rc.type = 'checkbox';
    const n = isos.filter(i=>selected.has(i)).length;
    rc.checked = n === isos.length; rc.indeterminate = n>0 && n<isos.length;
    rc.onchange = () => { isos.forEach(i => rc.checked ? selected.add(i) : selected.delete(i)); buildList(); draw(); };
    head.append(rc, `${reg} (${isos.length})`); list.append(head);
    isos.forEach(i => {
      const row = document.createElement('label'); row.className = 'item';
      if (!(FRAMES[year]||[]).some(p=>p.iso===i)) { row.classList.add('nodata'); row.title = `No data in ${year}`; }
      const cb = document.createElement('input'); cb.type = 'checkbox'; cb.checked = selected.has(i);
      cb.onchange = () => { cb.checked ? selected.add(i) : selected.delete(i); buildList(); draw(); };
      row.append(cb, META[i].name); list.append(row);
    });
  });
}
document.getElementById('search').oninput = buildList;
document.getElementById('all').onclick  = () => { Object.keys(META).forEach(i=>selected.add(i)); buildList(); draw(); };
document.getElementById('none').onclick = () => { selected.clear(); buildList(); draw(); };

// ---------- year slider, play, zoom
const slider = document.getElementById('year');
slider.min = YEARS[0]; slider.max = YEARS[YEARS.length-1]; slider.step = 1;
function setYear(y){ year = +y; slider.value = y; document.getElementById('yearLbl').textContent = y; buildList(); draw(); }
slider.oninput = e => { stop(); setYear(e.target.value); };
function stop(){ clearInterval(timer); timer = null; document.getElementById('play').textContent = '▶ Play'; }
document.getElementById('play').onclick = () => {
  if (timer) return stop();
  let i = year >= YEARS[YEARS.length-1] ? 0 : YEARS.indexOf(year);
  document.getElementById('play').textContent = '❚❚ Pause'; setYear(YEARS[i]);
  timer = setInterval(() => { i++; if (i >= YEARS.length) return stop(); setYear(YEARS[i]); }, 700);
};
function zoom(all){ zoomAll = all; document.getElementById('zMain').className = all?'':'on';
                    document.getElementById('zAll').className = all?'on':''; draw(); }
document.getElementById('zMain').onclick = () => zoom(false);
document.getElementById('zAll').onclick  = () => zoom(true);
setYear(year);
</script></body></html>"""

cur_txt = 'vs. previous year' if CURRENCY_MODE == 'yoy' else 'since first year'
page = (HTML.replace('__FRAMES__', json.dumps(frames))
            .replace('__META__', json.dumps(meta, ensure_ascii=False))
            .replace('__REGIONS__', json.dumps(regions))
            .replace('__CLIP__', str(CLIP)).replace('__GDPMAX__', str(gdp_max))
            .replace('__MAXD__', str(MAX_D)).replace('__CURTXT__', cur_txt))
with open(out_html, 'w', encoding='utf-8') as f:
    f.write(page)
print('Saved:', out_html)
if '--no-open' not in sys.argv:
    webbrowser.open('file://' + out_html)
