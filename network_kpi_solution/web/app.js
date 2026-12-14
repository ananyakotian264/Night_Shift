let summaryData={}, incidentsData=[], sleepersData=[], heatData=[], trafficChart, incidentChart;
const $=id=>document.getElementById(id);
const fmt=n=>Number(n||0).toLocaleString("en-IN",{maximumFractionDigits:2});
async function get(path){const r=await fetch(path);if(!r.ok)throw new Error(path+" returned "+r.status);return r.json()}
function showView(name){document.querySelectorAll(".view").forEach(v=>v.classList.remove("active"));$("view-"+name).classList.add("active");document.querySelectorAll(".nav").forEach(b=>b.classList.toggle("active",b.dataset.view===name));$("page-title").textContent=({overview:"Network overview",incidents:"Incident register",heatmap:"Cell activity map",sleepers:"Sleeping-cell investigation"})[name]}
document.querySelectorAll(".nav").forEach(b=>b.addEventListener("click",()=>showView(b.dataset.view)));
document.querySelectorAll("[data-goto]").forEach(b=>b.addEventListener("click",()=>showView(b.dataset.goto)));
function incidentRows(rows, target){const body=$(target);if(!rows.length){body.innerHTML='<tr><td colspan="6" class="empty">No incidents detected.</td></tr>';return}
 body.innerHTML=rows.map(x=>`<tr><td><b>${x.site_id}</b></td><td>${String(x.start).replace("T"," ").slice(0,16)}</td><td>${String(x.end).replace("T"," ").slice(0,16)}</td><td>${x.duration_min} min</td><td><span class="badge ${x.planned?'amber':'red'}">${x.planned?'Planned':'Unplanned'}</span></td><td class="cells">${(x.cells||[]).join(", ")}</td></tr>`).join("")}

function drawTraffic(rows) {
    const canvas = $("trafficChart");

    // Preserve the original traffic values for accurate tooltips.
    const actualValues = rows.map(x => Number(x.traffic_gb) || 0);
    const labels = rows.map(x => {
        const d = new Date(x.ts.replace(" ", "T") + "Z");
        return d.toLocaleString("en-IN", {
            day: "2-digit",
            month: "short",
            hour: "2-digit",
            minute: "2-digit",
            hour12: false,
            timeZone: "UTC"
        });
    });

    // Log-like transformation improves visibility when values vary widely.
    // Original GB values remain unchanged in the backend.
    const plottedValues = actualValues.map(v =>
        Math.log10(1 + Math.max(0, v))
    );

    if (trafficChart) trafficChart.destroy();

    const ctx = canvas.getContext("2d");

    const gradient = (context) => {
        const chart = context.chart;
        const area = chart.chartArea;

        if (!area) return "rgba(34, 211, 238, 0.12)";

        const g = chart.ctx.createLinearGradient(
            0, area.top, 0, area.bottom
        );

        g.addColorStop(0, "rgba(34, 211, 238, 0.30)");
        g.addColorStop(0.65, "rgba(34, 211, 238, 0.08)");
        g.addColorStop(1, "rgba(34, 211, 238, 0.01)");

        return g;
    };

    trafficChart = new Chart(ctx, {
        type: "line",

        data: {
            labels,

            datasets: [{
                label: "Network traffic",
                data: plottedValues,

                borderColor: "#22d3ee",
                backgroundColor: gradient,

                borderWidth: 3,
                fill: true,

                tension: 0.3,
                cubicInterpolationMode: "monotone",

                pointRadius: 0,
                pointHoverRadius: 6,
                pointHoverBackgroundColor: "#ffffff",
                pointHoverBorderColor: "#22d3ee",
                pointHoverBorderWidth: 3,

                borderJoinStyle: "round",
                borderCapStyle: "round"
            }]
        },

        options: {
            responsive: true,
            maintainAspectRatio: false,

            interaction: {
                intersect: false,
                mode: "index"
            },

            animation: {
                duration: 900,
                easing: "easeOutQuart"
            },

            plugins: {
                legend: {
                    display: false
                },

                tooltip: {
                    enabled: true,
                    backgroundColor: "#101c2e",
                    titleColor: "#ffffff",
                    bodyColor: "#cbd5e1",
                    borderColor: "#22d3ee",
                    borderWidth: 1,
                    padding: 13,
                    displayColors: false,

                    callbacks: {
                        title: function(items) {
                            return labels[items[0].dataIndex] + " UTC";
                        },

                        label: function(context) {
                            const actual = actualValues[context.dataIndex];

                            return "Traffic: " +
                                actual.toLocaleString("en-IN", {
                                    minimumFractionDigits: 2,
                                    maximumFractionDigits: 2
                                }) + " GB";
                        }
                    }
                }
            },

            scales: {
                x: {
                    grid: {
                        display: false
                    },

                    ticks: {
                        color: "#94a3b8",
                        maxTicksLimit: 8,
                        maxRotation: 0,
                        autoSkip: true,
                        font: {
                            size: 11
                        }
                    },

                    border: {
                        display: false
                    }
                },

                y: {
                    beginAtZero: true,

                    title: {
                        display: true,
                        text: "Traffic per 5 minutes (GB)",
                        color: "#94a3b8",
                        font: {
                            size: 12,
                            weight: "600"
                        }
                    },

                    ticks: {
                        color: "#94a3b8",
                        count: 6,

                        callback: function(value) {
                            const actual = Math.pow(10, value) - 1;

                            if (actual >= 1000) {
                                return (actual / 1000).toFixed(1) + "k GB";
                            }

                            return actual.toFixed(0) + " GB";
                        }
                    },

                    grid: {
                        color: "rgba(148, 163, 184, 0.12)",
                        drawTicks: false
                    },

                    border: {
                        display: false
                    }
                }
            }
        }
    });
}

