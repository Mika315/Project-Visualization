import os
import glob
import numpy as np
import pandas as pd
import plotly.express as px


path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'raw')


print('Checking files in folder:', os.listdir(path if os.path.exists(path) else '.'))

# 1. טעינת הטבלאות המקוריות מתוך התיקייה המקומית
bigmac          = pd.read_csv(os.path.join(path, 'bigmac_full_index.csv'))
inflation       = pd.read_csv(os.path.join(path, 'wb_cpi_inflation.csv'))
gdp             = pd.read_csv(os.path.join(path, 'wb_gdp.csv'))
population      = pd.read_csv(os.path.join(path, 'wb_population.csv'))
countries       = pd.read_csv(os.path.join(path, 'country_codes.csv'))
ilo_avg_monthly = pd.read_csv(os.path.join(path, 'ilo_avg_monthly_earnings.csv'))
ilo_avg_hourly  = pd.read_csv(os.path.join(path, 'ilo_avg_hourly_earnings.csv'))
ilo_median      = pd.read_csv(os.path.join(path, 'ilo_median_hourly_earnings.csv'))
ilo_min_wage    = pd.read_csv(os.path.join(path, 'ilo_monthly_minimum_wage.csv'))
oecd_wages      = pd.read_csv(os.path.join(path, 'oecd_avg_annual_wages.csv'))
print('Loaded all base tables successfully!')

# --- עיבוד נתונים ---

bigmac['date'] = pd.to_datetime(bigmac['date'])
src = pd.read_csv(os.path.join(path, 'big-mac-source-data-v2.csv'))
src['date'] = pd.to_datetime(src['date'])

# 1. מדינות האירו מקובץ המקור
euro_countries = src[(src['currency_code'] == 'EUR') & (src['name'] != 'Euro area')].copy()
euro_countries['dollar_price'] = euro_countries['local_price'] / euro_countries['dollar_ex']

# 2. נתוני ארה"ב לכל תאריך
us = bigmac[bigmac['iso_a3'] == 'USA'][['date', 'dollar_price', 'local_price', 'adj_price']].rename(
    columns={'dollar_price': 'us_dp', 'local_price': 'us_lp', 'adj_price': 'us_adj'})
euro_countries = euro_countries.merge(us, on='date', how='left')

# 3. המדד הגולמי
euro_countries['USD_raw'] = euro_countries['dollar_price'] / euro_countries['us_dp'] - 1

# 4. GDP_bigmac
euro_countries['GDP_bigmac'] = euro_countries['GDP_local'] / (euro_countries['local_price'] / euro_countries['us_lp'])

# 5. שחזור קו הרגרסיה של האקונומיסט לכל תאריך
lines = {}
for d, g in bigmac.dropna(subset=['adj_price', 'GDP_bigmac']).groupby('date'):
    b, a = np.polyfit(g['GDP_bigmac'], g['adj_price'], 1)
    lines[d] = (a, b)

euro_countries['adj_price'] = euro_countries.apply(
    lambda r: lines[r['date']][0] + lines[r['date']][1] * r['GDP_bigmac'] if r['date'] in lines else np.nan, axis=1)

# 6. המדד המותאם
euro_countries['USD_adjusted'] = (euro_countries['dollar_price'] / euro_countries['adj_price']) / \
                                 (euro_countries['us_dp'] / euro_countries['us_adj']) - 1

# 7. ניקוי עמודות עזר
euro_countries = euro_countries.drop(columns=['us_dp', 'us_lp', 'us_adj', 'GDP_dollar', 'GDP_local'])

bigmac = pd.concat([bigmac[bigmac['iso_a3'] != 'EUZ'], euro_countries], ignore_index=True)

# תיקון החלפת המטבע בטורקיה (2005)
old_try = (bigmac['iso_a3'] == 'TUR') & (bigmac['date'] < '2005-01-01')
bigmac.loc[old_try, 'local_price'] = bigmac.loc[old_try, 'local_price'] / 1_000_000
bigmac.loc[old_try, 'dollar_ex']   = bigmac.loc[old_try, 'dollar_ex']   / 1_000_000

# עמודת שנה
bigmac['year'] = bigmac['date'].dt.year
bigmac['name'] = bigmac['name'].replace({'UAE': 'United Arab Emirates'})

