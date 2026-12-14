"""Streaming KPI ingestion with bounded batches, worker threads and SQLite deduplication."""
from __future__ import annotations
import argparse, csv, json, os, sqlite3, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
OUT = ROOT / 'output'

SCHEMA = '''CREATE TABLE IF NOT EXISTS readings (
 cell_id TEXT NOT NULL, ts TEXT NOT NULL, ingest_seq INTEGER NOT NULL,
 dl_bytes_total INTEGER NOT NULL, prb_util REAL, rrc_conn REAL,
 drop_calls REAL, call_attempts REAL, avail_sec INTEGER NOT NULL,
 PRIMARY KEY(cell_id, ts));'''

def parse_batch(rows):
    """Worker-side parsing/validation. Keeps the raw input in small batches."""
    cleaned=[]
    for r in rows:
        try:
            ts=datetime.fromisoformat(r['ts'].replace('Z','+00:00')).astimezone(timezone.utc).isoformat()
            cleaned.append((r['cell_id'], ts, int(r['ingest_seq']), int(r['dl_bytes_total']),
                None if r['prb_util']=='' else float(r['prb_util']),
                None if r['rrc_conn']=='' else float(r['rrc_conn']),
                None if r['drop_calls']=='' else float(r['drop_calls']),
                None if r['call_attempts']=='' else float(r['call_attempts']), int(r['avail_sec'])))
        except (ValueError, TypeError, KeyError):
            continue
    return cleaned

def run_pipeline(input_file=None, workers=4, batch_size=2000, db_file=None):
    input_file=Path(input_file or DATA/'kpi_5min.csv')
    db_file=Path(db_file or OUT/'network.db')
    OUT.mkdir(exist_ok=True)
    if db_file.exists(): db_file.unlink()
    con=sqlite3.connect(db_file)
    con.execute(SCHEMA)
    read_rows=accepted=late=bad=0
    max_event=None
    pending=[]
    started=time.perf_counter()
    def write_batch(batch):
        nonlocal accepted
        if not batch: return
        con.executemany('''INSERT INTO readings VALUES (?,?,?,?,?,?,?,?,?)
          ON CONFLICT(cell_id,ts) DO UPDATE SET
          ingest_seq=excluded.ingest_seq, dl_bytes_total=excluded.dl_bytes_total,
          prb_util=excluded.prb_util, rrc_conn=excluded.rrc_conn,
          drop_calls=excluded.drop_calls, call_attempts=excluded.call_attempts,
          avail_sec=excluded.avail_sec
          WHERE excluded.ingest_seq > readings.ingest_seq''', batch)
        accepted += len(batch)
        con.commit()
    with ThreadPoolExecutor(max_workers=max(1,workers)) as pool, open(input_file,newline='',encoding='utf-8') as f:
        reader=csv.DictReader(f)
        raw=[]
        for row in reader:
            read_rows += 1
            try:
                event=datetime.fromisoformat(row['ts'].replace('Z','+00:00'))
            except Exception:
                bad += 1; continue
            if max_event is None or event > max_event: max_event=event
            # Event-time watermark: accept out-of-order rows up to two hours behind
            # the newest event timestamp observed in ingest order.
            if (max_event-event).total_seconds() > 7200:
                late += 1; continue
            raw.append(row)
            if len(raw)>=batch_size:
                pending.append(pool.submit(parse_batch,raw)); raw=[]
                if len(pending)>=workers*2:
                    write_batch(pending.pop(0).result())
        if raw: pending.append(pool.submit(parse_batch,raw))
        for future in pending: write_batch(future.result())
    unique_count=con.execute('SELECT COUNT(*) FROM readings').fetchone()[0]
    con.close()
    elapsed=time.perf_counter()-started
    stats={'input_rows':read_rows,'late_rows_rejected':late,'malformed_rows':bad,
           'unique_cell_intervals':unique_count,'workers':workers,'batch_size':batch_size,
           'elapsed_seconds':round(elapsed,3),'rows_per_second':round(read_rows/elapsed,1)}
    (OUT/'pipeline_stats.json').write_text(json.dumps(stats,indent=2))
    return stats

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--workers',type=int,default=4)
    p.add_argument('--batch-size',type=int,default=2000)
    p.add_argument('--input',default=str(DATA/'kpi_5min.csv'))
    p.add_argument('--db',default=str(OUT/'network.db'))
    a=p.parse_args()
    print(json.dumps(run_pipeline(a.input,a.workers,a.batch_size,a.db),indent=2))
