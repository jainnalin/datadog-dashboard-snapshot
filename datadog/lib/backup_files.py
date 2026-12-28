import json
import os


def latest_json_file(directory):
    files = sorted(f for f in os.listdir(directory) if f.endswith(".json"))
    if not files:
        return None
    return os.path.join(directory, files[-1])


def load_latest_json(directory):
    path = latest_json_file(directory)
    if path is None:
        return None
    with open(path) as f:
        return json.load(f)
