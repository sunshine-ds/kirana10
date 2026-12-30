"""Reproduce monthly delivered-order economics and September–November bridge.
Run: python3 margin_analysis.py [raw CSV directory]. Raw files remain unchanged.
"""
import sys
from pathlib import Path
import local_deps  # Adds the optional project-local dependencies.
import pandas as pd
root=Path(sys.argv[1]) if len(sys.argv)>1 else Path('.')
o=pd.read_csv(root/'orders.csv').drop_duplicates().copy()
r=pd.read_csv(root/'refunds.csv').drop_duplicates().copy()
o['date_ist']=pd.to_datetime(o.order_ts_utc,utc=True).dt.tz_convert('Asia/Kolkata').dt.tz_localize(None).dt.strftime('%Y-%m-%d')
o['month']=o.date_ist.str[:7]
o=o[o.customer_id.notna() & ~o.customer_id.str.startswith('QA') & o.store_id.ne('S000') & o.status.eq('delivered') & o.date_ist.between('2026-04-01','2026-11-30')].copy()
pos=o.store_id.isin(['P01','P02','P03']) & o.date_ist.ge('2026-09-15')
for col in ['gmv','discount','delivery_fee']:
 o[col+'_raw']=o[col]; o.loc[pos,col]=o.loc[pos,col]/100
rf=r.groupby('order_id',as_index=False).amount_inr.sum()
o=o.merge(rf,on='order_id',how='left',validate='one_to_one');o['amount_inr']=o.amount_inr.fillna(0)
o['net_revenue']=o.gmv-o.discount+o.delivery_fee
o['goods_cost']=-.76*o.gmv
o['rider_cost']=-(32+1.5*o.delivered_minutes)
o['packaging_cost']=-6.0
o['gateway_cost']=-(o.net_revenue*.018).where(o.payment_method.isin(['UPI','card']),0)
o['refund_cost']=-o.amount_inr
o['discount_cost']=-o.discount
components=['gmv','discount_cost','delivery_fee','goods_cost','rider_cost','packaging_cost','gateway_cost','refund_cost']
o['cm']=o[components].sum(axis=1)
o['negative_cm']=o.cm.lt(0)
o['raw_gmv_unit_excess']=o.gmv_raw-o.gmv
o['is_pos']=pos.reindex(o.index,fill_value=False) if False else (o.store_id.isin(['P01','P02','P03']) & o.date_ist.ge('2026-09-15'))
monthly=o.groupby('month').agg(orders=('order_id','size'),gmv=('gmv','sum'),net_revenue=('net_revenue','sum'),cm_total=('cm','sum'),cm_per_order=('cm','mean'),negative_orders=('negative_cm','sum'),refunds=('amount_inr','sum'),raw_unit_gmv_excess=('raw_gmv_unit_excess','sum'))
monthly['negative_order_pct']=monthly.negative_orders/monthly.orders*100
means=o.groupby('month')[components].mean(); totals=o.groupby('month')[components].sum(); bridge=pd.DataFrame({'sep_per_order':means.loc['2026-09'],'nov_per_order':means.loc['2026-11']});bridge['change']=bridge.nov_per_order-bridge.sep_per_order
out=Path('analysis_output');out.mkdir(exist_ok=True);monthly.to_csv(out/'monthly_economics.csv',float_format='%.10f');means.to_csv(out/'monthly_components_per_order.csv',float_format='%.10f');totals.to_csv(out/'monthly_component_totals.csv',float_format='%.10f');bridge.to_csv(out/'margin_bridge.csv',float_format='%.10f')
L=[]
def p(v):L.append(str(v))
p('Monthly economics (rupees, full precision in CSV):');p(monthly.round(2).to_string());p('\nPer-order components by month:');p(means.round(4).to_string());p('\nSeptember to November bridge:');p(bridge.round(4).to_string());p('bridge sum = %.8f; CM change = %.8f' %(bridge.change.sum(),monthly.loc['2026-11','cm_per_order']-monthly.loc['2026-09','cm_per_order']))
p('\nDashboard comparisons (statement values approximate):');
for mon,reported in [('2026-04',20400000),('2026-11',37000000)]:p('%s dashboard=%.2f reconstructed=%.2f dashboard minus reconstructed=%.2f'%(mon,reported,monthly.loc[mon,'gmv'],reported-monthly.loc[mon,'gmv']))
p('Clean GMV growth April to November: %.4f%%'%((monthly.loc['2026-11','gmv']/monthly.loc['2026-04','gmv']-1)*100));p('Clean delivered order growth April to November: %.4f%%'%((monthly.loc['2026-11','orders']/monthly.loc['2026-04','orders']-1)*100))
p('\nOctober/November coupon economics:'); x=o[o.month.isin(['2026-10','2026-11'])].copy();x['fest']=x.coupon_code.eq('FEST50'); p(x.groupby(['month','fest']).agg(orders=('order_id','size'),gmv_avg=('gmv','mean'),discount_avg=('discount','mean'),cm_avg=('cm','mean'),negative_pct=('negative_cm',lambda v:v.mean()*100)).round(2).to_string());p('\nMonthly refunds by city:');stores=pd.read_csv(root/'stores.csv');p(o.merge(stores[['store_id','city']],on='store_id',validate='many_to_one').groupby(['month','city']).amount_inr.agg(['size','sum','mean']).round(2).to_string())
(out/'economics_evidence.txt').write_text('\n'.join(L)+'\n'); print('\n'.join(L))
