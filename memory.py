import json
import sys
import threading
from pathlib import Path

if getattr(sys, "frozen", False):
    project_dir = Path(sys.executable).resolve().parent.parent
else:
    project_dir = Path(__file__).resolve().parent

files_dir = project_dir

class Memory:
    def __init__(self, file):
        self.file = project_dir / f"files/{file}"
        self._save_lock = threading.Lock()

    def save_to_file(self, item):
        with self._save_lock:
            with open(self.file, "w", encoding="utf-8") as file:
                json.dump(item, file, indent=4)   

    def get_file_data(self, is_list):
        with self._save_lock:
            if self.file.exists() and self.file.stat().st_size > 0:
                with open(self.file, "r", encoding="utf-8") as file:
                    data = json.load(file)
            else:
                if is_list == True:
                    data = []
                else: 
                    data = {}

            return data

    def append_file(self, item):
        with self._save_lock:
            if self.file.exists() and self.file.stat().st_size > 0:
                with open(self.file, "r", encoding="utf-8") as file:
                    data = json.load(file)
            else:
                data = []  # Start with an empty list if missing or empty

            data.append(item)

            with open(self.file, "w", encoding="utf-8") as file:
                json.dump(data, file, indent=4)