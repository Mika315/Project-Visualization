"""Task 3 alternative: aligned ranked bars. Run beside bigmac_clean.csv."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from plotly.offline import get_plotlyjs

HERE=Path(__file__).resolve().parent
raw=pd.read_csv(HERE/'data'/'processed'/'bigmac_clean.csv')
# Match the original alternative's preparation and base years.
raw=raw[(raw.iso_a3!='VEN') & ~((raw.iso_a3=='SAU') & (raw.year==2004))]
yearly=raw.groupby(['iso_a3','name','region','year'],as_index=False).agg(local_price=('local_price','mean'),dollar_ex=('dollar_ex','mean'),cpi_inflation_pct=('cpi_inflation_pct','first'),gdp=('gdp_per_capita','first')).sort_values(['iso_a3','year'])
prev=yearly.groupby('iso_a3').dollar_ex.shift(); py=yearly.groupby('iso_a3').year.shift()
yearly['currency']=np.where(py==yearly.year-1,(prev/yearly.dollar_ex-1)*100,np.nan)
parts=[]
for _,g in yearly.dropna(subset=['cpi_inflation_pct']).groupby('iso_a3'):
    run=(g.year.diff()!=1).cumsum(); g=g[run==run.value_counts().idxmax()].copy()
    if len(g)<5: continue
    g['base']=int(g.year.iloc[0]); growth=1+g.cpi_inflation_pct/100; growth.iloc[0]=1
    g['inflation']=growth.cumprod(); g['price']=g.local_price/g.local_price.iloc[0]
    g['gap']=(g.price/g.inflation-1)*100
    parts.append(g[(g.year>g.base)&(g.year>=2005)])
d=pd.concat(parts,ignore_index=True); d=d[np.isfinite(d.gap)&(d.inflation>0)&(d.price>0)].copy()
def val(v): return round(float(v),5) if pd.notna(v) and np.isfinite(v) else None
frames={int(y):[dict(name=r.name,region=r.region,base=int(r.base),gap=val(r.gap),gdp=val(r.gdp),currency=val(r.currency),price=val(r.price),inflation=val(r.inflation)) for r in f.itertuples()] for y,f in d.groupby('year')}
DEFAULT=['Uruguay','Japan','United States','Brazil','China','Argentina','Switzerland','Israel','Ukraine','Indonesia']
html='''<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Big Mac vs inflation | ranked comparison</title><script>__PLOTLY__</script><style>
*{box-sizing:border-box}body{font:14px Arial,sans-serif;color:#243448;background:#f5f7fa;margin:0}main{max-width:1250px;margin:22px auto;padding:0 16px}h1{font-size:25px;margin:0 0 8px}p{color:#566578;line-height:1.5} .layout{display:grid;grid-template-columns:210px minmax(0,1fr);gap:14px}aside,section{background:white;border:1px solid #dde3ea;border-radius:8px;padding:12px;min-width:0}aside{align-self:start;position:sticky;top:10px}#list{max-height:390px;overflow:auto}label{display:block;padding:5px 0}label[hidden]{display:none}input[type=search]{width:100%;padding:8px;margin:8px 0}button,select{padding:6px;border:1px solid #ccd4dd;background:white;border-radius:5px;margin:3px}button{cursor:pointer}.toolbar{display:flex;align-items:center;gap:10px;flex-wrap:wrap}.legend{font-size:12px;line-height:1.6}.note{font-size:11px}#chart{width:100%}@media(max-width:700px){.layout{grid-template-columns:1fr}aside{position:static}#list{max-height:150px}}
</style></head><body><main><h1>Where did Big Mac prices outpace inflation?</h1><p>Ranked comparison of inflation-adjusted Big Mac price change, GDP per capita and annual currency change against USD.</p><div class="layout"><aside><strong>Select countries</strong><input type="search" id="search" placeholder="Search countries"><button id="all">Select all</button><button id="clear">Clear</button><button id="reset">Reset</button><div id="list"></div><p id="count" class="note"></p></aside><section><div class="toolbar"><b>Year</b><select id="year"></select><button id="play">Play</button></div><div class="legend"><span style="color:#b45309">■ Big Mac outpaced inflation</span> &nbsp; <span style="color:#087e78">■ Lagged inflation</span> &nbsp; <span style="color:#b2182b">■ Currency weakened</span> &nbsp; <span style="color:#2166ac">■ Strengthened</span></div><div id="chart"></div><p class="note">Gap = (Big Mac growth factor / cumulative CPI growth factor − 1) × 100. Base year is shown beside each country and may differ. GDP per capita in USD; currency change is year-on-year, not cumulative. Axes are fixed across years. Missing values are not zero. Original alternative's exclusions and longest-run rule retained.</p></section></div></main><script>
const F=__FRAMES__, defaults=__DEFAULT__;const years=Object.keys(F).map(Number).sort((a,b)=>a-b), names=[...new Set(Object.values(F).flat().map(p=>p.name))].sort(), selected=new Set(defaults), list=document.getElementById('list'), year=document.getElementById('year'); let timer=null;
for(const y of years){year.add(new Option(y,y))}year.value=years.at(-1);
for(const n of names){const l=document.createElement('label'), c=document.createElement('input');c.type='checkbox';c.checked=selected.has(n);c.dataset.name=n;c.onchange=()=>{c.checked?selected.add(n):selected.delete(n);draw()};l.append(c,' '+n);list.append(l)}
function sync(){list.querySelectorAll('input').forEach(c=>c.checked=selected.has(c.dataset.name));draw()}
document.getElementById('search').oninput=e=>{for(const l of list.children)l.hidden=!l.textContent.toLowerCase().includes(e.target.value.toLowerCase())};document.getElementById('all').onclick=()=>{names.forEach(n=>selected.add(n));sync()};document.getElementById('clear').onclick=()=>{selected.clear();sync()};document.getElementById('reset').onclick=()=>{selected.clear();defaults.forEach(n=>selected.add(n));year.value=years.at(-1);sync()};year.onchange=draw;
document.getElementById('play').onclick=()=>{let b=document.getElementById('play');if(timer){clearInterval(timer);timer=null;b.textContent='Play';return}let i=years.indexOf(+year.value);if(i===years.length-1)i=0;year.value=years[i];draw();b.textContent='Pause';timer=setInterval(()=>{if(++i>=years.length){clearInterval(timer);timer=null;b.textContent='Play';return}year.value=years[i];draw()},850)};
const all=Object.values(F).flat(), bound=(k,step)=>Math.ceil(Math.max(...all.map(p=>Math.abs(p[k]??0)))/step)*step, gb=bound('gap',20), cb=bound('currency',20), gd=bound('gdp',20000);
function draw(){const a=F[year.value].filter(p=>selected.has(p.name)).sort((a,b)=>b.gap-a.gap);document.getElementById('count').textContent=`${a.length} with data / ${selected.size} selected`;if(!a.length){Plotly.purge('chart');document.getElementById('chart').textContent='No observations for this selection.';return}if(!document.getElementById('chart')._fullLayout)document.getElementById('chart').textContent='';const labels=a.map(p=>p.name+' ('+p.base+')'), h=a.map(p=>`${p.name}<br>Base year: ${p.base}<br>Big Mac growth: ×${p.price.toFixed(2)}<br>CPI growth: ×${p.inflation.toFixed(2)}`);const t=[{type:'bar',orientation:'h',y:labels,x:a.map(p=>p.gap),marker:{color:a.map(p=>p.gap>=0?'#b45309':'#087e78')},customdata:h,hovertemplate:'%{customdata}<br>Relative gap: %{x:.1f}%<extra></extra>',xaxis:'x'}, {type:'bar',orientation:'h',y:labels,x:a.map(p=>p.gdp),marker:{color:'#8193ab'},hovertemplate:'%{y}<br>GDP per capita: $%{x:,.0f}<extra></extra>',xaxis:'x2'}, {type:'bar',orientation:'h',y:labels,x:a.map(p=>p.currency),marker:{color:a.map(p=>p.currency<0?'#b2182b':'#2166ac')},hovertemplate:'%{y}<br>Annual currency change: %{x:.1f}%<extra></extra>',xaxis:'x3'}];const annotations=[];for(const [k,x] of [['gdp','x2'],['currency','x3']])a.forEach((p,i)=>{if(p[k]===null)annotations.push({xref:x,yref:'y',x:0,y:labels[i],text:'N/A',showarrow:false,xanchor:'left',font:{size:10,color:'#777'}})});const ax=(domain,range,title,suffix)=>({domain,range,title:{text:title,font:{size:12}},ticksuffix:suffix,gridcolor:'#edf0f3',zeroline:true,zerolinecolor:'#6b7280',fixedrange:true});Plotly.react('chart',t,{height:Math.max(380,31*a.length+120),margin:{l:155,r:15,t:15,b:65},showlegend:false,bargap:.34,paper_bgcolor:'white',plot_bgcolor:'white',font:{size:11,color:'#243448'},yaxis:{autorange:'reversed',categoryorder:'array',categoryarray:labels,automargin:true,fixedrange:true},xaxis:ax([0,.39],[-gb,gb],'Big Mac vs CPI gap','%'),xaxis2:ax([.44,.69],[0,gd],'GDP per capita (USD)',''),xaxis3:ax([.74,1],[-cb,cb],'Currency change (YoY)','%'),annotations},{responsive:true,displaylogo:false})}draw();
</script></body></html>'''
out=HERE/'task3_inflation_gap_ranked.html';out.write_text(html.replace('__PLOTLY__',get_plotlyjs()).replace('__FRAMES__',json.dumps(frames,allow_nan=False)).replace('__DEFAULT__',json.dumps(DEFAULT)),encoding='utf-8')
print(f'{len(set(d.name))} countries, {min(frames)}-{max(frames)}; saved {out.name}')
# Static report preview (same values and selection as interactive default).
if __name__=='__main__':
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter
    a=d[(d.year==max(frames))&d.name.isin(DEFAULT)].sort_values('gap',ascending=False)
    fig,axes=plt.subplots(1,3,figsize=(12,6.4),sharey=True,gridspec_kw={'width_ratios':[1.4,1,1]})
    fig.subplots_adjust(left=.20,right=.98,top=.74,bottom=.15,wspace=.26)
    yy=np.arange(len(a)); colors=[np.where(a.gap>=0,'#b45309','#087e78'),'#8193ab',np.where(a.currency<0,'#b2182b','#2166ac')]
    for ax,key,c,title in zip(axes,['gap','gdp','currency'],colors,['Big Mac vs CPI gap (%)','GDP per capita (USD)','Currency change (YoY %)']):
        ax.barh(yy,a[key],color=c,height=.64); ax.set_title(title,fontsize=11,fontweight='bold',pad=12);ax.grid(axis='x',alpha=.2);ax.set_axisbelow(True);ax.axvline(0,color='#687380',lw=.9);ax.spines[['top','right','left']].set_visible(False);ax.tick_params(axis='y',length=0)
        if key=='gdp': ax.set_xlim(0,120000);ax.xaxis.set_major_formatter(FuncFormatter(lambda v,p:f'${v/1000:g}k'))
        else:
            bound=np.ceil(d[key].abs().max()/20)*20;ax.set_xlim(-bound,bound);ax.xaxis.set_major_formatter(FuncFormatter(lambda v,p:f'{v:g}%'))
        for i,v in enumerate(a[key]):
            if pd.notna(v): ax.annotate(f'${v/1000:.1f}k' if key=='gdp' else f'{v:+.1f}%',(v,i),xytext=(4 if v>=0 else -4,0),textcoords='offset points',ha='left' if v>=0 else 'right',va='center',fontsize=8)
    axes[0].set_yticks(yy,labels=[f'{n} ({b})' for n,b in zip(a.name,a.base)]);axes[0].invert_yaxis()
    fig.text(.20,.93,'Where did Big Mac prices outpace inflation?',fontsize=20,fontweight='bold',color='#243448');fig.text(.20,.875,f'{max(frames)} | Ten selected countries, ranked by relative price gap',fontsize=12,color='#566578');fig.text(.20,.835,'Orange: outpaced CPI  •  Teal: lagged CPI  |  Red: weakened  •  Blue: strengthened',fontsize=10,color='#566578');fig.text(.20,.065,'Base years in parentheses. GDP in USD; currency change is annual. Gap = (price factor / CPI factor − 1) × 100.',fontsize=9,color='#566578');fig.text(.20,.035,'Source: bigmac_clean.csv | Same data preparation as the bubble chart.',fontsize=9,color='#566578')
    fig.savefig(HERE/'task3_inflation_gap_ranked.png',dpi=180);plt.close(fig)
