import json
import os
from datetime import datetime

# Average carbon intensity if you just ran everything immediately
# Based on India grid average: ~600-700 gCO2/kWh
BASELINE_INTENSITY = 600.0

class CarbonSavingsTracker:
    def __init__(self, metrics_file="green_savings.json"):
        self.metrics_file = metrics_file
        self.data = self._load()

    def _load(self):
        if os.path.exists(self.metrics_file):
            with open(self.metrics_file) as f:
                return json.load(f)
        return {
            "total_tasks": 0,
            "deferred_tasks": 0,
            "immediate_tasks": 0,
            "carbon_saved_g": 0.0,
            "avg_intensity_at_run": 0.0,
            "history": []
        }

    def record(self, task_name: str, carbon_at_run: float,
               was_deferred: bool, wait_hours: float = 0):
        """
        Record a completed task and calculate carbon saved.
        
        Carbon saved = (baseline - actual) × estimated_kwh_per_task
        We estimate 0.001 kWh per LLM inference task (conservative).
        """
        kwh_per_task = 0.001
        actual = carbon_at_run or BASELINE_INTENSITY
        saved_g = max(0, (BASELINE_INTENSITY - actual) * kwh_per_task)

        self.data["total_tasks"] += 1
        if was_deferred:
            self.data["deferred_tasks"] += 1
        else:
            self.data["immediate_tasks"] += 1

        self.data["carbon_saved_g"] += saved_g

        # Rolling average intensity at run time
        n = self.data["total_tasks"]
        prev_avg = self.data["avg_intensity_at_run"]
        self.data["avg_intensity_at_run"] = (
            (prev_avg * (n - 1) + actual) / n
        )

        self.data["history"].append({
            "task_name":    task_name,
            "deferred":     was_deferred,
            "wait_hours":   round(wait_hours, 2),
            "carbon_at_run": actual,
            "carbon_saved_g": round(saved_g, 4),
            "timestamp":    datetime.now().isoformat()
        })

        self._save()

    def _save(self):
        with open(self.metrics_file, "w") as f:
            json.dump(self.data, f, indent=2)

    def summary(self) -> dict:
        d = self.data
        total = d["total_tasks"]
        defer_rate = (
            d["deferred_tasks"] / total * 100
        ) if total > 0 else 0

        return {
            "total_tasks":        total,
            "deferred_tasks":     d["deferred_tasks"],
            "immediate_tasks":    d["immediate_tasks"],
            "defer_rate_pct":     round(defer_rate, 1),
            "carbon_saved_g":     round(d["carbon_saved_g"], 4),
            "carbon_saved_kg":    round(d["carbon_saved_g"] / 1000, 6),
            "avg_intensity_at_run": round(d["avg_intensity_at_run"], 1),
            "baseline_intensity": BASELINE_INTENSITY,
        }

    def print_summary(self):
        s = self.summary()
        print("\n--- GreenQueue Savings ---")
        print(f"Total tasks run    : {s['total_tasks']}")
        print(f"Deferred to clean  : {s['deferred_tasks']} ({s['defer_rate_pct']}%)")
        print(f"Avg intensity      : {s['avg_intensity_at_run']} gCO2/kWh")
        print(f"Baseline intensity : {s['baseline_intensity']} gCO2/kWh")
        print(f"Carbon saved       : {s['carbon_saved_g']} g CO2")
        print("--------------------------\n")