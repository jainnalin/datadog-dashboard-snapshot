from datetime import datetime, timezone


def get_date_and_time_string():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d_%H-%M-%S")
