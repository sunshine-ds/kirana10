"""Interactive Kirana10 GMV reconciliation using aggregate data only."""
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

DATA = Path(__file__).resolve().parent / 'data' / 'monthly_gmv.csv'
CRORE = 10_000_000
PLOT_CONFIG = {'displaylogo': False, 'modeBarButtonsToRemove': ['toImage', 'zoom2d', 'pan2d', 'select2d', 'lasso2d', 'autoScale2d', 'resetScale2d', 'hoverClosestCartesian', 'hoverCompareCartesian', 'toggleSpikelines']}
CAUSES = {
    'duplicate_adjustment': 'Exact duplicates',
    'test_adjustment': 'QA / S000 orders',
    'cancelled_adjustment': 'Cancelled orders',
}

st.set_page_config(page_title='Kirana10 | GMV bridge', page_icon='📊', layout='wide', initial_sidebar_state='collapsed')
if not DATA.exists():
    st.error('Aggregate data not found. Run `python build_data.py` from the project root, then reload this page.')
    st.stop()

try:
    data = pd.read_csv(DATA, parse_dates=['month']).sort_values('month').reset_index(drop=True)
except (ValueError, OSError) as exc:
    st.error(f'Could not load aggregate data: {exc}')
    st.stop()
required = {'month', 'dashboard_candidate', 'clean_gmv', 'gap', 'unexplained_gap', *CAUSES}
if not required.issubset(data.columns) or len(data) < 2 or data[list(required - {'unexplained_gap'})].isna().any().any():
    st.error('Aggregate data is incomplete. Run `python build_data.py` again.')
    st.stop()

data['month_label'] = data.month.dt.strftime('%b %Y')

def currency(value, suffix=''):
    return ('−' if value < 0 else '') + f'₹{abs(value):,.2f}' + suffix

def open_page(name):
    st.session_state['detail_open'] = name


def readable_figure(fig):
    """Keep axis labels legible and prevent long ticks from being clipped."""
    axis_text = {'size': 13, 'color': '#243b50'}
    title_text = {'size': 13, 'color': '#243b50'}
    fig.update_xaxes(tickfont=axis_text, title_font=title_text, automargin=True, ticks='outside')
    fig.update_yaxes(tickfont=axis_text, title_font=title_text, automargin=True, ticks='outside')
    fig.update_layout(font={'size': 13, 'color': '#243b50'},
                      height=max(fig.layout.height or 0, 300),
                      legend={'font': {'size': 12, 'color': '#243b50'}})
    return fig

import json
import plotly.express as px
folder=DATA.parent
needed=['economics.csv','margin_components.csv','festival.csv','city_economics.csv','operations.csv','weekly_operations.csv','app_conversion.csv','marketing.csv','retention.csv','refund_summary.json','customer_summary.json','coupon_economics.csv']
missing=[name for name in needed if not (folder/name).exists()]
if missing:
    st.warning('The detailed dashboard data is missing. Run `python build_data.py` again and refresh this page.')
    st.stop()
econ=pd.read_csv(folder/'economics.csv'); margins=pd.read_csv(folder/'margin_components.csv').set_index('month')
coupons=pd.read_csv(folder/'coupon_economics.csv'); fest=pd.read_csv(folder/'festival.csv'); cities=pd.read_csv(folder/'city_economics.csv'); ops=pd.read_csv(folder/'operations.csv'); weeks=pd.read_csv(folder/'weekly_operations.csv'); conv=pd.read_csv(folder/'app_conversion.csv',dtype={'app_version':str}); marketing=pd.read_csv(folder/'marketing.csv').rename(columns={'Unnamed: 0':'channel'}); retention=pd.read_csv(folder/'retention.csv'); refund=json.loads((folder/'refund_summary.json').read_text()); customers=json.loads((folder/'customer_summary.json').read_text())
sep=econ.set_index('month').loc['2026-09'];nov=econ.set_index('month').loc['2026-11']; octrow=econ.set_index('month').loc['2026-10']
comp={'gmv':'GMV','discount_component':'Discounts','delivery_fee':'Delivery fees','goods_component':'Goods cost','rider_component':'Rider payout','packaging_component':'Packaging','gateway_component':'Payment fees','refund_component':'Refunds'}
delta=(margins.loc['2026-11']-margins.loc['2026-09'])

