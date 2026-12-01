"""
Task 1 - Work time to afford one Big Mac (interactive).

* Bar chart: minutes of work at the average wage needed for one Big Mac, burger at the end of each bar.
* Choose countries (search / select all / clear), year slider + Play to run through the years.
* "How many Big Macs can my work buy?" - enter the minutes you worked, pick a country,
  and see how many burgers that work time buys there (and in the other selected countries).

Reads bigmac_clean.csv (same folder), writes task1_work_minutes.html next to it.
"""
import base64
import json
import webbrowser
from pathlib import Path

import pandas as pd
from plotly.offline import get_plotlyjs

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "data" / "processed" / "bigmac_clean.csv"
OUTPUT = HERE / "task1_work_minutes.html"
MIN_COUNTRIES_PER_YEAR = 5
DEFAULT_YEAR = 2020
DEFAULT_COUNTRIES = ["Denmark", "Ireland", "Qatar", "Germany", "Lithuania", "Latvia",
                     "Chile", "Mexico", "China", "Jordan", "Vietnam", "Pakistan"]

# ---------------------------------------------------------------- data
df = pd.read_csv(SOURCE, parse_dates=["date"])

# South Africa 2016-2017: wrong hourly wage in the source (ILO) -> missing
bad_sa = (df["name"] == "South Africa") & df["date"].between("2016-01-01", "2017-07-01")
df.loc[bad_sa, ["hourly_wage", "minutes_work_avg_wage"]] = pd.NA

# one reading per country per year (last of the year) - dates are not aligned across countries
panel = (df.sort_values("date")
           .groupby(["iso_a3", "year"], as_index=False)
           .last()
           .dropna(subset=["minutes_work_avg_wage"]))

counts = panel.groupby("year")["name"].nunique()
years = sorted(int(y) for y in counts[counts >= MIN_COUNTRIES_PER_YEAR].index)
panel = panel[panel["year"].isin(years)]

data = {int(y): {r["name"]: round(float(r["minutes_work_avg_wage"]), 2) for _, r in g.iterrows()}
        for y, g in panel.groupby("year")}
countries = sorted(panel["name"].unique())
defaults = [c for c in DEFAULT_COUNTRIES if c in countries] or countries[:10]
default_year = DEFAULT_YEAR if DEFAULT_YEAR in years else years[-1]

# ---------------------------------------------------------------- burger icon (vector)
BURGER_SVG = """<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 56'>
<g stroke='#3b2414' stroke-width='2' stroke-linejoin='round'>
<path d='M6 24 C6 6 58 6 58 24 Z' fill='#E8B165'/>
<path d='M4 27 Q10 23 16 27 T28 27 T40 27 T52 27 T60 27 L60 31 L4 31 Z' fill='#6FAE4A'/>
<rect x='5' y='30' width='54' height='5' rx='2' fill='#D94B37'/>
<rect x='4' y='34' width='56' height='9' rx='4' fill='#6B3A1F'/>
<path d='M7 43 H57 Q57 52 48 52 H16 Q7 52 7 43 Z' fill='#D89A54'/>
</g>
<g fill='#FFF6DA'>
<ellipse cx='20' cy='16' rx='1.8' ry='1.1'/><ellipse cx='30' cy='12' rx='1.8' ry='1.1'/>
<ellipse cx='40' cy='14' rx='1.8' ry='1.1'/><ellipse cx='26' cy='20' rx='1.8' ry='1.1'/>
<ellipse cx='36' cy='19' rx='1.8' ry='1.1'/><ellipse cx='47' cy='19' rx='1.8' ry='1.1'/>
<ellipse cx='15' cy='21' rx='1.8' ry='1.1'/>
</g></svg>"""
BURGER_URI = "data:image/svg+xml;base64," + base64.b64encode(BURGER_SVG.encode()).decode()

