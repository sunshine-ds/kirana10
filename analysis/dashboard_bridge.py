"""Reconstruct candidate dashboard GMV and a raw-to-clean bridge.
Run python3 dashboard_bridge.py [raw-directory]. Does not alter raw data.
"""
from pathlib import Path
import sys
import local_deps  # Adds the optional project-local dependencies.
import pandas as pd
root=Path(sys.argv[1]) if len(sys.argv)>1 else Path('.')
o=pd.read_csv(root/'orders.csv'); t=pd.to_datetime(o.order_ts_utc,utc=True);o['month']=t.dt.tz_convert('Asia/Kolkata').dt.tz_localize(None).dt.strftime('%Y-%m-%d').str[:7];o['date']=t.dt.tz_convert('Asia/Kolkata').dt.tz_localize(None).dt.strftime('%Y-%m-%d');
# Exact duplicate definition applies to original columns; the derived fields are identical for identical rows.
o=o[o.month.between('2026-04','2026-11')].copy();o['gmv_adjusted']=o.gmv;pos=o.store_id.isin(['P01','P02','P03'])&o.date.ge('2026-09-15');o.loc[pos,'gmv_adjusted']=o.loc[pos,'gmv']/100
original_cols=[v for v in o.columns if v not in ('month','date','gmv_adjusted')];o['exact_excess']=o.duplicated(original_cols);o['test']=o.customer_id.str.startswith('QA')|o.store_id.eq('S000');o['cancel']=o.status.ne('delivered');
months=pd.Index([f'2026-{i:02}' for i in range(4,12)],name='month')
def totals(values,mask=None):
 z=o if mask is None else o[mask]; v=values if mask is None else values.loc[mask]; return v.groupby(z.month).sum().reindex(months,fill_value=0)
raw=totals(o.gmv);corrected=totals(o.gmv_adjusted);dedup=totals(o.gmv_adjusted,~o.exact_excess);non_test=totals(o.gmv_adjusted,~o.exact_excess&~o.test);clean=totals(o.gmv_adjusted,~o.exact_excess&~o.test&~o.cancel)
bridge=pd.DataFrame({'raw_all_recorded_values':raw,'pos_unit_change':corrected-raw,'exact_duplicates':dedup-corrected,'test_orders':non_test-dedup,'cancelled_orders':clean-non_test,'clean_delivered_gmv':clean})
assert ((bridge.iloc[:,:5].sum(axis=1)-clean).abs()<0.0001).all()
# Candidate dashboard semantics include all/delivered orders, raw or deduplicated, QA retained or excluded, and appropriate units.
rows=[]
for status in ['all','delivered']:
 for duplicate in ['raw','deduplicated']:
  for qa in ['with_tests','without_tests']:
   for units in ['recorded','pos_corrected']:
    mask=pd.Series(True,index=o.index)
    if status=='delivered':mask &= ~o.cancel
    if duplicate=='deduplicated':mask &= ~o.exact_excess
    if qa=='without_tests':mask &= ~o.test
    vals=o.gmv if units=='recorded' else o.gmv_adjusted
    z=totals(vals,mask);rows.append({'status':status,'duplicates':duplicate,'tests':qa,'units':units,'apr':z.loc['2026-04'],'nov':z.loc['2026-11'],'apr_gap':20400000-z.loc['2026-04'],'nov_gap':37000000-z.loc['2026-11']})
candidates=pd.DataFrame(rows);out=Path('analysis_output');out.mkdir(exist_ok=True);bridge.to_csv(out/'dashboard_raw_to_clean_bridge.csv',float_format='%.10f');candidates.to_csv(out/'dashboard_candidates.csv',index=False,float_format='%.10f');
L=['Raw-to-clean bridge, rupees. Raw recorded values mix rupees and paise before POS adjustment.',bridge.round(2).to_string(),'','Dashboard candidate definitions:',candidates.round(2).to_string(index=False),'','Clean growth: %.10f%%'%((clean.loc['2026-11']/clean.loc['2026-04']-1)*100),'Clean absolute change: %.2f'%(clean.loc['2026-11']-clean.loc['2026-04'])];(out/'dashboard_bridge.txt').write_text('\n'.join(L)+'\n');print('\n'.join(L))
# Build the readable report directly from the calculated quantities.
candidate=corrected
ap=candidate.loc['2026-04'];no=candidate.loc['2026-11'];clean_growth=(clean.loc['2026-11']/clean.loc['2026-04']-1)*100;candidate_growth=(no/ap-1)*100
report=['# Dashboard GMV reconstruction and bridge','', 'The dashboard definition and monthly export were not provided. The candidate below sums **all raw order rows**, including cancelled orders, duplicates and test rows, by IST order month, after the documented Pune paise-to-rupee correction. It rounds to both published endpoint figures; that agreement does not prove it is the dashboard\'s actual definition. Values in the table are computed rupees.','', '| IST month | Candidate dashboard | Remove duplicate excess | Remove QA/S000 | Remove cancelled | Clean delivered GMV |','|---|---:|---:|---:|---:|---:|']
for month in months:
 v=bridge.loc[month];report.append(f"| {month} | {candidate.loc[month]:,.2f} | {v['exact_duplicates']:,.2f} | {v['test_orders']:,.2f} | {v['cancelled_orders']:,.2f} | {v['clean_delivered_gmv']:,.2f} |")
report += ['', 'Each removal is applied after the preceding step, so the adjustments add exactly without double counting. The POS correction happens before this bridge because otherwise the raw sum mixes rupees and paise; its monthly amounts are available in `analysis_output/dashboard_raw_to_clean_bridge.csv`.', '', f"The statement's rounded April dashboard amount is ₹20,400,000; the candidate is ₹{ap:,.2f}, a difference of ₹{ap-20400000:,.2f}. The rounded November amount is ₹37,000,000; the candidate is ₹{no:,.2f}, a difference of ₹{no-37000000:,.2f}. Both differences fall within ±₹50,000 of the rounded values. The exact residual against the actual dashboard is unknown; the other six dashboard monthly figures were not supplied.", '',f'Clean GMV rose by ₹{clean.loc["2026-11"]-clean.loc["2026-04"]:,.2f}, or {clean_growth:.2f}%, from April to November. The candidate dashboard rises {candidate_growth:.2f}% (₹{no-ap:,.2f}). Thus {100*(clean.loc["2026-11"]-clean.loc["2026-04"])/(no-ap):.2f}% of the candidate dashboard’s absolute GMV increase remains in the clean series. These are different measures: the clean percentage growth rate is not a fraction of the rounded 81% headline.', '', 'The candidate is an approximation to unknown dashboard logic, not a verified reconstruction. Potential issues can overlap; changing the removal order changes the amount assigned to each cause. Rates and totals do not measure incrementality, unique customers, or contribution margin.']
Path('DASHBOARD_BRIDGE.md').write_text('\n'.join(report)+'\n')
