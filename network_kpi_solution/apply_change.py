"""Incrementally apply kpi_late.csv to the existing SQLite database."""
import csv, sqlite3, json, time
from pathlib import Path
from datetime import datetime, timezone
ROOT=Path(__file__).resolve().parent
DB=ROOT/"output"/"network.db"
LATE=ROOT/"data"/"kpi_late.csv"
def main():
    if not DB.exists():
        raise SystemExit("output/network.db missing. Run original pipeline first.")
    con=sqlite3.connect(DB); n=0; batch=[]; t=time.perf_counter()
    with LATE.open(newline="",encoding="utf-8") as f:
        for r in csv.DictReader(f):
            ts=datetime.fromisoformat(r["ts"].replace("Z","+00:00")).astimezone(timezone.utc).isoformat()
            batch.append((r["cell_id"],ts,int(r["ingest_seq"]),int(r["dl_bytes_total"]),
                None if not r["prb_util"] else float(r["prb_util"]),
                None if not r["rrc_conn"] else float(r["rrc_conn"]),
                None if not r["drop_calls"] else float(r["drop_calls"]),
                None if not r["call_attempts"] else float(r["call_attempts"]),int(r["avail_sec"])))
            if len(batch)==500:
                con.executemany(SQL,batch); n+=len(batch); batch=[]; con.commit()
    if batch: con.executemany(SQL,batch); n+=len(batch); con.commit()
    unique=con.execute("SELECT COUNT(*) FROM readings").fetchone()[0]; con.close()
    stats={"late_feed_rows_read":n,"unique_readings_after_change":unique,"elapsed_seconds":round(time.perf_counter()-t,3)}
    (ROOT/"output"/"change_request_stats.json").write_text(json.dumps(stats,indent=2))
    print(json.dumps(stats,indent=2))
SQL="""INSERT INTO readings VALUES (?,?,?,?,?,?,?,?,?)
ON CONFLICT(cell_id,ts) DO UPDATE SET
ingest_seq=excluded.ingest_seq, dl_bytes_total=excluded.dl_bytes_total,
prb_util=excluded.prb_util, rrc_conn=excluded.rrc_conn,
drop_calls=excluded.drop_calls, call_attempts=excluded.call_attempts,
avail_sec=excluded.avail_sec
WHERE excluded.ingest_seq > readings.ingest_seq"""
if __name__=="__main__": main()
