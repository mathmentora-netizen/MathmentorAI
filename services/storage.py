import json
import os
from threading import Lock

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")

_file_lock = Lock()


def data_path(filename):
    return os.path.join(DATA_DIR, filename)


def load_json(filename, default_value):
    path = data_path(filename)

    if not os.path.exists(path):
        return default_value

    with _file_lock:
        with open(path, "r", encoding="utf-8") as file:
            return json.load(file)


def save_json(filename, data):
    path = data_path(filename)

    with _file_lock:
        with open(path, "w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=4)