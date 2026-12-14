import os
from flask import Flask, jsonify, send_from_directory
from pathlib import Path
import json
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
DATA = ROOT / "data"
WEB = ROOT / "web"

app = Flask(__name__, static_folder=str(WEB), static_url_path="")

def read_json(name, default=None):
    path = OUT / name
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))

@app.get("/")
def index():
    return send_from_directory(WEB, "index.html")

@app.get("/api/health")
def health():
    required = ["summary.json", "incidents.json", "sleeping_cells.json", "heatmap.json"]
    missing = [x for x in required if not (OUT / x).exists()]
    return jsonify({"status": "ok" if not missing else "needs_analysis",
                    "missing": missing})

@app.get("/api/summary")
def summary():
    data = read_json("summary.json")
    if data is None:
        return jsonify({"error": "Run python analyze.py first"}), 503
    return jsonify(data)

@app.get("/api/incidents")
def incidents():
    return jsonify(read_json("incidents.json", []))

@app.get("/api/sleeping-cells")
def sleeping_cells():
    return jsonify(read_json("sleeping_cells.json", []))

@app.get("/api/heatmap")
def heatmap():
    data = read_json("heatmap.json", [])
    return jsonify(data)

@app.get("/api/traffic-series")
def traffic_series():
    rows = read_json("heatmap.json", [])
    if not rows:
        return jsonify([])
    df = pd.DataFrame(rows)
    result = (df.groupby("ts", as_index=False)["traffic_mb"].sum()
                .sort_values("ts"))
    # Send GB per five-minute interval.
    result["traffic_gb"] = result["traffic_mb"] / 1000
    return jsonify(result[["ts", "traffic_gb"]].to_dict(orient="records"))

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))

    print(f"Night_Shift NOC running on port {port}")

    app.run(
        host="0.0.0.0",
        port=port,
        debug=False
    )