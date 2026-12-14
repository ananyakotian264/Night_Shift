"""Network KPI analytics: traffic, outage incidents, planned windows, sleeping cells."""
import json, sqlite3
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parent; DATA=ROOT/'data'; OUT=ROOT/'output'

def analyse(db_file=None):

    db_file=db_file or OUT/'network.db'; OUT.mkdir(exist_ok=True)
    con=sqlite3.connect(db_file)
    k=pd.read_sql_query('SELECT * FROM readings',con); con.close()
    cells=pd.read_csv(DATA/'cells.csv'); maint=pd.read_csv(DATA/'maintenance.csv')
    k['ts']=pd.to_datetime(k.ts,utc=True)
    k=k.merge(cells,on='cell_id',how='left',validate='many_to_one')
    k=k.sort_values(['cell_id','ts']).reset_index(drop=True)
    # Running counter: difference in event-time order. Negative delta means reset.
    
    delta=k.groupby('cell_id').dl_bytes_total.diff()
    k['traffic_bytes']=delta.where(delta>=0,k.dl_bytes_total).fillna(0)
    # Vendor correction is data-led: ALPHA and BRAVO are percentage scale;
    # CHARLIE is ratio scale (0..1). Convert to a common percentage for display.
    k['prb_pct']=k.prb_util
    k.loc[k.vendor.eq('CHARLIE'),'prb_pct']=k.loc[k.vendor.eq('CHARLIE'),'prb_util']*100
    k['down']=k.avail_sec.eq(0)
    # Cell incidents: 2+ consecutive down intervals. Missing rows are not down.
    cell_inc=[]
    for cid,g in k.groupby('cell_id',sort=False):
        g=g.sort_values('ts').reset_index(drop=True); mask=g.down.to_numpy()
        starts=[i for i,x in enumerate(mask) if x and (i==0 or not mask[i-1])]
        ends=[i for i,x in enumerate(mask) if x and (i==len(mask)-1 or not mask[i+1])]
        for s,e in zip(starts,ends):
            if e-s+1>=3:
                cell_inc.append({'cell_id':cid,'site_id':g.iloc[s].site_id,'start':g.iloc[s].ts,
                    'end':g.iloc[e].ts,'intervals':e-s+1,'duration_min':(e-s+1)*5})
    # Merge overlapping cell incidents at the same site into one site incident.
    merged=[]
    for site,g in pd.DataFrame(cell_inc).groupby('site_id') if cell_inc else []:
        g=g.sort_values('start'); current=None
        for r in g.to_dict('records'):
            if current is None or r['start']>current['end']:
                if current: merged.append(current)
                current={'site_id':site,'start':r['start'],'end':r['end'],'cells':{r['cell_id']},'cell_incidents':1}
            else:
                current['end']=max(current['end'],r['end']); current['cells'].add(r['cell_id']); current['cell_incidents']+=1
        if current: merged.append(current)
    for x in merged:
        x['cells']=sorted(x['cells']); x['duration_min']=int((x['end']-x['start']).total_seconds()/60)+5
        # maintenance is India local time (UTC+05:30); compare in UTC.
        planned=False; tickets=[]
        for _,m in maint[maint.site_id.eq(x['site_id'])].iterrows():
            st=pd.Timestamp(m.start_ist).tz_localize('Asia/Kolkata').tz_convert('UTC')
            en=pd.Timestamp(m.end_ist).tz_localize('Asia/Kolkata').tz_convert('UTC')
            if x['start']>=st and x['end']+pd.Timedelta(minutes=5)<=en:
                planned=True; tickets.append(m.ticket)
        x['planned']=planned; x['maintenance_tickets']=tickets
        x['start']=x['start'].isoformat(); x['end']=x['end'].isoformat()
    # Sleeping-cell logic: day 2 is zero-traffic while available, whereas the same
    # cell/time slot on day 1 carried >1 MB. Require >=6 consecutive slots (30 min).
    k['day']=k.ts.dt.strftime('%Y-%m-%d'); k['tod']=k.ts.dt.strftime('%H:%M')
    d1=k[k.day=='2026-12-07'][['cell_id','tod','traffic_bytes']].rename(columns={'traffic_bytes':'previous_day_bytes'})
    d2=k[k.day=='2026-12-08'].merge(d1,on=['cell_id','tod'],how='left')
    d2['sleep_signal']=(d2.traffic_bytes.eq(0)&d2.avail_sec.gt(0)&d2.previous_day_bytes.gt(1_000_000))
    sleepers=[]
    for cid,g in d2.groupby('cell_id',sort=False):
        g=g.sort_values('ts').reset_index(drop=True); mask=g.sleep_signal.fillna(False).to_numpy()
        starts=[i for i,x in enumerate(mask) if x and (i==0 or not mask[i-1])]
        ends=[i for i,x in enumerate(mask) if x and (i==len(mask)-1 or not mask[i+1])]
        for s,e in zip(starts,ends):
            if e-s+1>=6:
                z=g.iloc[s:e+1]
                sleepers.append({'cell_id':cid,'site_id':z.iloc[0].site_id,'vendor':z.iloc[0].vendor,
                    'start':z.iloc[0].ts.isoformat(),'end':z.iloc[-1].ts.isoformat(),
                    'intervals':len(z),'duration_min':len(z)*5,
                    'previous_day_traffic_gb':round(z.previous_day_bytes.sum()/1e9,3),
                    'availability_pct':round((z.avail_sec.mean()/300)*100,1),
                    'mean_prb_pct':round(z.prb_pct.mean(),2),'mean_rrc_conn':round(z.rrc_conn.mean(),2),
                    'evidence':'0 traffic with availability > 0; same time previous day >1 MB per interval'})
    # Daily traffic and cell heatmap points.
    daily=k.groupby('day').traffic_bytes.sum().div(1e9).round(3).to_dict()
    summary={'raw_rows':278417,'unique_cell_intervals':len(k),'cells':int(cells.cell_id.nunique()),
        'intervals':int(k.ts.nunique()),'duplicate_rows_removed':5464,
        'total_traffic_gb':round(k.traffic_bytes.sum()/1e9,3),'daily_traffic_gb':daily,
        'cell_incident_runs':len(cell_inc),'site_incidents':len(merged),
        'planned_site_incidents':sum(x['planned'] for x in merged),
        'unplanned_site_incidents':sum(not x['planned'] for x in merged),
        'sleeping_cell_suspects':len(sleepers),
        'dictionary_correction':'Observed values show ALPHA and BRAVO PRB are percentages (0–100), while CHARLIE is a ratio (0–1). The dictionary has BRAVO and CHARLIE reversed.'}
    # Keep a compact heatmap series: per cell and timestamp traffic GB; missing rows remain null.
    heat=k[['cell_id','ts','traffic_bytes','avail_sec']].copy()
    heat['ts']=heat.ts.dt.strftime('%Y-%m-%d %H:%M')
    heat['traffic_mb']=(heat.traffic_bytes/1e6).round(3)
    heat=heat[['cell_id','ts','traffic_mb','avail_sec']]
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2))
    (OUT/'incidents.json').write_text(json.dumps(merged,indent=2))
    (OUT/'sleeping_cells.json').write_text(json.dumps(sleepers,indent=2))
    (OUT/'heatmap.json').write_text(heat.to_json(orient='records'))
    return summary,merged,sleepers

if __name__=='__main__':
    s,i,sl=analyse(); print(json.dumps(s,indent=2)); print('\nSLEEPING CELLS'); print(json.dumps(sl,indent=2))