# ---------------------------------------------------------------- page
html = r"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Work time to afford one Big Mac</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#f5f7fa;color:#243448;font:14px Arial,sans-serif}
main{max-width:1180px;margin:18px auto;padding:0 16px}
h1{font-size:25px;margin:0 0 6px;color:#1B5E20;text-align:center}
.sub{margin:0 0 14px;color:#596779;text-align:center}
.layout{display:grid;grid-template-columns:215px minmax(0,1fr);gap:15px;align-items:start}
aside,.panel,.calc{background:#fff;border:1px solid #dce2e8;border-radius:9px;padding:13px}
aside{position:sticky;top:12px}
#countries{max-height:420px;overflow:auto;margin-top:8px}
#countries label{display:block;padding:4px 0;cursor:pointer}
#countries label[hidden]{display:none}
input[type=search]{width:100%;padding:8px;border:1px solid #cbd4df;border-radius:5px;margin:9px 0 6px}
input[type=checkbox]{accent-color:#2E7D32}
button{background:#fff;border:1px solid #cbd4df;border-radius:5px;padding:5px 9px;cursor:pointer;margin:2px;font:inherit}
button:hover{background:#edf2f7}
.panel{min-width:0}
#chart{width:100%;min-width:0}
.controls{display:flex;flex-wrap:wrap;align-items:center;gap:10px;margin-bottom:4px}
.scale{font-size:13px;color:#596779;display:flex;align-items:center;gap:5px}
.controls input[type=range]{flex:1;min-width:160px;accent-color:#2E7D32}
#yearLabel{font-weight:bold;font-size:16px;min-width:44px}
.note{font-size:12px;color:#657384;margin:6px 0 0}
#count{font-size:12px;color:#657384;margin-top:6px}
.calc{margin-top:15px}
.burgerBtn{display:flex;align-items:center;gap:10px;font-size:16px;font-weight:bold;color:#1B5E20;padding:8px 14px;border:2px solid #66BB6A;border-radius:10px}
.burgerBtn img{width:42px;height:37px}
#calcBody{margin-top:14px}
#calcBody[hidden]{display:none}
.row{display:flex;flex-wrap:wrap;gap:16px;align-items:center;font-size:15px}
.row input,.row select{font:inherit;padding:6px 8px;border:1px solid #cbd4df;border-radius:5px}
.row input{width:100px}
#err{color:#c62828;font-size:13px;min-height:16px;margin-top:4px}
#calcResult{font-size:18px;margin:12px 0 8px}
#calcResult b{font-size:26px;color:#1B5E20}
#burgerRow{display:flex;flex-wrap:wrap;gap:4px;align-items:center;min-height:40px}
#burgerRow img{width:44px;height:38px}
.part{display:inline-block;width:44px;height:38px;overflow:hidden}
.part div{height:38px;overflow:hidden}
#compare{margin-top:14px;display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:6px 18px}
#compare div{display:flex;justify-content:space-between;border-bottom:1px solid #eef1f4;padding:3px 0}
#compare .me{font-weight:bold;color:#1B5E20}
@media(max-width:700px){.layout{grid-template-columns:1fr}aside{position:static}#countries{max-height:160px}}
</style><script>__PLOTLY__</script></head><body><main>
<h1 id="title">Work Time to Afford One Big Mac</h1>
<p class="sub">Minutes of work at the average hourly wage needed to buy one Big Mac</p>
<div class="layout">
 <aside>
  <strong>Select countries</strong>
  <input id="search" type="search" placeholder="Search countries" aria-label="Search countries">
  <div><button id="all">Select all</button><button id="clear">Clear</button><button id="reset">Reset</button></div>
  <div id="countries"></div>
  <p id="count"></p>
 </aside>
 <section class="panel">
  <div class="controls">
   <button id="play">&#9654; Play</button>
   <span>Year</span><input id="year" type="range" min="0" step="1" aria-label="Year">
   <span id="yearLabel"></span>
   <label class="scale"><input type="checkbox" id="fixed" checked> Same scale for all years</label>
  </div>
  <div id="chart"></div>
  <p id="missing" class="note"></p>
  <p class="note">With "Same scale for all years" on, bar lengths can be compared across years; turn it off to fit the scale to the current year.
  Wage data: OECD / ILO. Countries without wage data for a year are listed above the source note.</p>
 </section>
</div>
<section class="calc">
 <button id="calcToggle" class="burgerBtn"><img alt="" src="__BURGER__">How many Big Macs can my work buy?</button>
 <div id="calcBody" hidden>
  <div class="row">
   <label>I worked <input id="mins" type="number" min="1" step="10" value="200"> minutes</label>
   <label>in <select id="calcCountry"></select></label>
  </div>
  <div id="err"></div>
  <div id="calcResult"></div>
  <div id="burgerRow"></div>
  <div id="compare"></div>
  <p class="note">Based on the average hourly wage in each country and year. Switch countries or move the year slider to compare.</p>
 </div>
</section>
</main>
<script>
const DATA=__DATA__, YEARS=__YEARS__, COUNTRIES=__COUNTRIES__, DEFAULTS=__DEFAULTS__, BURGER="__BURGER__";
const selected=new Set(DEFAULTS);
const slider=document.getElementById('year');
slider.max=YEARS.length-1; slider.value=YEARS.indexOf(__DEFAULT_YEAR__);
const list=document.getElementById('countries');
for(const c of COUNTRIES){
  const l=document.createElement('label'), cb=document.createElement('input');
  cb.type='checkbox'; cb.checked=selected.has(c); cb.dataset.country=c;
  cb.onchange=()=>{cb.checked?selected.add(c):selected.delete(c); draw()};
  l.append(cb,document.createTextNode(' '+c)); list.append(l);
}
function sync(){for(const cb of list.querySelectorAll('input'))cb.checked=selected.has(cb.dataset.country); draw()}
document.getElementById('search').oninput=e=>{const q=e.target.value.toLowerCase();for(const l of list.children)l.hidden=!l.textContent.toLowerCase().includes(q)};
document.getElementById('all').onclick=()=>{COUNTRIES.forEach(c=>selected.add(c)); sync()};
document.getElementById('clear').onclick=()=>{selected.clear(); sync()};
document.getElementById('reset').onclick=()=>{selected.clear(); DEFAULTS.forEach(c=>selected.add(c)); sync()};

const year=()=>YEARS[+slider.value];
function xMax(rows){
  let m=0;
  if(document.getElementById('fixed').checked){for(const y of YEARS)for(const c of selected){const v=DATA[y][c]; if(v!=null&&v>m)m=v}}
  else{for(const r of rows)m=Math.max(m,r.v)}
  return Math.max(10,m*1.22);            // room for the burger + label after the longest bar
}
document.getElementById('fixed').onchange=()=>draw();
function draw(){
  const y=year(); document.getElementById('yearLabel').textContent=y;
  document.getElementById('title').textContent='Work Time to Afford One Big Mac, by Country ('+y+')';
  document.getElementById('count').textContent=selected.size+' selected / '+COUNTRIES.length+' available';
  const rows=[...selected].filter(c=>DATA[y][c]!=null).map(c=>({c,v:DATA[y][c]})).sort((a,b)=>a.v-b.v);
  const missing=[...selected].filter(c=>DATA[y][c]==null).sort();
  document.getElementById('missing').textContent=missing.length?('No wage data for '+y+': '+missing.join(', ')):'';
  const chart=document.getElementById('chart');
  if(!rows.length){Plotly.purge(chart); chart.innerHTML='<p class="note">Select countries with data for this year.</p>'; updateCalc(); return}
  if(chart.querySelector('p'))chart.innerHTML='';
  const X=xMax(rows), idx=rows.map((r,i)=>i);
  const trace={type:'bar',orientation:'h',x:rows.map(r=>r.v),y:idx,width:0.5,marker:{color:'#66BB6A'},
    customdata:rows.map(r=>r.c),hovertemplate:'<b>%{customdata}</b><br>%{x:.1f} minutes of work<extra></extra>'};
  const layout={
    height:Math.max(260,90+46*rows.length),margin:{l:20,r:20,t:10,b:55},
    paper_bgcolor:'white',plot_bgcolor:'white',font:{family:'Arial',color:'#243448'},showlegend:false,
    xaxis:{range:[0,X],title:{text:'Work minutes required for one Big Mac'},gridcolor:'#eef1f4',zeroline:false,fixedrange:true},
    yaxis:{tickvals:idx,ticktext:rows.map(r=>'<b>'+r.c+'</b>'),autorange:'reversed',fixedrange:true,tickfont:{size:13},
           ticks:'outside',ticklen:12,tickcolor:'rgba(0,0,0,0)',automargin:true},
    images:rows.map((r,i)=>({source:BURGER,xref:'x',yref:'y',x:r.v+X*0.004,y:i,sizex:X*0.05,sizey:0.85,
      xanchor:'left',yanchor:'middle',sizing:'contain',layer:'above'})),
    annotations:rows.map((r,i)=>({x:r.v+X*0.062,y:i,xanchor:'left',text:Math.round(r.v)+' min',showarrow:false,font:{color:'#7a7a7a',size:13}}))
  };
  Plotly.react(chart,[trace],layout,{displaylogo:false,responsive:true});
  updateCalc();
}
slider.oninput=draw;

let timer=null; const playBtn=document.getElementById('play');
function stop(){clearInterval(timer); timer=null; playBtn.innerHTML='&#9654; Play'}
playBtn.onclick=()=>{
  if(timer){stop(); return}
  if(+slider.value>=YEARS.length-1)slider.value=0;
  playBtn.innerHTML='&#10074;&#10074; Pause'; draw();
  timer=setInterval(()=>{if(+slider.value>=YEARS.length-1){stop(); return} slider.value=+slider.value+1; draw()},1200);
};

// ------------------------------------------------ "How many Big Macs can my work buy?"
const calcBody=document.getElementById('calcBody'), sel=document.getElementById('calcCountry'), minsIn=document.getElementById('mins');
document.getElementById('calcToggle').onclick=()=>{calcBody.hidden=!calcBody.hidden; updateCalc()};
minsIn.oninput=updateCalc; sel.onchange=updateCalc;
const MAX_ICONS=30;
const one=v=>(Math.floor(v*10+1e-9)/10).toFixed(1);   // always round DOWN (10.99 -> 10.9)
function burgerImg(){const i=document.createElement('img'); i.src=BURGER; i.alt=''; return i}
function updateCalc(){
  if(calcBody.hidden)return;
  const y=year(), avail=COUNTRIES.filter(c=>DATA[y][c]!=null), prev=sel.value;
  sel.innerHTML=''; for(const c of avail){const o=document.createElement('option'); o.value=o.textContent=c; sel.append(o)}
  const firstSel=[...selected].find(c=>DATA[y][c]!=null);
  sel.value=avail.includes(prev)?prev:(firstSel||avail[0]||'');
  const err=document.getElementById('err'), res=document.getElementById('calcResult'), row=document.getElementById('burgerRow'), cmp=document.getElementById('compare');
  const m=parseFloat(minsIn.value);
  row.innerHTML=''; cmp.innerHTML='';
  if(!(m>0)){err.textContent='Enter the number of minutes you worked (more than 0).'; res.innerHTML=''; return}
  err.textContent='';
  if(!sel.value){res.textContent='No wage data for '+y+'.'; return}
  const per=DATA[y][sel.value], n=m/per;
  res.innerHTML=m+' minutes of work in '+sel.value+' ('+y+') buys <b>'+Math.floor(n)+'</b> Big Mac'+(Math.floor(n)===1?'':'s')+
    ' <span class="note">(1 Big Mac = '+per.toFixed(0)+' min)</span>';
  const full=Math.floor(n), shown=Math.min(full,MAX_ICONS), frac=n-full;
  for(let i=0;i<shown;i++)row.append(burgerImg());
  if(full>MAX_ICONS){const t=document.createElement('span'); t.className='note'; t.textContent=' + '+(full-MAX_ICONS)+' more'; row.append(t)}
  if(full===0){const t=document.createElement('span'); t.className='note'; t.textContent='Not enough for one Big Mac'; row.append(t)}
  const others=[...selected].filter(c=>DATA[y][c]!=null).map(c=>({c,n:m/DATA[y][c]})).sort((a,b)=>b.n-a.n);
  for(const o of others){const d=document.createElement('div'); if(o.c===sel.value)d.className='me';
    d.innerHTML='<span>'+o.c+'</span><span><b>'+Math.floor(o.n)+'</b> Big Mac'+(Math.floor(o.n)===1?'':'s')+'</span>'; cmp.append(d)}
}
draw();
</script></body></html>"""

html = (html.replace("__PLOTLY__", get_plotlyjs())
            .replace("__BURGER__", BURGER_URI)
            .replace("__DATA__", json.dumps(data))
            .replace("__YEARS__", json.dumps(years))
            .replace("__COUNTRIES__", json.dumps(countries))
            .replace("__DEFAULTS__", json.dumps(defaults))
            .replace("__DEFAULT_YEAR__", str(default_year)))
OUTPUT.write_text(html, encoding="utf-8")
print(f"Created {OUTPUT.name}: {len(countries)} countries, years {years[0]}-{years[-1]}")

if __name__ == "__main__":
    webbrowser.open(OUTPUT.as_uri())
