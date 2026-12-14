import json, sqlite3
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st
ROOT=Path(__file__).resolve().parent; OUT=ROOT/'output'; DATA=ROOT/'data'
st.set_page_config(page_title='Network KPI Command Centre',layout='wide')
st.title('Mobile Network KPI Command Centre')
st.caption('480 cells · 5-minute KPIs · 48-hour monitoring window')
required=['summary.json','incidents.json','sleeping_cells.json','heatmap.json']
if not all((OUT/x).exists() for x in required):
    st.warning('Analytics are not generated yet. Run: python pipeline.py --workers 4 && python analyze.py')
    st.stop()
summary=json.loads((OUT/'summary.json').read_text()); incidents=json.loads((OUT/'incidents.json').read_text()); sleepers=json.loads((OUT/'sleeping_cells.json').read_text())
heat=pd.read_json(OUT/'heatmap.json')
cells=pd.read_csv(DATA/'cells.csv')
a,b,c,d=st.columns(4)
a.metric('Traffic carried',f"{summary['total_traffic_gb']:,.1f} GB")
b.metric('Unplanned site incidents',summary['unplanned_site_incidents'])
c.metric('Planned site incidents',summary['planned_site_incidents'])
d.metric('Sleeping-cell suspects',summary['sleeping_cell_suspects'])
st.info(summary['dictionary_correction'])
t1,t2,t3=st.tabs(['Incidents','Cell activity map','Sleeping cells'])
with t1:
    st.subheader('Site incidents')
    if incidents:
        df=pd.DataFrame(incidents); df['classification']=df.planned.map({True:'Planned',False:'Unplanned'})
        st.dataframe(df[['site_id','start','end','duration_min','classification','cells','maintenance_tickets']],use_container_width=True,hide_index=True)
        fig=px.bar(df,x='site_id',y='duration_min',color='classification',title='Incident duration by site',labels={'duration_min':'Duration (minutes)'})
        st.plotly_chart(fig,use_container_width=True)
    else: st.success('No incidents detected.')
with t2:
    st.subheader('All-cell activity over time')
    st.caption('Heatmap: each row is a cell; each column is a 5-minute interval. Dark/blank cells indicate no measured traffic. This is a logical cell map because the supplied cell catalogue has no geographic coordinates.')
    selected=cells.sort_values(['site_id','cell_id']).cell_id.tolist()
    matrix=heat.pivot(index='cell_id',columns='ts',values='traffic_mb').reindex(selected)
    fig=px.imshow(matrix,aspect='auto',color_continuous_scale='Viridis',labels={'x':'5-minute interval','y':'Cell','color':'Traffic (MB)'},title='Traffic heatmap – 480 cells × 576 intervals')
    fig.update_layout(height=850); st.plotly_chart(fig,use_container_width=True)
with t3:
    st.subheader('Sleeping-cell suspects')
    st.caption('Flagged when a cell is available but has zero traffic for at least 30 minutes, while the same 5-minute slots on the previous day carried more than 1 MB each.')
    if sleepers:
        st.dataframe(pd.DataFrame(sleepers),use_container_width=True,hide_index=True)
    else: st.success('No sleeping-cell suspects detected.')
    st.subheader('Evidence')
    for x in sleepers:
        with st.expander(f"{x['cell_id']} · {x['duration_min']} min · {x['start']}"):
            st.write(f"Site: {x['site_id']} | Vendor: {x['vendor']}")
            st.write(f"Previous-day traffic during these matching slots: {x['previous_day_traffic_gb']} GB")
            st.write(f"Availability: {x['availability_pct']}% | Mean PRB: {x['mean_prb_pct']}% | Mean connected users: {x['mean_rrc_conn']}")
            st.write(x['evidence'])
st.divider()
st.caption('Traffic is derived from running-counter deltas in event-time order. A negative delta is treated as a counter reset; the new reading is counted as traffic. Missing rows are not outages.')