from plotly.subplots import make_subplots
change=float(nov.cm_avg-sep.cm_avg)
discount=float(delta['discount_component'])
other=float(delta.sum()-discount)
share=abs(discount/change)*100 if change else 0
f=fest[fest.month.eq('2026-11') & fest.festival.eq(True)].iloc[0]
hyd=cities[cities.month.eq('2026-11') & cities.city.eq('Hyderabad')].iloc[0]
worst=ops[ops.month.eq('2026-11')].sort_values('late_share',ascending=False).iloc[0]
agg=conv.groupby(['city','app_version'])[['orders','sessions']].sum().reset_index()
agg['rate']=agg.orders/agg.sessions
city_rate=agg.pivot(index='city',columns='app_version',values='rate')
city_weight=agg.pivot(index='city',columns='app_version',values='sessions')['5.0']
adjusted=((city_rate['5.0']-city_rate['4.9'])*city_weight).sum()/city_weight.sum()*100
st.markdown("""<style>
[data-testid="stHeader"] {background: transparent;}
[data-testid="stAppViewContainer"] {background-color:#ffffff;color:#10263b;}
.block-container {padding-top: 0; padding-bottom: 1rem; max-width: 96%; padding-left:1rem; padding-right:1rem;}
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] {gap:.65rem;}
[data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"] {gap:.65rem;}
[data-testid="stMainBlockContainer"] h2 {font-size:1.2rem;}
[data-testid="stMainBlockContainer"] h3, [data-testid="stMainBlockContainer"] h4 {font-size:1rem;}
.story-section {font-size:.94rem;font-weight:700;line-height:1.45;color:#253645;margin:4px 0 6px;min-height:30px;padding:5px 0 7px;box-sizing:border-box;}
[data-testid="stMainBlockContainer"] p, [data-testid="stMainBlockContainer"] label {font-size:.84rem;line-height:1.38;}
[data-testid="stExpander"] details {border-color:#e4eaf0;border-radius:9px;}
[data-testid="stExpander"] summary {min-height:42px;}
.story-kicker {display:flex;align-items:center;gap:10px;color:#0d6f69;font-size:1rem;font-weight:700;letter-spacing:.025em;margin-bottom:.35rem}.story-kicker img {width:34px;height:34px;flex:none}
.story-title {color:#10263b;font-size:1.48rem;line-height:1.24;font-weight:750;letter-spacing:-.025em;margin-bottom:.2rem}
.story-subtitle {color:#718093;font-size:.77rem;margin-bottom:.55rem}
[data-testid="stMetric"] {background:#f7f9fb;border:1px solid #e9eef2;border-radius:9px;padding:8px 11px; min-height:88px; height:88px; box-sizing:border-box;}
[data-testid="stMetricValue"] {color:#10263b;font-size:1.5rem;line-height:1.15}
[data-testid="stMetricValue"] > div {font-size:1.5rem !important;line-height:1.15}
[data-testid="stMetricLabel"] p {font-size:.75rem !important;line-height:1.2}
[data-testid="stMetricDelta"] {font-size:.72rem !important}
.story-box {background:#f7f9fb;border:1px solid #e9eef2;border-radius:10px;padding:11px 14px;min-height:185px}
.story-box h3 {color:#10263b;font-size:.9rem;margin:0 0 4px}.story-box p{color:#6b7b8b;font-size:.76rem;line-height:1.4;margin:0 0 6px}
.bridge-label {display:flex;justify-content:space-between;color:#253c50;font-size:.78rem;font-weight:600;margin:7px 0 3px}
.bridge-track {height:10px;background:#e9eef2;border-radius:6px;overflow:hidden}.bridge-fill{height:100%;background:#db4545;border-radius:6px}
div.stButton > button {min-height:60px;width:100%;text-align:left;justify-content:flex-start;border:1px solid #e4eaf0;background:#fff;border-radius:9px;padding:7px 10px;box-shadow:0 2px 7px rgba(16,38,59,.04)}
div.stButton > button:hover {border-color:#0d9488;color:#0d8078}
.modebar-btn[data-title="Fullscreen"] {display:none !important;}
.next-strip{background:#f4f8f8;border:1px solid #e2eceb;border-left:3px solid #0d9488;border-radius:9px;padding:9px 12px;color:#294456;font-size:.79rem;line-height:1.5}
.next-actions{display:flex;flex-wrap:wrap;gap:4px 15px;align-items:center}
.next-action b{color:#087e77;margin-right:4px}
.next-arrow{color:#91a9aa;font-weight:700;font-size:1rem}
[data-testid="stAlert"] {padding:.5rem .75rem;border-radius:9px}
[data-testid="stExpander"] summary {min-height:38px;}
</style>""",unsafe_allow_html=True)
st.markdown(f'<div class="story-kicker"><img src="data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCA2NCA2NCI+PHJlY3Qgd2lkdGg9IjY0IiBoZWlnaHQ9IjY0IiByeD0iMTUiIGZpbGw9IiMwZDgwNzgiLz48cGF0aCBkPSJNMTMgMjVoMzhsLTQtMTBIMTd6IiBmaWxsPSIjYmRlY2UwIi8+PHBhdGggZD0iTTE3IDI4djIxaDMwVjI4IiBmaWxsPSJub25lIiBzdHJva2U9IndoaXRlIiBzdHJva2Utd2lkdGg9IjMuNSIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIvPjxwYXRoIGQ9Ik0yMyA0M3YtN205IDdWMzBtOSAxM3YtMTAiIHN0cm9rZT0id2hpdGUiIHN0cm9rZS13aWR0aD0iNCIgc3Ryb2tlLWxpbmVjYXA9InJvdW5kIi8+PC9zdmc+" alt="" />Kirana10 · board overview</div><div class="story-title">An average order loses {currency(abs(nov.cm_avg))}.</div><div class="story-subtitle">The growth story through November 2026 · clean delivered orders · IST</div>',unsafe_allow_html=True)
q1,q2,q3,q4=st.columns(4)
q1.metric('November GMV',f'₹{nov.gmv/CRORE:,.2f} cr',f'{(nov.gmv/sep.gmv-1)*100:+.2f}% vs Sep')
q2.metric('CM per order',currency(nov.cm_avg),f'{"-" if change<0 else "+"}₹{abs(change):,.2f} vs Sep')
q3.metric('Orders with negative CM',f'{nov.loss_share*100:.0f}%')
q4.metric('November contribution',currency(nov.cm_total/100000,' lakh'))
left,right=st.columns([1.25,1],gap='medium')
with left:
    st.markdown('<div class="story-section">Why margin fell · September to November</div>',unsafe_allow_html=True)
    vals=[float(sep.cm_avg),*[float(delta[k]) for k in comp],float(nov.cm_avg)]
    wf=go.Figure(go.Waterfall(
        orientation='h', y=['September CM',*comp.values(),'November CM'],
        measure=['absolute']+['relative']*len(comp)+['total'],
        x=vals[:-1]+[0], text=[currency(v) for v in vals], textposition='outside',
        connector={'line':{'color':'#aab9c2'}},
        decreasing={'marker':{'color':'#d84a4a'}}, increasing={'marker':{'color':'#0d9488'}},
        totals={'marker':{'color':'#183b56'}}))
    bridge_low=min(0,float(nov.cm_avg),float(sep.cm_avg)+float(delta.cumsum().min()))
    bridge_high=max(0,float(sep.cm_avg),float(sep.cm_avg)+float(delta.cumsum().max()))
    wf.update_layout(height=310,margin=dict(t=5,b=28,l=10,r=65),xaxis_title='Change in ₹ per delivered order',xaxis_range=[bridge_low*1.35,bridge_high+max(abs(change)*.5,10)],yaxis_autorange='reversed',paper_bgcolor='white',plot_bgcolor='white',showlegend=False,font={'color':'#465c6d','size':11})
    st.plotly_chart(readable_figure(wf),use_container_width=True,key='chart_10',config=PLOT_CONFIG)
    st.caption(f"Discounts accounted for {share:.0f}% of the ₹{abs(change):.2f} accounting decline; the other components together were {currency(other)} per order.")
