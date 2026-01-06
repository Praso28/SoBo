from datetime import datetime

def log(stage, message, run_id=None):
    ts = datetime.now().isoformat(timespec="seconds")
    rid = f"[{run_id}]" if run_id else ""
    print(f"{ts} {rid} [{stage}] {message}")