# מיזוג נתוני הבנק העולמיים
infl = inflation.rename(columns={'Country Code': 'iso_a3', 'Year': 'year', 'Inflation': 'cpi_inflation_pct'})[['iso_a3', 'year', 'cpi_inflation_pct']]
gdp_ = gdp.rename(columns={'Country Code': 'iso_a3', 'Year': 'year', 'Value': 'gdp_usd'})[['iso_a3', 'year', 'gdp_usd']]
pop  = population.rename(columns={'Country Code': 'iso_a3', 'Year': 'year', 'Value': 'population'})[['iso_a3', 'year', 'population']]
cc   = countries.rename(columns={'ISO3166-1-Alpha-3': 'iso_a3', 'Region Name': 'region',
                               'Sub-region Name': 'sub_region', 'ISO4217-currency_name': 'currency_name'})[['iso_a3', 'region', 'sub_region', 'currency_name']]

df = bigmac.merge(cc,   on='iso_a3',           how='left')
df = df.merge(infl,     on=['iso_a3', 'year'], how='left')
df = df.merge(gdp_,     on=['iso_a3', 'year'], how='left')
df = df.merge(pop,      on=['iso_a3', 'year'], how='left')
df['gdp_per_capita'] = df['gdp_usd'] / df['population']

# נתוני שכר מ-ILO
name_map = {
    'Britain': 'United Kingdom of Great Britain and Northern Ireland',
    'Czech Republic': 'Czechia', 'Hong Kong': 'Hong Kong, China',
    'Russia': 'Russian Federation', 'South Korea': 'Republic of Korea',
    'Taiwan': 'Taiwan, China', 'Turkey': 'Türkiye',
    'United States': 'United States of America', 'Vietnam': 'Viet Nam',
    'Moldova': 'Republic of Moldova', 'Venezuela': 'Venezuela, Bolivarian Republic of'
}
df['ilo_name'] = df['name'].replace(name_map)
currency_of = df.groupby('ilo_name')['currency_code'].last().to_dict()

def clean_ilo(table, value_name, has_sex=True):
    t = table[table['classif1.label'] == 'Currency: Local currency'].copy()
    if has_sex:
        t = t[t['sex.label'] == 'Total']
    t['real_currency'] = t['note_indicator.label'].str.extract(r'\(([A-Z]{3})\)')[0]
    t = t[t['real_currency'] == t['ref_area.label'].map(currency_of)]
    t = t.groupby(['ref_area.label', 'time'])['obs_value'].first().reset_index()
    return t.rename(columns={'ref_area.label': 'ilo_name', 'time': 'year', 'obs_value': value_name})

ilo_m  = clean_ilo(ilo_avg_monthly, 'ilo_avg_monthly_wage')
ilo_h  = clean_ilo(ilo_avg_hourly,  'ilo_avg_hourly_wage')
ilo_md = clean_ilo(ilo_median,      'ilo_median_hourly_wage')
ilo_mw = clean_ilo(ilo_min_wage,    'ilo_monthly_minimum_wage', has_sex=False).rename(columns={'year': 'min_wage_year'})

df = df.merge(ilo_m,  on=['ilo_name', 'year'], how='left')
df = df.merge(ilo_h,  on=['ilo_name', 'year'], how='left')
df = df.merge(ilo_md, on=['ilo_name', 'year'], how='left')
df = df.merge(ilo_mw, on='ilo_name', how='left')

# נתוני שכר מ-OECD
oecd = oecd_wages[(oecd_wages['PRICE_BASE'] == 'V') & (oecd_wages['UNIT_MEASURE'] != 'USD_PPP')]
oecd = oecd.rename(columns={'REF_AREA': 'iso_a3', 'TIME_PERIOD': 'year',
                            'OBS_VALUE': 'oecd_avg_annual_wage', 'UNIT_MEASURE': 'oecd_currency'})
oecd = oecd[['iso_a3', 'year', 'oecd_avg_annual_wage', 'oecd_currency']]
df = df.merge(oecd, on=['iso_a3', 'year'], how='left')
df = df.drop(columns='oecd_currency', errors='ignore')

# חישוב דקות עבודה
df['weekly_hours'] = 40
df.loc[(df['iso_a3'] == 'ISR') & (df['year'] >= 2018), 'weekly_hours'] = 42
df.loc[(df['iso_a3'] == 'ISR') & (df['year'] <  2018), 'weekly_hours'] = 43

oecd_countries = df[df['oecd_avg_annual_wage'].notna()]['iso_a3'].unique()
df['wage_source'] = np.where(df['iso_a3'].isin(oecd_countries), 'OECD', 'ILO')

oecd_hourly = df['oecd_avg_annual_wage'] / (df['weekly_hours'] * 52)
ilo_hourly  = df['ilo_avg_hourly_wage'].fillna(df['ilo_avg_monthly_wage'] / 173.3)
df['hourly_wage'] = np.where(df['wage_source'] == 'OECD', oecd_hourly, ilo_hourly)

df = df.sort_values(['iso_a3', 'date'])
before = df['hourly_wage'].isna()
df['hourly_wage'] = df.groupby('iso_a3')['hourly_wage'].transform(
    lambda s: s.interpolate(limit=2, limit_area='inside'))