with right:
    st.markdown('<div class="story-section">Growth and margin · April to November</div>',unsafe_allow_html=True)
    fig=make_subplots(rows=2,cols=1,shared_xaxes=True,vertical_spacing=.08,row_heights=[.48,.52])
    fig.add_trace(go.Scatter(x=econ.month,y=econ.gmv/CRORE,name='Clean GMV',mode='lines+markers',line={'color':'#183b56','width':3},marker={'size':6},hovertemplate='%{x}<br>GMV: ₹%{y:.2f} crore<extra></extra>'),row=1,col=1)
    fig.add_trace(go.Bar(x=econ.month,y=econ.cm_avg,name='CM per order',marker_color=['#d84a4a' if n<0 else '#0d9488' for n in econ.cm_avg],opacity=.85,hovertemplate='%{x}<br>CM: ₹%{y:.2f} / order<extra></extra>'),row=2,col=1)
    fig.update_yaxes(title_text='GMV · ₹ cr',rangemode='tozero',row=1,col=1,showgrid=False)
    fig.update_yaxes(title_text='CM · ₹ / order',rangemode='tozero',row=2,col=1,zeroline=True,zerolinecolor='#bdc9d1')
    fig.update_xaxes(tickmode='array',tickvals=econ.month,ticktext=pd.to_datetime(econ.month).dt.strftime('%b'),row=2,col=1)
    fig.update_layout(height=255,margin={'l':10,'r':10,'t':2,'b':5},paper_bgcolor='white',plot_bgcolor='white',showlegend=False,hovermode='x unified',font={'color':'#465c6d','size':11})
    st.plotly_chart(readable_figure(fig),use_container_width=True,key='chart_1',config=PLOT_CONFIG)
