import json
import os
from datetime import datetime

def save_session_log(log_data: dict, log_dir: str = "logs") -> str:
    os.makedirs(log_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    fname = os.path.join(log_dir, f"session_{timestamp}.json")
    with open(fname, "w") as f:
        json.dump(log_data, f, indent=2)
    return fname