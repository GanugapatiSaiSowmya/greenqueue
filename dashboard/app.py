from flask import Flask, jsonify, render_template_string
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from greenqueue.carbon import get_carbon_intensity, get_best_window

app = Flask(__name__)

DASHBOARD_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>GreenQueue</title>
    <link href="https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Fraunces:ital,opsz,wght@0,9..144,300;1,9..144,300&display=swap" rel="stylesheet">
    <style>
        :root {
            --bg: #0d1117;
            --surface: #161b22;
            --surface2: #1c2330;
            --border: #30363d;
            --text: #e6edf3;
            --muted: #7d8590;
            --dim: #484f58;
            --green: #3fb950;
            --amber: #d29922;
            --red: #f85149;
            --mono: 'DM Mono', monospace;
            --serif: 'Fraunces', serif;
        }
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            background: var(--bg);
            color: var(--text);
            font-family: var(--mono);
            font-size: 13px;
            min-height: 100vh;
            padding: 48px 32px;
        }
        body::before {
            content: '';
            position: fixed;
            inset: 0;
            background-image:
                linear-gradient(var(--border) 1px, transparent 1px),
                linear-gradient(90deg, var(--border) 1px, transparent 1px);
            background-size: 40px 40px;
            opacity: 0.1;
            pointer-events: none;
        }
        .container { max-width: 1000px; margin: 0 auto; position: relative; }
        .header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 40px;
        }
        .logo {
            font-family: var(--serif);
            font-size: 22px;
            font-weight: 300;
        }
        .logo span { color: var(--green); }
        .live-badge {
            display: flex;
            align-items: center;
            gap: 6px;
            font-size: 11px;
            color: var(--muted);
            padding: 6px 12px;
            border: 1px solid var(--border);
            border-radius: 20px;
            background: var(--surface);
        }
        .live-dot {
            width: 6px; height: 6px;
            border-radius: 50%;
            background: var(--green);
            animation: pulse 2s ease-in-out infinite;
        }
        @keyframes pulse {
            0%,100% { opacity:1; transform:scale(1); }
            50% { opacity:0.4; transform:scale(0.8); }
        }

        /* Grid intensity card */
        .grid-card {
            border: 1px solid var(--border);
            border-radius: 12px;
            background: var(--surface);
            padding: 32px;
            margin-bottom: 24px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 32px;
        }
        .grid-left { flex: 1; }
        .grid-label-row {
            display: flex;
            align-items: center;
            gap: 10px;
            margin-bottom: 12px;
        }
        .section-label {
            font-size: 10px;
            text-transform: uppercase;
            letter-spacing: 1.5px;
            color: var(--dim);
        }
        .status-pill {
            padding: 3px 10px;
            border-radius: 20px;
            font-size: 11px;
            font-weight: 500;
        }
        .pill-clean { background: rgba(63,185,80,0.15); color: var(--green); border: 1px solid rgba(63,185,80,0.3); }
        .pill-moderate { background: rgba(210,153,34,0.15); color: var(--amber); border: 1px solid rgba(210,153,34,0.3); }
        .pill-dirty { background: rgba(248,81,73,0.15); color: var(--red); border: 1px solid rgba(248,81,73,0.3); }
        .intensity-value {
            font-family: var(--serif);
            font-size: 52px;
            font-weight: 300;
            line-height: 1;
            margin-bottom: 6px;
        }
        .intensity-unit { font-size: 12px; color: var(--muted); }
        .grid-bar-wrap { margin-top: 16px; }
        .grid-bar-track {
            width: 100%;
            height: 6px;
            background: var(--border);
            border-radius: 3px;
            overflow: hidden;
        }
        .grid-bar-fill {
            height: 100%;
            border-radius: 3px;
            transition: width 0.6s ease, background 0.6s ease;
        }
        .grid-bar-labels {
            display: flex;
            justify-content: space-between;
            font-size: 10px;
            color: var(--dim);
            margin-top: 4px;
        }
        .grid-right {
            text-align: right;
            min-width: 180px;
        }
        .best-window-label {
            font-size: 10px;
            text-transform: uppercase;
            letter-spacing: 1.5px;
            color: var(--dim);
            margin-bottom: 8px;
        }
        .best-window-value {
            font-family: var(--serif);
            font-size: 28px;
            font-weight: 300;
            color: var(--green);
        }
        .best-window-sub { font-size: 11px; color: var(--muted); margin-top: 4px; }

        /* Stats row */
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 1px;
            background: var(--border);
            border: 1px solid var(--border);
            border-radius: 12px;
            overflow: hidden;
            margin-bottom: 24px;
        }
        .stat-card {
            background: var(--surface);
            padding: 24px 20px;
        }
        .stat-label {
            font-size: 10px;
            text-transform: uppercase;
            letter-spacing: 1.5px;
            color: var(--dim);
            margin-bottom: 12px;
        }
        .stat-value {
            font-family: var(--serif);
            font-size: 36px;
            font-weight: 300;
            color: var(--green);
            line-height: 1;
            margin-bottom: 6px;
        }
        .stat-sub { font-size: 11px; color: var(--muted); }

        /* Task table */
        .section-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 12px;
        }
        .table-wrap {
            border: 1px solid var(--border);
            border-radius: 12px;
            overflow: hidden;
            background: var(--surface);
        }
        table { width: 100%; border-collapse: collapse; }
        th {
            padding: 12px 20px;
            font-size: 10px;
            text-transform: uppercase;
            letter-spacing: 1.2px;
            color: var(--dim);
            font-weight: 400;
            text-align: left;
            border-bottom: 1px solid var(--border);
        }
        td {
            padding: 14px 20px;
            font-size: 12px;
            color: var(--muted);
            border-bottom: 1px solid rgba(48,54,61,0.5);
        }
        td.task-name { color: var(--text); }
        tbody tr:last-child td { border-bottom: none; }
        tbody tr:hover { background: var(--surface2); }
        .badge {
            display: inline-flex;
            align-items: center;
            gap: 4px;
            padding: 3px 10px;
            border-radius: 20px;
            font-size: 11px;
        }
        .badge-done { background: rgba(63,185,80,0.15); color: var(--green); border: 1px solid rgba(63,185,80,0.3); }
        .badge-pending { background: rgba(210,153,34,0.15); color: var(--amber); border: 1px solid rgba(210,153,34,0.3); }
        .badge-failed { background: rgba(248,81,73,0.15); color: var(--red); border: 1px solid rgba(248,81,73,0.3); }
        .badge-running { background: rgba(56,139,253,0.15); color: #58a6ff; border: 1px solid rgba(56,139,253,0.3); }
        .empty { padding: 48px; text-align: center; color: var(--dim); }
        .footer {
            margin-top: 32px;
            padding-top: 20px;
            border-top: 1px solid var(--border);
            display: flex;
            justify-content: space-between;
            color: var(--dim);
            font-size: 11px;
        }
    </style>
</head>
<body>
<div class="container">
    <div class="header">
        <div class="logo">Green<span>Queue</span></div>
        <div class="live-badge">
            <div class="live-dot"></div>
            live · updates every 5s
        </div>
    </div>

    <!-- Grid intensity -->
    <div class="grid-card">
        <div class="grid-left">
            <div class="grid-label-row">
                <div class="section-label">Grid carbon intensity</div>
                <div class="status-pill" id="status-pill">—</div>
            </div>
            <div class="intensity-value" id="intensity-value">—</div>
            <div class="intensity-unit">gCO₂eq / kWh · <span id="zone-label">IN-SO</span> · <span id="source-label">—</span></div>
            <div class="grid-bar-wrap">
                <div class="grid-bar-track">
                    <div class="grid-bar-fill" id="grid-bar" style="width:0%"></div>
                </div>
                <div class="grid-bar-labels">
                    <span>0 clean</span>
                    <span>200</span>
                    <span>350</span>
                    <span>700+ dirty</span>
                </div>
            </div>
        </div>
        <div class="grid-right">
            <div class="best-window-label">Best window</div>
            <div class="best-window-value" id="best-hours">—</div>
            <div class="best-window-sub" id="best-sub">hours from now</div>
        </div>
    </div>

    <!-- Stats -->
    <div class="stats-grid">
        <div class="stat-card">
            <div class="stat-label">Total tasks</div>
            <div class="stat-value" id="total-tasks">—</div>
            <div class="stat-sub">processed</div>
        </div>
        <div class="stat-card">
            <div class="stat-label">Deferred</div>
            <div class="stat-value" id="deferred-tasks">—</div>
            <div class="stat-sub" id="defer-rate">— to clean windows</div>
        </div>
        <div class="stat-card">
            <div class="stat-label">Carbon saved</div>
            <div class="stat-value" id="carbon-saved">—</div>
            <div class="stat-sub">g CO₂ avoided</div>
        </div>
        <div class="stat-card">
            <div class="stat-label">Avg intensity</div>
            <div class="stat-value" id="avg-intensity">—</div>
            <div class="stat-sub">gCO₂/kWh at run time</div>
        </div>
    </div>

    <!-- Task queue -->
    <div class="section-header">
        <div class="section-label">Task queue</div>
        <div style="font-size:11px;color:var(--muted)" id="task-count"></div>
    </div>
    <div class="table-wrap">
        <table>
            <thead>
                <tr>
                    <th>Task</th>
                    <th>Status</th>
                    <th>Carbon at run</th>
                    <th>Deferred</th>
                    <th>Time</th>
                </tr>
            </thead>
            <tbody id="task-tbody"></tbody>
        </table>
        <div class="empty" id="empty-state">No tasks yet. Run some tasks through GreenQueue to see them here.</div>
    </div>

    <div class="footer">
        <div>GreenQueue · carbon-aware task scheduling</div>
        <div>last updated <span id="last-updated">—</span></div>
    </div>
</div>

<script>
function fetchStats() {
    fetch('/api/stats').then(r => r.json()).then(d => {
        const carbon = d.carbon;
        const savings = d.savings;
        const tasks = d.tasks || [];

        // Grid card
        document.getElementById('intensity-value').textContent =
            carbon.carbonIntensity;
        document.getElementById('source-label').textContent =
            carbon.source;

        const pill = document.getElementById('status-pill');
        pill.textContent = carbon.label;
        pill.className = 'status-pill pill-' + carbon.label;

        const pct = Math.min(100, (carbon.carbonIntensity / 700) * 100);
        const bar = document.getElementById('grid-bar');
        bar.style.width = pct + '%';
        bar.style.background = carbon.label === 'clean'
            ? '#3fb950' : carbon.label === 'moderate'
            ? '#d29922' : '#f85149';

        document.getElementById('best-hours').textContent =
            d.best_window.hours_from_now + 'h';
        document.getElementById('best-sub').textContent =
            'at ' + d.best_window.carbonIntensity + ' gCO₂/kWh';

        // Stats
        document.getElementById('total-tasks').textContent =
            savings.total_tasks;
        document.getElementById('deferred-tasks').textContent =
            savings.deferred_tasks;
        document.getElementById('defer-rate').textContent =
            savings.defer_rate_pct + '% of tasks';
        document.getElementById('carbon-saved').textContent =
            savings.carbon_saved_g;
        document.getElementById('avg-intensity').textContent =
            savings.avg_intensity_at_run || '—';

        // Task table
        const tbody = document.getElementById('task-tbody');
        const empty = document.getElementById('empty-state');
        if (tasks.length === 0) {
            tbody.innerHTML = '';
            empty.style.display = 'block';
        } else {
            empty.style.display = 'none';
            tbody.innerHTML = tasks.slice().reverse().slice(0, 20).map(t => {
                const time = t.started_at
                    ? new Date(t.started_at).toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'})
                    : '—';
                const badge = '<span class="badge badge-' + t.status + '">'
                    + t.status + '</span>';
                return '<tr>'
                    + '<td class="task-name">' + t.name + '</td>'
                    + '<td>' + badge + '</td>'
                    + '<td>' + (t.carbon_at_run
                        ? t.carbon_at_run + ' gCO₂/kWh' : '—') + '</td>'
                    + '<td>' + (t.status === 'pending' ? 'waiting' : 'no') + '</td>'
                    + '<td>' + time + '</td>'
                    + '</tr>';
            }).join('');
        }

        document.getElementById('task-count').textContent =
            tasks.length + ' tasks';
        document.getElementById('last-updated').textContent =
            new Date().toLocaleTimeString([], {hour:'2-digit',minute:'2-digit',second:'2-digit'});
    }).catch(e => console.error(e));
}
fetchStats();
setInterval(fetchStats, 5000);
</script>
</body>
</html>
"""

@app.route('/')
def index():
    return render_template_string(DASHBOARD_HTML)

@app.route('/api/stats')
def stats():
    carbon = get_carbon_intensity("IN-SO")
    window = get_best_window("IN-SO")

    savings_file = os.path.join(
        os.path.dirname(__file__), '..', 'green_savings.json')
    savings = {
        "total_tasks": 0, "deferred_tasks": 0,
        "immediate_tasks": 0, "defer_rate_pct": 0,
        "carbon_saved_g": 0, "avg_intensity_at_run": 0
    }
    if os.path.exists(savings_file):
        with open(savings_file) as f:
            data = json.load(f)
        total = data["total_tasks"]
        savings = {
            "total_tasks":          total,
            "deferred_tasks":       data["deferred_tasks"],
            "immediate_tasks":      data["immediate_tasks"],
            "defer_rate_pct":       round(data["deferred_tasks"]/total*100, 1) if total > 0 else 0,
            "carbon_saved_g":       round(data["carbon_saved_g"], 4),
            "avg_intensity_at_run": round(data["avg_intensity_at_run"], 1)
        }

    queue_file = os.path.join(
        os.path.dirname(__file__), '..', 'queue_state.json')
    tasks = []
    if os.path.exists(queue_file):
        with open(queue_file) as f:
            tasks = json.load(f)

    return jsonify({
        "carbon":      carbon,
        "best_window": window,
        "savings":     savings,
        "tasks":       tasks
    })

if __name__ == '__main__':
    app.run(debug=True, port=5001)