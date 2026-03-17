import os
from datetime import datetime
from dotenv import load_dotenv
from .scheduler import GreenQueue, TaskStatus
from .metrics import CarbonSavingsTracker
from .carbon import get_carbon_intensity, get_best_window

load_dotenv()

class GreenQueueClient:
    def __init__(self, zone: str = "IN-SO", check_interval: int = 60):
        self.zone = zone
        self.queue = GreenQueue(zone=zone, check_interval=check_interval)
        self.tracker = CarbonSavingsTracker()
        self.queue.start()

    def run_now(self, fn, *args, **kwargs) -> dict:
        """
        Run a task immediately regardless of grid status.
        Use for urgent, user-facing tasks.
        """
        name = kwargs.pop("_name", fn.__name__)
        task = self.queue.now(fn, *args, **kwargs)

        carbon = get_carbon_intensity(self.zone)
        self.tracker.record(
            task_name=name,
            carbon_at_run=carbon["carbonIntensity"],
            was_deferred=False,
            wait_hours=0
        )

        return {
            "task_id": task.id,
            "status": task.status.value,
            "result": task.result,
            "carbon_at_run": carbon["carbonIntensity"],
            "grid_label": carbon["label"],
            "deferred": False,
            "savings": self.tracker.summary()
        }

    def run_when_clean(self, fn, *args, **kwargs) -> dict:
        """
        Defer a task until the grid is clean enough.
        Use for batch jobs, embeddings, report generation.

        Optional kwargs:
          _max_wait_hours: int  — give up and run after this many hours (default 6)
          _strict: bool         — only run if grid is "clean", not just "moderate"
          _name: str            — human readable task name
        """
        max_wait = kwargs.pop("_max_wait_hours", 6)
        strict   = kwargs.pop("_strict", False)
        name     = kwargs.pop("_name", fn.__name__)

        task = self.queue.defer(
            fn, *args,
            _max_wait_hours=max_wait,
            _strict=strict,
            _name=name,
            **kwargs
        )

        carbon = get_carbon_intensity(self.zone)
        window = get_best_window(self.zone)

        if task.status == TaskStatus.DONE:
            # Ran immediately because grid was already clean
            wait_hours = 0
            self.tracker.record(
                task_name=name,
                carbon_at_run=task.carbon_at_run or carbon["carbonIntensity"],
                was_deferred=False,
                wait_hours=0
            )
        else:
            wait_hours = window.get("hours_from_now", 0)

        return {
            "task_id":        task.id,
            "status":         task.status.value,
            "result":         task.result,
            "carbon_now":     carbon["carbonIntensity"],
            "grid_label":     carbon["label"],
            "deferred":       task.status.value == "pending",
            "best_window_in": window.get("hours_from_now", 0),
            "best_intensity": window.get("carbonIntensity", 0),
            "savings":        self.tracker.summary()
        }

    def status(self) -> dict:
        """Full status — grid + all tasks + savings summary."""
        s = self.queue.status()
        s["savings"] = self.tracker.summary()
        return s

    def summary(self):
        """Print savings summary to terminal."""
        self.tracker.print_summary()

    def stop(self):
        """Stop the background scheduler."""
        self.queue.stop()