st.caption('Accounting changes are descriptive; campaign impact requires causal testing.')
st.markdown('<div class="story-section">Four signals behind the numbers</div>',unsafe_allow_html=True)
t1,t2,t3,t4=st.columns(4)
t1.button(f"**FEST50 · {currency(f.avg_discount)} / order**  \nNovember average discount →",key='tile_fest',on_click=open_page,args=('FEST50 and customers',),use_container_width=True)
t2.button(f"**Hyderabad · {currency(hyd.refunds/100000,' lakh')}**  \nNovember order refunds →",key='tile_refunds',on_click=open_page,args=('Refunds and stores',),use_container_width=True)
t3.button(f"**{worst.store_id} · {worst.late_share*100:.1f}% late**  \n{worst.city} dark store →",key='tile_store',on_click=open_page,args=('Refunds and stores',),use_container_width=True)
t4.button(f"**App v5.0 · {adjusted:+.2f} pp**  \nWithin-city conversion · board question →",key='tile_app',on_click=open_page,args=('App and marketing',),use_container_width=True)
st.markdown('<div class="story-section">Next 90 days</div>',unsafe_allow_html=True)
st.markdown('<div class="next-strip"><div class="next-actions"><span class="next-action"><b>01</b> Tighten the offer</span><span class="next-arrow" aria-hidden="true">→</span><span class="next-action"><b>02</b> Investigate refunds</span><span class="next-arrow" aria-hidden="true">→</span><span class="next-action"><b>03</b> Fix the late store</span><span class="next-arrow" aria-hidden="true">→</span><span class="next-action"><b>04</b> Test app &amp; channels</span></div></div>', unsafe_allow_html=True)

st.selectbox('Explore the details', ['Overview', 'FEST50 and customers', 'Refunds and stores', 'App and marketing', 'Appendix'], key='detail_open')

if st.session_state.detail_open == 'FEST50 and customers':
    st.subheader('FEST50 and repeat behaviour')
    st.markdown('**Compare every coupon**')
    coupon_months=sorted(coupons.month.unique())
    coupon_month=st.selectbox('Order month',coupon_months,index=len(coupon_months)-1,key='coupon_month')
    selected_coupons=coupons[coupons.month.eq(coupon_month)].copy()
    selected_coupons['Margin'] = selected_coupons.avg_cm.map(lambda value: 'Negative CM' if value < 0 else 'Positive CM')
    fest_chart, fest_table = st.columns(2)
    fig=px.bar(selected_coupons,x='coupon_group',y='avg_cm',color='Margin',color_discrete_map={'Negative CM':'#d84a4a','Positive CM':'#0d9488'},title='Average CM per delivered order',labels={'avg_cm':'₹ per order','coupon_group':'Coupon'})
    fig.update_layout(yaxis_rangemode='tozero',height=270,margin=dict(t=45,b=35,l=20,r=10),showlegend=False)
    fest_chart.plotly_chart(readable_figure(fig),use_container_width=True,key='chart_2',config=PLOT_CONFIG)
    coupon_table=selected_coupons[['coupon_group','orders','avg_gmv','avg_discount','avg_cm']].rename(columns={'coupon_group':'Coupon','orders':'Delivered orders','avg_gmv':'Avg GMV ₹','avg_discount':'Avg discount ₹','avg_cm':'Avg CM ₹'})
    fest_table.dataframe(coupon_table.round(2),hide_index=True,use_container_width=True,height=215,key='table_1')
    st.markdown('**All coupon groups · contribution to discount change**')
    comparison=coupons[coupons.month.isin(['2026-09','2026-11'])].pivot(index='coupon_group',columns='month',values='discount_per_all_orders').fillna(0)
    comparison=comparison.reindex(columns=['2026-09','2026-11'],fill_value=0)
    comparison['change']=comparison['2026-11']-comparison['2026-09']
    comparison=comparison.rename(columns={'2026-09':'Sep ₹ / all orders','2026-11':'Nov ₹ / all orders','change':'Increase ₹ / all orders'}).reset_index().rename(columns={'coupon_group':'Coupon'})
    st.dataframe(comparison.round(2),hide_index=True,use_container_width=True,key='coupon_bridge_table')
    st.caption('All observed coupon codes and no-coupon orders are included after official cleaning. Discount contribution is total discount for each group divided by all delivered orders in that month; the changes add to the total discount change. Differences are descriptive, not causal effects.')

    st.markdown('**Existing customers and FEST50**')
    a,b,c=st.columns(3);a.metric('FEST50 orders by existing customers',f"{customers['existing_fest_orders']/customers['fest_orders']*100:.2f}%");b.metric('Their Aug–Sep average GMV',f"₹{customers['before_avg_gmv']:.2f}");c.metric('Their Oct–Nov average GMV',f"₹{customers['after_avg_gmv']:.2f}")
    st.caption('Existing means a clean delivered order before 1 October IST; averages include all delivered orders for those FEST50 customers.')
    st.markdown('**Did customers order again within 30 days?**')
    st.write(f"July first-order cohort: {customers['july_customers']:,} customers; {customers['july_repeats']/customers['july_customers']*100:.2f}% returned within 720 hours.")
    retention_columns=st.columns(2)
    for column,(_,r) in zip(retention_columns,retention.iterrows()):
        label = 'Repeat rate after a late first delivery' if r['late'] else 'Repeat rate after an on-time first delivery'
        column.metric(label, f"{r['repeat_rate']*100:.2f}%")
        column.caption(f"{int(r['repeats']):,} of {int(r['customers']):,} customers placed another delivered order within 30 days.")
    st.caption('First orders April–August; signup on or after 1 April IST. Late means delivery took more than the promised time plus five minutes. Repeat means a next delivered order within 720 hours. Association does not prove lateness caused the difference.')

