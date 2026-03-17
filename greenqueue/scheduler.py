import time
import threading
import uuid
from datetime import datetime, timedelta
from enum import Enum
from .carbon import get_carbon_intensity, is_clean_now, get_best_window

class TaskStatus(Enum):
    PENDING   = "pending"
    RUNNING   = "running"
    DONE      = "done"
    FAILED    = "failed"
    CANCELLED = "cancelled"

class Task:
    def __init__(self, fn, args=(), kwargs={}, name=None,
                 max_wait_hours=6, strict=False,
                 zone="IN-SO", allowed_zones=None):
        self.id             = str(uuid.uuid4())[:8]
        self.fn             = fn
        self.args           = args
        self.kwargs         = kwargs
        self.name           = name or fn.__name__
        self.max_wait_hours = max_wait_hours
        self.strict         = strict
        self.zone           = zone
        # Multi-zone: list of zones this task is allowed to run in
        # e.g. ["IN-SO", "FR", "NO"] — will pick the cleanest
        self.allowed_zones  = allowed_zones or [zone]
        self.status         = TaskStatus.PENDING
        self.created_at     = datetime.now()
        self.deadline       = datetime.now() + timedelta(hours=max_wait_hours)
        self.started_at     = None
        self.finished_at    = None
        self.result         = None
        self.error          = None
        self.carbon_at_run  = None
        self.zone_ran_in    = None   # which zone actually ran it

    @property
    def priority(self):
        """
        Lower number = higher priority.
        Based on how close the task is to its deadline.
        Tasks about to expire get processed first.
        """
        seconds_until_deadline = (
            self.deadline - datetime.now()
        ).total_seconds()
        return max(0, seconds_until_deadline)

    def to_dict(self):
        return {
            "id":             self.id,
            "name":           self.name,
            "status":         self.status.value,
            "created_at":     self.created_at.isoformat(),
            "deadline":       self.deadline.isoformat(),
            "started_at":     self.started_at.isoformat() if self.started_at else None,
            "finished_at":    self.finished_at.isoformat() if self.finished_at else None,
            "carbon_at_run":  self.carbon_at_run,
            "zone_ran_in":    self.zone_ran_in,
            "allowed_zones":  self.allowed_zones,
            "max_wait_hours": self.max_wait_hours,
            "error":          self.error,
        }


def pick_cleanest_zone(zones: list) -> tuple:
    """
    Given a list of zone codes, fetch carbon intensity for each
    and return (best_zone, intensity).
    Falls back gracefully if a zone fetch fails.
    """
    best_zone      = zones[0]
    best_intensity = float("inf")

    for zone in zones:
        try:
            data = get_carbon_intensity(zone)
            if data["carbonIntensity"] < best_intensity:
                best_intensity = data["carbonIntensity"]
                best_zone      = zone
        except Exception as e:
            print(f"[GreenQueue] Could not fetch intensity for {zone}: {e}")

    return best_zone, best_intensity


