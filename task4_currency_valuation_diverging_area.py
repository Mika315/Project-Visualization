"""Generate an offline interactive small-multiples currency valuation chart.
Each country is shown only over its observed measurement dates by default,
so missing early years do not create large empty gaps.
"""
from pathlib import Path
import json
import pandas as pd
from plotly.offline import get_plotlyjs

HERE = Path(__file__).resolve().parent
SOURCE = HERE / 'data' / 'processed' / 'bigmac_clean.csv'
OUTPUT = HERE / 'task4_currency_valuation_diverging_area.html'

# Load and prepare
raw = pd.read_csv(SOURCE)
raw['date'] = pd.to_datetime(raw['date'], errors='coerce')
raw['USD_adjusted'] = pd.to_numeric(raw['USD_adjusted'], errors='coerce') * 100
raw = raw.dropna(subset=['name', 'date'])

# Build per-country observed series only (no forced reindexing to all dates)
data = {}
for name, group in raw.sort_values('date').groupby('name'):
    g = group[['date', 'USD_adjusted']].drop_duplicates('date').sort_values('date')
    g = g.dropna(subset=['USD_adjusted'])
    if len(g) < 2:
        continue
    data[name] = {
        'dates': [d.strftime('%Y-%m-%d') for d in g['date']],
        'values': [round(float(v), 5) for v in g['USD_adjusted']]
    }