if st.session_state.detail_open == 'Refunds and stores':
    st.subheader('Refund concentration and delivery operations')
    month_filter, store_filter = st.columns(2)
    selected_month=month_filter.selectbox('Order month',sorted(econ.month.unique()),index=len(econ)-1,key='ops_month')
    cy=cities[cities.month.eq(selected_month)].sort_values('refunds',ascending=False)
    so=ops[ops.month.eq(selected_month)].sort_values('late_share',ascending=False).copy();so['late_pct']=so.late_share*100
    chosen=store_filter.selectbox('Inspect store',so.store_id.tolist(),key='store_choice');sw=weeks[weeks.store_id.eq(chosen)].copy();sw['late_pct']=sw.late_share*100
    refund_chart, late_chart, week_chart = st.columns(3)
    fig=px.bar(cy,x='city',y='refunds',title='Refunds by city',labels={'refunds':'₹','city':'City'});fig.update_layout(yaxis_rangemode='tozero',height=245,margin=dict(t=42,b=32,l=20,r=10));refund_chart.plotly_chart(readable_figure(fig),use_container_width=True, key='chart_3', config=PLOT_CONFIG)
    a,b,c=st.columns(3);a.metric('Candidate accounts',f"{refund['candidate_accounts']:,}");b.metric('Candidate refunds · whole period',f"₹{refund['candidate_refund_total']/100000:,.2f} lakh");c.metric('Candidate riders',refund['candidate_riders'])
    st.caption('Candidate network: at least 10 refunded delivered orders per account; riders with at least 100 refunded orders among these accounts. This is a heuristic, not proof of abuse or the hidden ground truth.')
    st.markdown('**Store late-delivery share**')
    late_chart.plotly_chart(readable_figure(px.bar(so.head(10),x='store_id',y='late_pct',hover_data=['city','orders','late'],labels={'late_pct':'Late deliveries (%)','store_id':'Store'},title='Highest late shares; top 10').update_layout(yaxis_rangemode='tozero',height=245,margin=dict(t=42,b=32,l=20,r=10))),use_container_width=True, key='chart_4', config=PLOT_CONFIG)
    week_chart.plotly_chart(readable_figure(px.line(sw,x='week',y='late_pct',markers=True,labels={'late_pct':'Late deliveries (%)','week':'Week starting Monday'},title=f'{chosen}: weekly late share').update_layout(height=245,margin=dict(t=42,b=32,l=20,r=10))),use_container_width=True, key='chart_5', config=PLOT_CONFIG)
    st.caption('Late = actual delivery time > promise + 5 minutes. Weekly observations near the dataset boundaries can be partial weeks.')