class GreenQueue:
    def __init__(self, zone: str = "IN-SO", check_interval: int = 60):
        self.zone           = zone
        self.check_interval = check_interval
        self.tasks          = {}
        self._lock          = threading.Lock()
        self._running       = False
        self._thread        = None

    # ------------------------------------------------------------------ #
    #  Public API                                                          #
    # ------------------------------------------------------------------ #

    def now(self, fn, *args, **kwargs) -> Task:
        """Run immediately regardless of carbon intensity."""
        name = kwargs.pop("_name", fn.__name__)
        task = Task(fn, args=args, kwargs=kwargs,
                    name=name, zone=self.zone)
        with self._lock:
            self.tasks[task.id] = task
        self._run_task(task)
        return task

    def defer(self, fn, *args, **kwargs) -> Task:
        """
        Run when the grid is clean enough.
        Supports multiple zones — picks the cleanest automatically.

        Special kwargs:
          _max_wait_hours: int        — deadline before forced run (default 6)
          _strict: bool               — only run on "clean", not "moderate"
          _name: str                  — human readable name
          _zones: list[str]           — allowed zones, picks cleanest
                                        e.g. ["IN-SO", "FR", "NO"]
        """
        max_wait      = kwargs.pop("_max_wait_hours", 6)
        strict        = kwargs.pop("_strict", False)
        name          = kwargs.pop("_name", fn.__name__)
        allowed_zones = kwargs.pop("_zones", [self.zone])

        task = Task(
            fn, args=args, kwargs=kwargs,
            name=name,
            max_wait_hours=max_wait,
            strict=strict,
            zone=self.zone,
            allowed_zones=allowed_zones
        )

        with self._lock:
            self.tasks[task.id] = task

        print(f"[GreenQueue] '{task.name}' queued — "
              f"zones: {allowed_zones} — "
              f"deadline: {task.deadline.strftime('%H:%M')}")

        self._maybe_run(task)
        return task

    def start(self):
        """Start background scheduler thread."""
        if self._running:
            return
        self._running = True
        self._thread  = threading.Thread(
            target=self._loop, daemon=True)
        self._thread.start()
        print(f"[GreenQueue] Scheduler started — "
              f"checking every {self.check_interval}s")

    def stop(self):
        self._running = False

    def status(self) -> dict:
        carbon = get_carbon_intensity(self.zone)
        with self._lock:
            tasks = [t.to_dict() for t in self.tasks.values()]
        return {
            "carbon": carbon,
            "tasks":  tasks,
            "counts": {
                "pending":  sum(1 for t in tasks if t["status"] == "pending"),
                "running":  sum(1 for t in tasks if t["status"] == "running"),
                "done":     sum(1 for t in tasks if t["status"] == "done"),
                "failed":   sum(1 for t in tasks if t["status"] == "failed"),
            }
        }

    # ------------------------------------------------------------------ #
    #  Internal                                                            #
    # ------------------------------------------------------------------ #

    def _loop(self):
        """
        Background thread.
        Sorts pending tasks by priority (deadline soonest first)
        so expiring tasks always get checked before newer ones.
        """
        while self._running:
            with self._lock:
                pending = sorted(
                    [t for t in self.tasks.values()
                     if t.status == TaskStatus.PENDING],
                    key=lambda t: t.priority   # lowest = most urgent
                )
            for task in pending:
                self._maybe_run(task)
            time.sleep(self.check_interval)

    def _maybe_run(self, task: Task):
        """
        Decide whether to run a task now.
        1. Deadline passed → run regardless
        2. Pick cleanest available zone
        3. If clean enough → run in that zone
        4. Otherwise → defer and report best window
        """
        now = datetime.now()

        # Deadline passed — run no matter what
        if now >= task.deadline:
            best_zone, intensity = pick_cleanest_zone(task.allowed_zones)
            print(f"[GreenQueue] '{task.name}' deadline reached — "
                  f"running in {best_zone} ({intensity} gCO2/kWh)")
            self._run_task(task,
                           carbon_intensity=intensity,
                           zone=best_zone)
            return

        # Pick the cleanest available zone
        best_zone, intensity = pick_cleanest_zone(task.allowed_zones)
        data  = get_carbon_intensity(best_zone)
        clean = is_clean_now(best_zone, strict=task.strict)

        if clean:
            print(f"[GreenQueue] Grid is {data['label']} in {best_zone} "
                  f"({intensity} gCO2/kWh) — running '{task.name}'")
            self._run_task(task,
                           carbon_intensity=intensity,
                           zone=best_zone)
        else:
            window = get_best_window(best_zone)
            print(f"[GreenQueue] All zones dirty — "
                  f"best: {best_zone} at {intensity} gCO2/kWh. "
                  f"Deferring '{task.name}'. "
                  f"Best window in {window['hours_from_now']}h")

    def _run_task(self, task: Task,
                  carbon_intensity: float = None,
                  zone: str = None):
        """Execute a task in a thread and record result."""
        with self._lock:
            if task.status == TaskStatus.RUNNING:
                return
            task.status        = TaskStatus.RUNNING
            task.started_at    = datetime.now()
            task.carbon_at_run = carbon_intensity
            task.zone_ran_in   = zone or self.zone

        def execute():
            try:
                result      = task.fn(*task.args, **task.kwargs)
                task.result = result
                task.status = TaskStatus.DONE
                print(f"[GreenQueue] '{task.name}' done "
                      f"in {task.zone_ran_in}")
            except Exception as e:
                task.error  = str(e)
                task.status = TaskStatus.FAILED
                print(f"[GreenQueue] '{task.name}' failed: {e}")
            finally:
                task.finished_at = datetime.now()

        t = threading.Thread(target=execute, daemon=True)
        t.start()
        t.join()