all_values = [v for series in data.values() for v in series['values']]
global_bound = max(25, int((max(abs(v) for v in all_values) + 24.999) // 25) * 25)

html = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Currency valuation over time</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#f5f7fa;color:#243448;font:14px Arial,sans-serif}
main{max-width:1140px;margin:18px auto;padding:0 16px}
h1{font-size:25px;margin:0 0 7px}
p{margin:5px 0 14px;color:#596779}
.layout{display:grid;grid-template-columns:205px minmax(0,1fr);gap:15px;align-items:start}
aside,.panel{background:white;border:1px solid #dce2e8;border-radius:9px;padding:13px}
#countries{max-height:310px;overflow:auto;margin-top:10px}
label{display:block;padding:5px 0;cursor:pointer}
input[type=checkbox]{accent-color:#335c81}
input[type=search]{width:100%;padding:8px;border:1px solid #cbd4df;border-radius:5px;margin:9px 0}
button{background:white;border:1px solid #cbd4df;border-radius:5px;padding:5px 8px;cursor:pointer;margin:2px}
button:hover{background:#edf2f7}
.legend{display:flex;gap:17px;flex-wrap:wrap;font-size:12px;margin:3px 0 10px}
.swatch{display:inline-block;width:13px;height:11px;margin-right:5px;vertical-align:middle}
.panel{min-width:0}
#chart{width:100%;min-width:0}
aside{position:sticky;top:12px}
#countries label[hidden]{display:none}
.country-chart{height:260px;width:100%;min-width:0}
.note{font-size:11px;color:#657384;line-height:1.5;margin:9px 0 0}
#count{font-size:12px;color:#657384}
@media(max-width:650px){aside{position:static}.layout{grid-template-columns:1fr} #countries{max-height:145px}}
</style><script>__PLOTLY__</script></head><body><main><h1>Currency valuation over time</h1><p>GDP-adjusted Big Mac Index | Percentage above or below the implied fair value against the US dollar</p><div class="layout"><aside><strong>Select countries</strong><input id="search" type="search" placeholder="Search countries" aria-label="Search countries"><div><button id="clear">Clear all</button><button id="reset">Reset</button></div><div id="countries"></div><p id="count"></p><hr><label><input type="checkbox" id="fixed"> Use full dataset scale</label><label><input type="checkbox" id="individual" checked> Fit Y-axis to each country</label><p class="note">Individual scales reveal small changes. Turn off to compare selected countries on a common scale.</p><label><input type="checkbox" id="history"> Show full history</label><label><input type="checkbox" id="markers"> Show observation circles</label><p class="note">Each country has its own time axis. By default, show the latest measurement period after any gap longer than three years. Enable full history to include earlier observations.</p></aside><section class="panel"><div class="legend"><span><i class="swatch" style="background:#d38a67"></i>Overvalued (+)</span><span><i class="swatch" style="background:#79afd3"></i>Undervalued (−)</span><span>— Zero = parity</span></div><div id="chart"></div><p class="note">Source: bigmac_clean.csv · USD_adjusted × 100. Each panel has its own date range. Countries with fewer than two valid observations are excluded. Individual Y-axis scales are enabled by default; disable them for magnitude comparisons. Earlier observations before a gap longer than three years are hidden by default; enable full history to restore them. Lines interpolate between observations; they are not additional measurements.</p></section></div></main>
<script>
const fullData=__DATA__;
let data=fullData;
function choosePeriods(){
 const full=document.getElementById('history').checked;
 data=Object.fromEntries(Object.entries(fullData).map(([n,d])=>{let start=0;if(!full){for(let i=1;i<d.dates.length;i++){if(Date.parse(d.dates[i])-Date.parse(d.dates[i-1])>3*365.25*86400000)start=i;}}if(d.dates.length-start<2)start=0;return [n,{dates:d.dates.slice(start),values:d.values.slice(start)}]}));
}
const globalBound=__BOUND__;
const names=Object.keys(data).sort((a,b)=>a.localeCompare(b));
const defaults=['Israel','China','Argentina'].filter(n=>names.includes(n));
const selected=new Set(defaults);
const list=document.getElementById('countries');
for(const n of names){
  const label=document.createElement('label');
  const cb=document.createElement('input');
  cb.type='checkbox';
  cb.checked=selected.has(n);
  cb.dataset.country=n;
  cb.addEventListener('change',()=>{cb.checked?selected.add(n):selected.delete(n);draw()});
  label.append(cb,document.createTextNode(' '+n));
  list.append(label);
}
function sync(){for(const cb of list.querySelectorAll('input'))cb.checked=selected.has(cb.dataset.country);draw()}
document.getElementById('search').oninput=e=>{for(const l of list.children)l.hidden=!l.textContent.toLowerCase().includes(e.target.value.toLowerCase())};
document.getElementById('clear').onclick=()=>{selected.clear();sync()};
document.getElementById('reset').onclick=()=>{selected.clear();defaults.forEach(n=>selected.add(n));document.getElementById('fixed').checked=false;document.getElementById('individual').checked=true;document.getElementById('markers').checked=false;document.getElementById('history').checked=false;refreshPeriods();sync()};
document.getElementById('fixed').onchange=()=>{if(document.getElementById('fixed').checked)document.getElementById('individual').checked=false;draw()};document.getElementById('individual').onchange=()=>{if(document.getElementById('individual').checked)document.getElementById('fixed').checked=false;draw()};document.getElementById('markers').onchange=draw;

const panels=new Map();
function refreshPeriods(){choosePeriods();for(const entry of panels.values()){Plotly.purge(entry.el);entry.el.remove()}panels.clear();draw()}
document.getElementById('history').onchange=refreshPeriods;
function localBound(chosen){
  const vals=chosen.flatMap(n=>data[n].values);
  const mx=Math.max(0,...vals.map(v=>Math.abs(v)));
  return Math.max(25,Math.ceil(mx/25)*25);
}
function splitZeroCrossings(xVals,yVals){
  let x=[], y=[];
  for(let i=0;i<yVals.length;i++){
    const v=yVals[i];
    if(i>0 && yVals[i-1]!==null && v!==null && yVals[i-1]*v<0){
      const a=Date.parse(xVals[i-1]), b=Date.parse(xVals[i]);
      const t=a+(b-a)*(-yVals[i-1])/(v-yVals[i-1]);
      x.push(new Date(t).toISOString()); y.push(0);
    }
    x.push(xVals[i]); y.push(v);
  }
  return [x,y];
}
function paddedRange(xVals){
  if(xVals.length===1){
    const t=Date.parse(xVals[0]);
    return [new Date(t-183*86400000).toISOString(), new Date(t+183*86400000).toISOString()];
  }
  const start=Date.parse(xVals[0]), end=Date.parse(xVals[xVals.length-1]);
  const pad=0;
  return [new Date(start-pad).toISOString(), new Date(end+pad).toISOString()];
}
function tickStep(range){
  const years=(Date.parse(range[1])-Date.parse(range[0]))/(365.25*86400000);
  return years>20?'M60':years>10?'M36':years>5?'M24':'M12';
}
function draw(){
  const chosen=[...selected];
  document.getElementById('count').textContent=chosen.length+' selected / '+names.length+' available';
  const chart=document.getElementById('chart');
  const sharedBound=document.getElementById('fixed').checked?globalBound:localBound(chosen);
  const mode=document.getElementById('markers').checked?'lines+markers':'lines';

  for(const [n,entry] of panels){
    if(!selected.has(n)){
      Plotly.purge(entry.el); entry.el.remove(); panels.delete(n);
    }
  }

  let empty=document.getElementById('empty-chart');
  if(!chosen.length){
    if(!empty){empty=document.createElement('p');empty.id='empty-chart';empty.textContent='Select at least one country.';chart.append(empty)}
    return;
  }
  if(empty) empty.remove();

  for(const n of chosen){
    const xVals=data[n].dates;
    const yVals=data[n].values;
    const bound=document.getElementById('individual').checked?Math.max(5,Math.ceil(Math.max(...yVals.map(Math.abs))*1.12/5)*5):sharedBound;
    const range=paddedRange(xVals);
    let entry=panels.get(n);
    if(entry){
      if(entry.bound!==bound){entry.bound=bound; Plotly.relayout(entry.el, {'yaxis.range':[-bound,bound]});}
      if(entry.mode!==mode){entry.mode=mode; Plotly.restyle(entry.el, {mode:mode}, [entry.lineIndex]);}
      continue;
    }

    const el=document.createElement('div');
    el.className='country-chart';
    chart.append(el);

    const traces=[];
    const [xFilled,yFilled]=splitZeroCrossings(xVals,yVals);
    for(const sign of [1,-1]){
      traces.push({
        x:xFilled,
        y:yFilled.map(v=>sign>0?Math.max(0,v):Math.min(0,v)),
        type:'scatter',
        mode:'lines',
        line:{width:0},
        fill:'tozeroy',
        fillcolor:sign>0?'rgba(211,138,103,0.78)':'rgba(121,175,211,0.78)',
        hoverinfo:'skip',
        showlegend:false
      });
    }

    traces.push({
      x:xVals,
      y:yVals,
      type:'scatter',
      mode:mode,
      marker:{size:5,color:'#34495e'},
      line:{color:'#34495e',width:4},
      connectgaps:false,
      name:n,
      hovertemplate:'<b>'+n+'</b><br>%{x|%b %Y}<br>Valuation: %{y:+.2f}%<extra></extra>'
    });

    const layout={
      height:260,
      autosize:true,
      margin:{l:62,r:18,t:32,b:35},
      title:{text:n,x:0.08,font:{size:14}},
      paper_bgcolor:'white',
      plot_bgcolor:'white',
      showlegend:false,
      hovermode:'closest',
      font:{family:'Arial',size:12,color:'#243448'},
      xaxis:{
        type:'date',
        range:range,
        tickformat:'%Y',
        dtick:tickStep(range),
        gridcolor:'#edf0f3',
        fixedrange:true
      },
      yaxis:{
        range:[-bound,bound],
        ticksuffix:'%',
        nticks:5,
        gridcolor:'#e9edf1',
        zeroline:true,
        zerolinecolor:'#596779',
        zerolinewidth:1.3,
        fixedrange:true
      }
    };

    panels.set(n,{el,bound,mode,lineIndex:2});
    Plotly.newPlot(el,traces,layout,{responsive:true,displaylogo:false,toImageButtonOptions:{format:'png',filename:'currency_valuation_'+n,scale:2}});
  }
}
choosePeriods();draw();
</script></body></html>'''

html = html.replace('__PLOTLY__', get_plotlyjs())
html = html.replace('__DATA__', json.dumps(data, ensure_ascii=True, allow_nan=False))
html = html.replace('__BOUND__', str(global_bound))
OUTPUT.write_text(html, encoding='utf-8')
print(f'Created {OUTPUT.name}: {len(data)} countries')