if st.session_state.detail_open == 'App and marketing':
    st.subheader('Other board questions: app and marketing')
    st.info('These are included because the CEO asked about rolling back v5.0 and where to spend marketing. The data does not establish that the app caused the CM decline. Marketing spend is outside the supplied contribution-margin model.')
    st.markdown('**App conversion: compare within each city**')
    conv['rate']=conv.orders/conv.sessions; pivot=conv.pivot(index='city',columns='app_version',values='rate'); weights=conv.pivot(index='city',columns='app_version',values='sessions');overall=conv.groupby('app_version')[['orders','sessions']].sum();overall['rate']=overall.orders/overall.sessions;weighted=((pivot['5.0']-pivot['4.9'])*weights['5.0']).sum()/weights['5.0'].sum()
    a,b,c=st.columns(3);a.metric('v4.9 overall conversion',f"{overall.loc['4.9','rate']*100:.3f}%");b.metric('v5.0 overall conversion',f"{overall.loc['5.0','rate']*100:.3f}%");c.metric('Within-city difference',f'{weighted*100:+.3f} pp',help='Weighted by each city’s v5.0 sessions')
    conversion_chart, cac_chart = st.columns(2)
    conv['conversion_pct']=conv.rate*100;conversion_chart.plotly_chart(readable_figure(px.bar(conv,x='city',y='conversion_pct',color='app_version',barmode='group',labels={'conversion_pct':'Conversion (%)','city':'City','app_version':'Version'},title='City-level conversion · September–November').update_layout(yaxis_rangemode='tozero',height=255,margin=dict(t=42,b=32,l=20,r=10))),use_container_width=True, key='chart_6', config=PLOT_CONFIG)
    st.caption('The weighted city comparison is observational, not a randomized experiment; it does not prove a version effect.')
    st.subheader('October paid-channel acquisition cost')
    cac_chart.plotly_chart(readable_figure(px.bar(marketing,x='channel',y='cac',hover_data=['spend','signups'],labels={'cac':'₹ per signup','channel':'Acquisition channel'},title='Spend ÷ attributed signups').update_layout(yaxis_rangemode='tozero',height=255,margin=dict(t=42,b=32,l=20,r=10))),use_container_width=True, key='chart_7', config=PLOT_CONFIG)
    st.dataframe(marketing.round(2),hide_index=True,use_container_width=True, key='table_2')
    st.caption('CAC is not lifetime value or incremental acquisition cost. Channel mix, retention and margin must be considered before reallocating spend.')

