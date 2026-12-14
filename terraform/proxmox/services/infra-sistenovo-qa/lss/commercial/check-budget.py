"""Read-only CT637 budget regression checks. Run inside crm-api."""
from datetime import datetime, timezone
from app.routers.v1.linkedin_rate_limits import invitation_budget, invitation_window, madrid_day_bounds_utc

def window(at):
    return invitation_window(madrid_day_bounds_utc(datetime.fromisoformat(at))[0])

assert window("2026-12-18T22:59:59+00:00")[2]
assert not window("2026-12-18T23:00:00+00:00")[2]
assert not window("2026-12-20T22:59:59+00:00")[2]
start, end, workday = window("2026-12-20T23:00:00+00:00")
assert workday and start == datetime(2026, 12, 20, 23, tzinfo=timezone.utc)
for date, hours in [("2026-03-27", 167), ("2026-10-23", 169)]:
    start, end, _ = window(date)
    assert (end-start).total_seconds() == 3600*hours
assert invitation_budget(0, 0, 11, True, False)["remaining"] == 10
assert invitation_budget(2, 49, 10, True, False)["remaining"] == 1
for args in [(10, 10, 10, True, False), (0, 50, 10, True, False),
             (0, 0, 10, False, False), (0, 0, 10, True, True), (0, 0, 0, True, False)]:
    assert not invitation_budget(*args)["can_send"]
print("Madrid, DST, weekdays, daily and weekly caps, cooldown OK")
