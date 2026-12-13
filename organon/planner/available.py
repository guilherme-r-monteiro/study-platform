from datetime import date
from statistics import mean


def available_minutes(
    targets: dict[date, int], actual_minutes_14d: list[float], today: date
) -> dict[date, float]:
    future = {
        day: float(minutes) for day, minutes in sorted(targets.items()) if day >= today
    }
    past = [minutes for day, minutes in targets.items() if day < today]
    if not past or not actual_minutes_14d or mean(past) == 0:
        return future
    factor = mean(actual_minutes_14d) / mean(past)
    if factor >= 1:
        return future
    return {day: minutes * factor for day, minutes in future.items()}
