"""Prepare Part A data without changing raw CSVs.

Usage: python3 clean.py [--input-dir DIR] [--output-dir DIR]
Requires pandas. Outputs are derived CSV files; timestamps remain in UTC and
additional *_ist columns provide timezone-aware IST timestamps.
"""
import argparse
from pathlib import Path
import local_deps  # Adds the optional project-local dependencies.
import pandas as pd

TABLES = ('orders', 'customers', 'refunds', 'marketing_spend', 'stores', 'app_sessions_daily')
MONEY = ('gmv', 'discount', 'delivery_fee')


def to_ist(values):
    """Convert explicit UTC instants to IST; invalid or missing timestamps fail."""
    converted = pd.to_datetime(values, utc=True, errors='raise')
    if converted.isna().any():
        raise ValueError('Missing UTC timestamp: resolve explicitly before cleaning')
    return converted.dt.tz_convert('Asia/Kolkata')


def convert_pos_units(orders):
    """Apply the documented, evidence-based POS hypothesis to order money only."""
    x = orders.copy()
    date = to_ist(x['order_ts_utc'])
    affected = x['store_id'].isin(['P01', 'P02', 'P03']) & (date >= pd.Timestamp('2026-09-15', tz='Asia/Kolkata'))
    for col in MONEY:
        x.loc[affected, col] = pd.to_numeric(x.loc[affected, col], errors='raise') / 100
    return x, affected


def _report(step, before, after):
    print(f'{step}: {before:,} -> {after:,} rows (removed {before-after:,})')


def clean_tables(tables):
    """Apply the Part A definition, retaining cancelled rows and unrelated outliers."""
    data = {}
    for name in TABLES:
        raw = tables[name]
        deduped = raw.drop_duplicates().copy()
        _report(f'{name}: exact duplicates', len(raw), len(deduped))
        data[name] = deduped

    customers, orders = data['customers'], data['orders']
    qa = customers['customer_id'].fillna('').astype(str).str.startswith('QA')
    data['customers'] = customers.loc[~qa].copy()
    _report('customers: QA accounts', len(customers), len(data['customers']))
    test_order = orders['customer_id'].fillna('').astype(str).str.startswith('QA') | orders['store_id'].eq('S000')
    excluded_order_ids = set(orders.loc[test_order, 'order_id'])
    kept_order_ids = set(orders.loc[~test_order, 'order_id'])
    if excluded_order_ids & kept_order_ids:
        raise ValueError('An order ID appears on both excluded and retained rows; cannot safely filter refunds')
    data['orders'] = orders.loc[~test_order].copy()
    _report('orders: QA accounts or S000', len(orders), len(data['orders']))
    stores = data['stores']
    data['stores'] = stores.loc[~stores['store_id'].eq('S000')].copy()
    _report('stores: S000', len(stores), len(data['stores']))
    refunds = data['refunds']
    data['refunds'] = refunds.loc[~refunds['order_id'].isin(excluded_order_ids)].copy()
    _report('refunds: linked to excluded test orders', len(refunds), len(data['refunds']))
    # Orphan refunds are kept and flagged rather than silently dropped.
    orphans = ~data['refunds']['order_id'].isin(kept_order_ids)
    print(f'refunds: {orphans.sum():,} orphan rows retained for investigation')

    before = len(data['orders'])
    data['orders'], affected = convert_pos_units(data['orders'])
    _report('orders: POS unit conversion (no rows removed)', before, len(data['orders']))
    print(f'orders: {affected.sum():,} rows converted from paise to rupees in {", ".join(MONEY)}')
    for name in TABLES:
        for col in [c for c in data[name].columns if c.endswith('_utc')]:
            data[name][col[:-4] + '_ist'] = to_ist(data[name][col])
        _report(f'{name}: add IST timestamp columns (no rows removed)', len(data[name]), len(data[name]))
    print('Extra cleaning: none. Cancelled orders, pre-signup orders, shared devices and unmatched records are retained.')
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-dir', type=Path, default=Path('.'))
    parser.add_argument('--output-dir', type=Path, default=Path('cleaned_part_a'))
    args = parser.parse_args()
    source = args.input_dir.resolve()
    destination = args.output_dir.resolve()
    if source == destination:
        parser.error('output directory must differ from input directory')
    # Avoid overwriting raw files even when input and output directories differ by symlink.
    for name in TABLES:
        if (destination / f'{name}.csv').resolve() == (source / f'{name}.csv').resolve():
            parser.error('output path would overwrite a raw input file')
    marker = destination / '.kirana_part_a_output'
    if any((destination / f'{name}.csv').exists() for name in TABLES) and not marker.is_file():
        parser.error('output contains CSV files without a cleaning-output marker; refusing to overwrite')
    tables = {name: pd.read_csv(source / f'{name}.csv', dtype={'pincode': 'string', 'app_version': 'string'}) for name in TABLES}
    cleaned = clean_tables(tables)
    destination.mkdir(parents=True, exist_ok=True)
    marker.write_text('Derived Kirana10 Part A data; safe to regenerate.\n')
    for name, frame in cleaned.items():
        frame.to_csv(destination / f'{name}.csv', index=False)
        print(f'{name}: wrote {len(frame):,} rows to {destination / (name + ".csv")}')


if __name__ == '__main__':
    main()
