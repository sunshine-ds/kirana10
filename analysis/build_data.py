"""Create aggregate-only dashboard inputs from raw CSVs.

Run: python build_data.py [--input-dir data] [--output-dir dashboard/data]
"""
import argparse
from pathlib import Path
import local_deps
import pandas as pd
from clean import TABLES, clean_tables, convert_pos_units, to_ist


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-dir', type=Path, default=Path('data'))
    parser.add_argument('--output-dir', type=Path, default=Path('dashboard/data'))
    args = parser.parse_args()
    source, target = args.input_dir.resolve(), args.output_dir.resolve()
    if source == target:
        parser.error('output and raw input directories must differ')
    files = {name: source / (name + '.csv') for name in TABLES}
    for path in files.values():
        if not path.is_file():
            parser.error(f'missing raw input: {path}')
    raw = {name: pd.read_csv(path, dtype={'pincode': 'string', 'app_version': 'string'}) for name, path in files.items()}
    clean = clean_tables(raw)
    orders = raw['orders'].copy()
    # Candidate dashboard: POS-corrected raw GMV across all statuses and test rows.
    orders['duplicate'] = orders.duplicated()
    orders, _ = convert_pos_units(orders)
    orders['month'] = to_ist(orders.order_ts_utc).dt.tz_localize(None).dt.strftime('%Y-%m-%d').str[:7]
    orders['test'] = orders.customer_id.fillna('').str.startswith('QA') | orders.store_id.eq('S000')
    duplicate = orders['duplicate']
    test = ~duplicate & orders['test']
    cancelled = ~duplicate & ~orders['test'] & orders.status.ne('delivered')
    result = orders.groupby('month').gmv.sum().rename('dashboard_candidate').to_frame()
    for label, mask in [('duplicate_adjustment', duplicate), ('test_adjustment', test), ('cancelled_adjustment', cancelled)]:
        result[label] = -orders.loc[mask].groupby('month').gmv.sum().reindex(result.index, fill_value=0)
    kept = clean['orders'].loc[clean['orders'].status.eq('delivered')].copy()
    kept['month'] = kept.order_ts_ist.dt.tz_localize(None).dt.strftime('%Y-%m-%d').str[:7]
    result['clean_gmv'] = kept.groupby('month').gmv.sum().reindex(result.index, fill_value=0)
    result['gap'] = result.dashboard_candidate - result.clean_gmv
    # No monthly dashboard export was supplied; the residual is not measurable.
    result['unexplained_gap'] = float('nan')
    reconciled = result.dashboard_candidate + result[['duplicate_adjustment','test_adjustment','cancelled_adjustment']].sum(axis=1)
    if not (reconciled.sub(result.clean_gmv).abs() < .001).all():
        raise ValueError('Bridge does not reconcile with clean.py delivered GMV')
    if result.index.duplicated().any() or len(result) < 2:
        raise ValueError('Monthly data must contain at least two distinct months')
    target.mkdir(parents=True, exist_ok=True)
    dest = target / 'monthly_gmv.csv'
    if dest.resolve() in {p.resolve() for p in files.values()}:
        raise ValueError('Cannot overwrite raw input')
    result.reset_index().to_csv(dest, index=False, float_format='%.10f')
    # Further summaries use the same cleaned delivered orders and never export IDs.
    import numpy as np
    import json
    x = kept.copy()
    x['date'] = x.order_ts_ist.dt.tz_localize(None).dt.normalize()
    x['late'] = x.delivered_minutes.gt(x.promised_minutes + 5)
    refund = clean['refunds'].groupby('order_id').amount_inr.sum()
    x['refund'] = x.order_id.map(refund).fillna(0)
    x['net'] = x.gmv - x.discount + x.delivery_fee
    x['discount_component'] = -x.discount
    x['goods_component'] = -.76 * x.gmv
    x['rider_component'] = -(32 + 1.5 * x.delivered_minutes)
    x['packaging_component'] = -6.
    x['gateway_component'] = -np.where(x.payment_method.isin(['UPI','card']), x.net * .018, 0.)
    x['refund_component'] = -x.refund
    components = ['gmv','discount_component','delivery_fee','goods_component','rider_component','packaging_component','gateway_component','refund_component']
    x['cm'] = x[components].sum(axis=1)
    x['negative'] = x.cm.lt(0)
    economics=x.groupby('month').agg(orders=('order_id','size'),gmv=('gmv','sum'),cm_total=('cm','sum'),cm_avg=('cm','mean'),loss_orders=('negative','sum'),late_orders=('late','sum'),refunds=('refund','sum'))
    economics['loss_share']=economics.loss_orders/economics.orders
    economics['late_share']=economics.late_orders/economics.orders
    economics.to_csv(target/'economics.csv',float_format='%.10f')
    x.groupby('month')[components].mean().to_csv(target/'margin_components.csv',float_format='%.10f')
    # Group every observed coupon separately, including orders without a coupon.
    x['coupon_group'] = x.coupon_code.fillna('No coupon').replace('', 'No coupon')
    coupons = x.groupby(['month','coupon_group']).agg(orders=('order_id','size'),total_discount=('discount','sum'),avg_discount=('discount','mean'),avg_gmv=('gmv','mean'),avg_cm=('cm','mean'))
    coupons['discount_per_all_orders'] = coupons.total_discount / coupons.index.get_level_values('month').map(economics.orders)
    coupons.to_csv(target/'coupon_economics.csv',float_format='%.10f')
    x['festival']=x.coupon_code.eq('FEST50')
    fest=x.groupby(['month','festival']).agg(orders=('order_id','size'),avg_gmv=('gmv','mean'),avg_discount=('discount','mean'),avg_cm=('cm','mean'),loss_orders=('negative','sum'))
    fest.to_csv(target/'festival.csv',float_format='%.10f')
    stores=clean['stores'][['store_id','city']]
    x=x.merge(stores,on='store_id',validate='many_to_one')
    city=x.groupby(['month','city']).agg(orders=('order_id','size'),refunds=('refund','sum'),refunded_orders=('refund',lambda a:a.gt(0).sum()),cm_avg=('cm','mean'))
    city.to_csv(target/'city_economics.csv',float_format='%.10f')
    ops=x.groupby(['month','store_id','city']).agg(orders=('order_id','size'),late=('late','sum'))
    ops['late_share']=ops.late/ops.orders
    ops.to_csv(target/'operations.csv',float_format='%.10f')
    x['week']=x.date-pd.to_timedelta(x.date.dt.weekday,unit='D')
    weekly=x.groupby(['week','store_id']).agg(orders=('order_id','size'),late=('late','sum'))
    weekly['late_share']=weekly.late/weekly.orders
    weekly.to_csv(target/'weekly_operations.csv',float_format='%.10f')
    ses=clean['app_sessions_daily'].copy(); ses=ses[ses.date_ist.between('2026-09-01','2026-11-30')]
    ses.groupby(['city','app_version']).agg(sessions=('sessions','sum'),orders=('orders_placed','sum')).to_csv(target/'app_conversion.csv')
    customer=clean['customers']; octcustomers=customer[(customer.signup_ts_ist>=pd.Timestamp('2026-10-01',tz='Asia/Kolkata')) & (customer.signup_ts_ist<pd.Timestamp('2026-11-01',tz='Asia/Kolkata'))]
    marketing=clean['marketing_spend']; marketing=marketing[marketing.date_ist.between('2026-10-01','2026-10-31')]
    paid=['google_ads','meta_ads','referral','influencer']
    cac=pd.DataFrame({'spend':marketing.groupby('channel').spend_inr.sum().reindex(paid),'signups':octcustomers.groupby('acquisition_channel').customer_id.nunique().reindex(paid)});cac['cac']=cac.spend/cac.signups;cac.index.name='channel';cac.to_csv(target/'marketing.csv',float_format='%.10f')
    # Retention is computed from first and next clean delivered orders, then aggregated.
    ordered=x.sort_values(['customer_id','order_ts_utc','order_id']).copy()
    ordered['next']=ordered.groupby('customer_id').order_ts_ist.shift(-1)
    first=ordered.drop_duplicates('customer_id').merge(customer[['customer_id','signup_ts_ist']],on='customer_id',validate='one_to_one')
    first=first[first.signup_ts_ist.ge(pd.Timestamp('2026-04-01',tz='Asia/Kolkata'))].copy()
    first['repeat']=(first['next']-first.order_ts_ist).dt.total_seconds().between(0,720*3600)
    cohort=first[first.date.between('2026-04-01','2026-08-31')].groupby('late').agg(customers=('customer_id','size'),repeats=('repeat','sum'))
    cohort['repeat_rate']=cohort.repeats/cohort.customers;cohort.to_csv(target/'retention.csv',float_format='%.10f')
    # Candidate refund network: same transparent threshold as Part A, no identities exported.
    refunded=x[x.refund.gt(0)]
    counts=refunded.groupby('customer_id').order_id.nunique()
    group=counts[counts.ge(10)].index
    suspected=refunded[refunded.customer_id.isin(group)]
    riders=suspected.groupby('rider_id').order_id.nunique(); leading=riders[riders.ge(100)]
    summary={'candidate_accounts':len(group),'candidate_refund_total':float(suspected.refund.sum()),'candidate_refunded_orders':len(suspected),'candidate_riders':int(len(leading))}
    (target/'refund_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    pre=set(x.loc[x.date.lt('2026-10-01'),'customer_id'])
    fest_orders=x[x.festival]; existing_fest=fest_orders[fest_orders.customer_id.isin(pre)]; ids=set(existing_fest.customer_id)
    before=x[x.customer_id.isin(ids)&x.date.between('2026-08-01','2026-09-30')]
    after=x[x.customer_id.isin(ids)&x.date.between('2026-10-01','2026-11-30')]
    july=first[first.date.between('2026-07-01','2026-07-31')]
    (target/'customer_summary.json').write_text(json.dumps({'fest_orders':len(fest_orders),'existing_fest_orders':len(existing_fest),'existing_accounts':len(ids),'before_avg_gmv':float(before.gmv.mean()),'after_avg_gmv':float(after.gmv.mean()),'july_customers':len(july),'july_repeats':int(july['repeat'].sum())},indent=2)+'\n')

    print(f'Wrote aggregate dashboard data to {target}; no order or customer rows.')


if __name__ == '__main__':
    main()