function drawIncidentChart(){if(incidentChart)incidentChart.destroy();incidentChart=new Chart($("incidentChart"),{type:"doughnut",data:{labels:["Unplanned","Planned"],datasets:[{data:[summaryData.unplanned_site_incidents||0,summaryData.planned_site_incidents||0],backgroundColor:["#fb7185","#f5bd58"],borderColor:"#111a2a",borderWidth:5,hoverOffset:4}]},options:{cutout:"76%",plugins:{legend:{display:false}}}})}
function drawHeatmap(rows){const canvas=$("heatmapCanvas"),ctx=canvas.getContext("2d");const cellH=3,cellW=2;const ids=[...new Set(rows.map(x=>x.cell_id))].sort();const times=[...new Set(rows.map(x=>x.ts))].sort();canvas.width=Math.max(600,times.length*cellW);canvas.height=ids.length*cellH;const lookup=new Map(rows.map(r=>[r.cell_id+"|"+r.ts,r.traffic_mb]));let max=0;rows.forEach(r=>{if(Number(r.traffic_mb)>max)max=Number(r.traffic_mb)});ids.forEach((id,y)=>times.forEach((t,x)=>{const v=lookup.get(id+"|"+t);if(v===undefined){ctx.fillStyle="#101827"}else{const p=Math.min(1,Math.log1p(Number(v))/Math.log1p(max||1));const hue=190-p*125;ctx.fillStyle=`hsl(${hue},${45+p*35}%,${15+p*43}%)`}ctx.fillRect(x*cellW,y*cellH,cellW,cellH)}));$("heat-info").textContent=`${ids.length} cells · ${times.length} intervals · ${rows.length.toLocaleString()} observations · scroll horizontally and vertically to inspect.`;canvas.title="Cell traffic activity heatmap"}
function drawSleepers(rows){$("suspect-grid").innerHTML=rows.length?rows.map(s=>`<article class="suspect"><div class="suspect-head"><h3>${s.cell_id}</h3><span class="badge red">${s.duration_min} MIN</span></div><p>Site ${s.site_id} · Vendor ${s.vendor}<br>${s.start} → ${s.end}</p><p>Previous-day traffic: <strong>${s.previous_day_traffic_gb} GB</strong><br>Availability: <strong>${s.availability_pct}%</strong><br>Mean connected users: <strong>${s.mean_rrc_conn}</strong></p><div class="evidence">${s.evidence||"No evidence description available."}</div></article>`).join(""):'<div class="empty">No sleeping-cell suspects.</div>'}
async function load(){try{$("api-status").textContent="Connected · API healthy";const [s,i,sl,h,t]=await Promise.all([get("/api/summary"),get("/api/incidents"),get("/api/sleeping-cells"),get("/api/heatmap"),get("/api/traffic-series")]);summaryData=s;incidentsData=i;sleepersData=sl;heatData=h;
 $("traffic-value").textContent=fmt(s.total_traffic_gb)+" GB";$("unplanned-value").textContent=s.unplanned_site_incidents;$("planned-value").textContent=s.planned_site_incidents;$("sleep-value").textContent=s.sleeping_cell_suspects;$("incident-badge").textContent=i.filter(x=>!x.planned).length;$("sleep-badge").textContent=sl.length;$("incident-total").textContent=i.length;$("legend-unplanned").textContent=s.unplanned_site_incidents;$("legend-planned").textContent=s.planned_site_incidents;$("dictionary-text").textContent=s.dictionary_correction||"Vendor PRB values normalized from observed data.";drawTraffic(t);drawIncidentChart();incidentRows(i.slice(0,6),"recent-incidents");incidentRows(i,"all-incidents");drawSleepers(sl);drawHeatmap(h);
 }catch(e){$("api-status").textContent="API error";console.error(e);alert("Could not load analytics. Make sure you ran python analyze.py and started server.py. "+e.message)}}
$("incident-filter").addEventListener("change",e=>{const v=e.target.value;incidentRows(incidentsData.filter(x=>v==="all"||(x.planned?"Planned":"Unplanned")===v),"all-incidents")});
$("cell-search").addEventListener("input",e=>{const q=e.target.value.toLowerCase();const filtered=heatData.filter(x=>x.cell_id.toLowerCase().includes(q));drawHeatmap(filtered)});
$("refresh").addEventListener("click",load);load();