df['wage_interpolated'] = before & df['hourly_wage'].notna()

df['minutes_work_avg_wage']    = df['local_price'] / df['hourly_wage'] * 60
df['minutes_work_median_wage'] = df['local_price'] / df['ilo_median_hourly_wage'] * 60
# CHANGED: original line was  min_hourly = df['ilo_min_monthly_wage'] / 173.3
# Reason: that column name was never created, causing KeyError.
# The minimum-wage column is actually named 'ilo_monthly_minimum_wage' (see line 112-117).
#min_hourly = df['ilo_min_monthly_wage'] / 173.3
min_hourly = df['ilo_monthly_minimum_wage'] / 173.3
df['minutes_work_min_wage'] = np.where(df['year'] == df['min_wage_year'],
                                       df['local_price'] / min_hourly * 60, np.nan)

for col in ['minutes_work_avg_wage', 'minutes_work_median_wage', 'minutes_work_min_wage']:
    df.loc[df['iso_a3'] == 'VEN', col] = np.nan

# שמירת הקובץ המנוקה מקומית
final_cols = [
    'date', 'year', 'iso_a3', 'name', 'region', 'sub_region', 'currency_code', 'currency_name',
    'local_price', 'dollar_ex', 'dollar_price', 'USD_raw', 'GDP_bigmac', 'adj_price', 'USD_adjusted',
    'cpi_inflation_pct', 'gdp_per_capita', 'population',
    'wage_source', 'hourly_wage', 'wage_interpolated', 'ilo_median_hourly_wage',
    # CHANGED: original was 'ilo_min_monthly_wage', 'min_wage_year',
    # Reason: same wrong column name as line 147; fixed to the real column name.
    #'ilo_min_monthly_wage', 'min_wage_year',
    'ilo_monthly_minimum_wage', 'min_wage_year',
    'minutes_work_avg_wage', 'minutes_work_median_wage', 'minutes_work_min_wage'
]
clean = df[final_cols].sort_values(['name', 'date'])

output_file = os.path.join(os.path.dirname(path), 'processed', 'bigmac_clean.csv')
clean.to_csv(output_file, index=False, encoding='utf-8-sig')
print(f'Done! Clean file saved locally to: {output_file}')

# אופציונלי: הצגת גרף מונפש של הבועות (יפתח בדפדפן או בסביבת הפיתוח שלך)
yearly = (df.dropna(subset=['minutes_work_avg_wage', 'gdp_per_capita', 'population'])
            .groupby(['year', 'name', 'region'], as_index=False)
            .agg(minutes=('minutes_work_avg_wage', 'mean'),
                 gdp_pc=('gdp_per_capita', 'mean'),
                 population=('population', 'mean'),
                 price_usd=('dollar_price', 'mean')))
yearly = yearly[yearly['year'].between(2015, 2023)]

region_colors = {'Americas': '#2a78d6', 'Europe': '#eb6834', 'Asia': '#1baf7a',
                 'Africa': '#eda100', 'Oceania': '#e87ba4'}

fig = px.scatter(
    yearly, x='gdp_pc', y='minutes',
    size='population', color='region',
    animation_frame='year', animation_group='name',
    hover_name='name', log_x=True, log_y=True, size_max=50,
    color_discrete_map=region_colors,
    category_orders={'region': list(region_colors)},
    hover_data={'gdp_pc': ':,.0f', 'minutes': ':.1f', 'price_usd': ':.2f',
                'population': ':,.0f', 'year': False, 'region': False},
    labels={'gdp_pc': 'GDP per capita (USD, log scale)',
            'minutes': 'Minutes of work to buy one Big Mac (log scale)',
            'region': 'Region', 'price_usd': 'Big Mac price ($)', 'population': 'Population'},
    range_x=[1500, 130000], range_y=[5, 450],
    template='plotly_white',
    title='Richer countries pay less work-time for a Big Mac — even though it costs more in dollars'
)
fig.update_traces(marker=dict(line=dict(width=1.5, color='white'), opacity=0.85, sizemin=6))
fig.update_layout(height=620, font=dict(size=13),
                  legend=dict(orientation='h', y=1.0, yanchor='bottom', x=0, title=None),
                  margin=dict(t=110),
                  title=dict(font=dict(size=17)))
fig.update_xaxes(gridcolor='#eeeeee', tickvals=[2000, 5000, 10000, 20000, 50000, 100000],
                 ticktext=['2K', '5K', '10K', '20K', '50K', '100K'])
fig.update_yaxes(gridcolor='#eeeeee', tickvals=[5, 10, 20, 50, 100, 200, 400])
fig.show()