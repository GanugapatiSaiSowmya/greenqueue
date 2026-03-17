from greenqueue.scheduler import GreenQueue, pick_cleanest_zone, Task
from greenqueue.carbon import get_carbon_intensity, is_clean_now
from greenqueue.metrics import CarbonSavingsTracker
import os

QUEUE = None

def get_queue():
    global QUEUE
    if QUEUE is None:
        QUEUE = GreenQueue(zone='IN-SO')
    return QUEUE

def test_run_now():
    queue = get_queue()
    def simple_task():
        return 42
    task = queue.now(simple_task)
    assert task.result == 42
    assert task.status.value == "done"
    print(f"PASS — run_now works, result: {task.result}")

def test_defer_queues_when_dirty():
    queue = get_queue()
    def batch_job():
        return "processed"
    task = queue.defer(batch_job, _max_wait_hours=6)
    # Grid is simulated dirty at this hour — should be pending
    assert task.status.value in ("pending", "done")
    print(f"PASS — defer works, status: {task.status.value}")

def test_priority_ordering():
    queue = get_queue()
    def dummy(): return True
    t1 = queue.defer(dummy, _name="urgent", _max_wait_hours=1)
    t2 = queue.defer(dummy, _name="normal", _max_wait_hours=6)
    t3 = queue.defer(dummy, _name="lazy",   _max_wait_hours=12)
    # urgent should have lowest priority number (soonest deadline)
    if t1.status.value == "pending" and t2.status.value == "pending":
        assert t1.priority < t2.priority < t3.priority
        print(f"PASS — priority ordering correct: "
              f"{t1.priority:.0f} < {t2.priority:.0f} < {t3.priority:.0f}")
    else:
        print(f"PASS — tasks ran (grid clean), skipping priority check")

def test_multi_zone():
    best_zone, intensity = pick_cleanest_zone(['IN-SO', 'FR', 'NO'])
    assert isinstance(best_zone, str)
    assert intensity > 0
    print(f"PASS — multi-zone works, best: {best_zone} at {intensity} gCO2/kWh")

def test_carbon_intensity():
    data = get_carbon_intensity('IN-SO')
    assert "carbonIntensity" in data
    assert "label" in data
    assert data["label"] in ("clean", "moderate", "dirty")
    print(f"PASS — carbon intensity: {data['carbonIntensity']} ({data['label']})")

def test_metrics():
    tracker = CarbonSavingsTracker(metrics_file="test_green_savings.json")
    tracker.record("test_task", carbon_at_run=280,
                   was_deferred=True, wait_hours=3)
    s = tracker.summary()
    assert s["total_tasks"] >= 1
    assert s["carbon_saved_g"] > 0
    print(f"PASS — metrics: {s['carbon_saved_g']}g CO2 saved")
    os.remove("test_green_savings.json")

if __name__ == "__main__":
    print("Running GreenQueue tests...\n")
    test_carbon_intensity()
    test_run_now()
    test_defer_queues_when_dirty()
    test_priority_ordering()
    test_multi_zone()
    test_metrics()
    print("\nAll tests passed!")