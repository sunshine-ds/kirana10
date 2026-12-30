"""Compare placement and inferred-delivery interpretations for A1, A4, A5 and A9."""
from pathlib import Path
import local_deps
import pandas as pd

raw=Path('data')
o=pd.read_csv(raw/'orders.csv').drop_duplicates()
c=pd.read_csv(raw/'customers.csv').drop_duplicates()
o=o[(~o.customer_id.fillna('').str.startswith('QA')) & o.store_id.ne('S000') & o.status.eq('delivered')].copy()
if o.delivered_minutes.isna().any(): raise ValueError('Missing duration: inferred delivery is undefined')
o['placement']=pd.to_datetime(o.order_ts_utc,utc=True)
o['delivery']=o.placement+pd.to_timedelta(o.delivered_minutes,unit='m')
c=c[~c.customer_id.fillna('').str.startswith('QA')].copy()
c['signup']=pd.to_datetime(c.signup_ts_utc,utc=True)
eligible=set(c.loc[c.signup.ge(pd.Timestamp('2026-03-31 18:30',tz='UTC')),'customer_id'])
start=pd.Timestamp('2026-04-01',tz='Asia/Kolkata'); end=pd.Timestamp('2026-12-01',tz='Asia/Kolkata')
lines=[]
for mode in ('placement','delivery'):
 t=o[mode].dt.tz_convert('Asia/Kolkata'); a1=int(((t>=start)&(t<end)).sum())
 z=o.sort_values(['customer_id',mode,'order_id']).copy();z['next']=z.groupby('customer_id')[mode].shift(-1);z=z.drop_duplicates('customer_id');z=z[z.customer_id.isin(eligible)].copy();z['ist']=z[mode].dt.tz_convert('Asia/Kolkata');z['repeat']=((z['next']-z[mode]).dt.total_seconds()/3600).between(0,720);z['late']=z.delivered_minutes>z.promised_minutes+5
 july=z[(z.ist>=pd.Timestamp('2026-07-01',tz='Asia/Kolkata'))&(z.ist<pd.Timestamp('2026-08-01',tz='Asia/Kolkata'))]
 first=z[(z.ist>=start)&(z.ist<pd.Timestamp('2026-09-01',tz='Asia/Kolkata'))]
 g=first.groupby('late')['repeat'].agg(['size','sum','mean'])
 pre=set(o.loc[t.lt(pd.Timestamp('2026-10-01',tz='Asia/Kolkata')),'customer_id']);fest=o[o.coupon_code.eq('FEST50')]; existing=fest.customer_id.isin(pre)
 lines.append(f'{mode}: A1={a1}; A4 n={len(july)}, repeat={100*july.repeat.mean():.2f}%; A5 late={100*g.loc[True,"mean"]:.2f}%, on-time={100*g.loc[False,"mean"]:.2f}%; A9 existing FEST50 orders={int(existing.sum())} / {len(fest)}')
Path('analysis_output').mkdir(exist_ok=True);Path('analysis_output/delivery_time_sensitivity.txt').write_text('\n'.join(lines)+'\n');print('\n'.join(lines))
