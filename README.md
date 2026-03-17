# GreenQueue

A carbon-aware task scheduler for Python. Defers deferrable workloads 
to cleaner grid windows — reducing the carbon footprint of AI and 
compute-heavy applications.

Built as a companion to [EcoCache](https://github.com/GanugapatiSaiSowmya/ecocache).

## The problem

The electricity grid is not equally clean at all times. At 2pm with 
solar running, carbon intensity might be 200 gCO2/kWh. At 8pm it 
might be 600. Most software ignores this completely.

GreenQueue asks one question before running any heavy task: 
**is right now a clean time to run this, or should we wait?**

## How it works

- Fetches real-time carbon intensity from Electricity Maps API
- Labels the grid as clean / moderate / dirty
- Runs urgent tasks immediately
- Defers batch tasks to the next clean window
- Supports multiple zones — picks the cleanest region automatically
- Priority queue — tasks closest to deadline get checked first

## Quick start
```python
from greenqueue.client import GreenQueueClient

queue = GreenQueueClient(zone="IN-SO")

# Urgent — runs immediately no matter what
result = queue.run_now(fetch_user_data)

# Deferrable — waits for a clean grid window
result = queue.run_when_clean(
    generate_weekly_report,
    _max_wait_hours=8,
    _zones=["IN-SO", "FR", "NO"]  # picks cleanest zone
)

print(result["grid_label"])      # → "dirty"
print(result["best_window_in"])  # → 10 (hours from now)
```

## Installation
```bash
git clone https://github.com/GanugapatiSaiSowmya/greenqueue
cd greenqueue
python3.11 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
```

Add your Electricity Maps API key to `.env`:
```
ELECTRICITY_MAPS_API_KEY=your_key_here
```

Works without a key using realistic simulated data.

## Dashboard
```bash
python3 dashboard/app.py
# open http://localhost:5001
```

## Part of a larger toolkit

- **EcoCache** — reduces redundant LLM calls via semantic caching
- **GreenQueue** — shifts deferrable tasks to cleaner grid windows

Together they reduce both the frequency and the carbon cost of 
AI inference calls.

## Built by

Ganugapati Sai Sowmya — CS Engineering student, 3rd year.