if st.session_state.detail_open == 'Appendix':
    tab_gmv, tab_margin, tab_plan = st.tabs(['GMV reconciliation', 'Why margins fell', 'Full 90-day plan'])
    with tab_gmv:
        st.info('Dashboard GMV is a candidate reconstruction, not an observed dashboard export. Actual monthly dashboard values are unavailable; the unexplained gap is unknown.')
        selected = st.selectbox('Select month', data.month_label.tolist(), index=len(data)-1, key='gmv_month')
        row = data.loc[data.month_label.eq(selected)].iloc[0]
        start, end = data.iloc[0], data.iloc[-1]
        growth = (end.clean_gmv / start.clean_gmv - 1) * 100 if start.clean_gmv else float('nan')
        a, b, c, d = st.columns(4)
        a.metric('Candidate dashboard GMV', f'₹{row.dashboard_candidate/CRORE:,.2f} cr')
        b.metric('Clean delivered GMV', f'₹{row.clean_gmv/CRORE:,.2f} cr')
        c.metric('Candidate-to-clean gap', f'₹{row.gap/CRORE:,.2f} cr', help=f'₹{row.gap:,.2f} for {selected}')
        d.metric(f'Clean growth · {start.month_label} to {end.month_label}', f'{growth:,.2f}%')

        gmv_chart, waterfall_chart = st.columns(2)
        line = go.Figure()
        for col, label, color in [('dashboard_candidate','Candidate dashboard','#2563eb'), ('clean_gmv','Clean delivered','#0d9488')]:
            line.add_trace(go.Scatter(x=data.month, y=data[col]/CRORE, mode='lines+markers', name=label, line={'color':color,'width':3}, hovertemplate='%{x|%b %Y}<br>₹%{y:.3f} crore<extra>%{fullData.name}</extra>'))
        line.update_layout(title='Monthly GMV', yaxis={'title':'₹ crore','rangemode':'tozero'}, xaxis_title='IST order month', hovermode='x unified', legend={'orientation':'h'}, height=255, margin={'t':42,'b':32,'l':20,'r':10})
        gmv_chart.plotly_chart(readable_figure(line), use_container_width=True, key='chart_8', config=PLOT_CONFIG)

        bars = [row.dashboard_candidate, *(row[key] for key in CAUSES), row.clean_gmv]
        water = go.Figure(go.Waterfall(
            x=['Candidate dashboard', *CAUSES.values(), 'Clean delivered'],
            measure=['absolute'] + ['relative'] * len(CAUSES) + ['total'],
            y=[value/CRORE for value in bars[:-1]] + [0],
            text=[f'₹{value/CRORE:,.3f} cr' for value in bars],
            textposition='outside', connector={'line': {'color':'#94a3b8'}},
            increasing={'marker':{'color':'#2563eb'}}, decreasing={'marker':{'color':'#ef4444'}}, totals={'marker':{'color':'#0d9488'}},
            hovertemplate='%{x}<br>₹%{y:.3f} crore<extra></extra>',
        ))
        water.update_layout(title=f'{selected}: candidate dashboard to clean GMV', yaxis={'title':'₹ crore','rangemode':'tozero','range':[0, max(row.dashboard_candidate,row.clean_gmv)/CRORE*1.15]}, showlegend=False, height=255, margin={'t':42,'b':48,'l':20,'r':10})
        waterfall_chart.plotly_chart(readable_figure(water), use_container_width=True, key='chart_9', config=PLOT_CONFIG)
        st.caption('Adjustments are sequential: remove exact duplicates, then QA/S000, then cancellations. The Pune unit conversion is applied before the candidate starting value; raw mixed-unit sums are not valid rupee amounts.')

        st.subheader('Monthly reconciliation by cause')
        show = data[['month_label', *CAUSES, 'gap']].copy()
        show.columns = ['Month', *CAUSES.values(), 'Candidate-to-clean gap']
        for col in show.columns[1:]:
            show[col] = show[col].map(lambda v: f'₹{v/CRORE:,.4f} cr')
        st.dataframe(show, hide_index=True, use_container_width=True, key='table_3')
        st.caption('Negative values reduce GMV. The actual dashboard export was not supplied, so its unexplained residual cannot be measured.')


    with tab_margin:
        st.subheader('September to November: contribution margin bridge')
        st.caption('The full margin waterfall is displayed at the top of the dashboard.')
        st.caption('Bars are accounting changes, not independent causal effects. Goods cost and gateway fees move with GMV and net revenue. The axis includes zero and negative margins.')
        st.dataframe(pd.DataFrame({'Component':list(comp.values()),'Sep ₹/order':[margins.loc['2026-09',k] for k in comp],'Nov ₹/order':[margins.loc['2026-11',k] for k in comp],'Change ₹/order':[delta[k] for k in comp]}).round(2),hide_index=True,use_container_width=True,height=300,key='table_4')
        st.info(f"Refunds remained material, but their per-order effect improved by ₹{delta['refund_component']:.2f} from September to November. Total CM was {currency(octrow.cm_total/100000, ' lakh')} in October and {currency(nov.cm_total/100000, ' lakh')} in November.")

    with tab_plan:
        f=fest[(fest.month.eq('2026-11')) & fest.festival.eq(True)].iloc[0]
        hy=cities[(cities.month.eq('2026-11')) & cities.city.eq('Hyderabad')].iloc[0]
        worst=ops[ops.month.eq('2026-11')].sort_values('late_share',ascending=False).iloc[0]
        app_city=conv.pivot(index='city',columns='app_version',values='orders') / conv.pivot(index='city',columns='app_version',values='sessions')
        weights=conv.pivot(index='city',columns='app_version',values='sessions')['5.0']
        difference=((app_city['5.0']-app_city['4.9'])*weights).sum()/weights.sum()*100
        st.markdown("""<style>
        .plan-intro{background:linear-gradient(115deg,#102c46,#145b64);border-radius:10px;padding:10px 13px;color:#fff;margin:3px 0 6px}
        .plan-intro h2{color:#fff;margin:0 0 4px;font-size:1.05rem}.plan-intro p{color:#d8e8ec;margin:0;font-size:.78rem;line-height:1.4}
        .plan-card{background:#fff;border:1px solid #e3eaf0;border-radius:9px;padding:9px 11px;min-height:118px;height:auto;box-sizing:border-box;box-shadow:0 2px 7px rgba(16,44,70,.04)}
        .plan-tag{font-size:.73rem;letter-spacing:.09em;font-weight:700;color:#087d77;text-transform:uppercase}
        .plan-title{font-size:.88rem;font-weight:700;color:#112b40;margin:4px 0}.plan-copy{color:#536779;font-size:.77rem;line-height:1.4}
        .plan-evidence{color:#0c706b;font-weight:600;font-size:.75rem;margin-top:6px}.plan-measure{color:#344f61;font-size:.75rem;margin-top:5px}
        .plan-strip{background:#f3f7fa;border:1px solid #e1ebf0;border-radius:9px;padding:9px 12px;color:#365064;font-size:.8rem;line-height:1.45}
        </style>""",unsafe_allow_html=True)
        st.markdown("""<div class="plan-intro"><div class="plan-tag" style="color:#7ee3d5">ACTION ROADMAP · NEXT 90 DAYS</div><h2>Stabilise the economics. Then scale what works.</h2><p>A practical sequence for promotion, refunds, operations and growth—grounded in the observed data.</p></div>""",unsafe_allow_html=True)
        c1,c2,c3=st.columns(3)
        c1.metric('November CM per order',currency(nov.cm_avg))
        c2.metric('FEST50 delivered orders',f"{int(f.orders):,}")
        c3.metric('Hyderabad refunds · November',f'₹{hy.refunds/100000:,.2f} lakh')
        st.markdown('### Prioritised actions')
        cards=[
            ('01 · DAYS 1–30','Tighten the FEST50 offer','Test a narrower offer against a holdout; protect demand and measure incremental contribution.',f"Evidence: ₹{f.avg_discount:,.2f} average discount per FEST50 order in November.",'Measure: incremental CM per eligible customer and order conversion.'),
            ('02 · DAYS 1–30','Investigate concentrated refunds','Review candidate accounts, riders and refund controls without blocking valid customer claims.',f"Evidence: ₹{hy.refunds/100000:,.2f} lakh in Hyderabad refunds attributed to November orders.",'Measure: validated prevented losses and legitimate-refund service levels.'),
            ('03 · DAYS 1–60','Stabilise the late store','Investigate picking, staffing and dispatch at the highest-lateness store; monitor weekly.',f"Evidence: {worst.store_id} had {worst.late_share*100:.2f}% late deliveries in November.",'Measure: weekly late share, delivery time and customer repeat.'),
            ('04 · DAYS 15–90','Validate app and channel decisions','Run city-aware version tests and compare channel quality before moving marketing spend.',f"Evidence: within-city v5.0 conversion difference was {difference:+.3f} percentage points.",'Measure: incremental conversions, CAC, retention and cohort CM.'),
            ('05 · DAYS 1–90','Restore confidence in reporting','Correct POS units at ingestion and monitor duplicate, test-order and timestamp controls.','Evidence: the candidate GMV bridge includes cancellations, QA and duplicates.','Measure: monthly reconciliation gap and data-quality exceptions.'),
        ]
        for start_index in range(0,len(cards),3):
            columns=st.columns(3)
            for column,card in zip(columns,cards[start_index:start_index+3]):
                tag,title,description,evidence,measure=card
                column.markdown(f'<div class="plan-card"><div class="plan-tag">{tag}</div><div class="plan-title">{title}</div><div class="plan-copy">{description}</div><div class="plan-evidence">{evidence}</div><div class="plan-measure">{measure}</div></div>',unsafe_allow_html=True)
        st.markdown('### Explore the monthly impact')
        st.markdown('<div class="plan-strip"><b>Scenario, not a forecast.</b> Choose your own assumptions below. The calculations hold November volume fixed and do not establish that these savings are achievable.</div>',unsafe_allow_html=True)
        left,right=st.columns(2)
        with left:
            st.markdown('**Promotion scenario**')
            reduction=st.number_input('Lower discount per FEST50 order (₹)',min_value=0.0,max_value=float(f.avg_discount),value=None,placeholder='Enter an assumed ₹ reduction',step=1.0,key='plan_discount_reduction',help='Illustrative reduction in the average discount. Order volume is held constant.')
            if reduction is None:
                st.info('Enter a discount reduction to see the illustrative amount.')
            else:
                st.metric('Illustrative gross discount reduction',f"₹{reduction*int(f.orders):,.2f}")
                st.caption(f"Calculation: ₹{reduction:,.2f} × {int(f.orders):,} November FEST50 orders. Excludes changes in demand, fees and implementation costs.")
        with right:
            st.markdown('**Refund scenario**')
            avoided=st.number_input('Assumed share of Hyderabad refunds prevented (%)',min_value=0,max_value=100,value=None,placeholder='Enter an assumed percentage',step=1,key='plan_refund_share',help='Hypothetical; not a finding that refunds are invalid.')
            if avoided is None:
                st.info('Enter an assumed percentage to see the illustrative amount.')
            else:
                st.metric('Illustrative gross refund reduction',f"₹{hy.refunds*avoided/100:,.2f}")
                st.caption(f"Calculation: {avoided}% × ₹{hy.refunds:,.2f} refunds on November Hyderabad orders. Actual recoverability is unknown; protect legitimate claims.")
        st.caption('Scenario values are not causal estimates or approved targets. Do not add them as a forecast: customer behaviour, overlap, costs and payment effects are not modelled. Other actions still need validated monthly impact estimates for the board report.')
