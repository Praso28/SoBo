"""
Structured logging for the content system

Provides both simple log() function and standard logger object
"""
import logging
import os
import sys
from datetime import datetime

# Configure logging directory
LOG_DIR = os.path.join(os.path.dirname(__file__), "logs")
os.makedirs(LOG_DIR, exist_ok=True)

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
log_file = os.path.join(LOG_DIR, "app.log")

# Create logger instance
logger = logging.getLogger("mission")
logger.setLevel(getattr(logging, LOG_LEVEL, logging.INFO))

# Avoid adding duplicate handlers on repeated imports
if not logger.handlers:
    fmt = "%(asctime)s [%(levelname)s] %(name)s - %(message)s"
    formatter = logging.Formatter(fmt)

    # Console handler
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(formatter)
    logger.addHandler(sh)

    # File handler
    fh = logging.FileHandler(log_file, encoding="utf-8")
    fh.setFormatter(formatter)
    logger.addHandler(fh)


# Legacy log() function for backward compatibility
def log(stage, message, run_id=None):
    """
    Simple logging function for backward compatibility
    
    Args:
        stage: Log category/stage
        message: Log message
        run_id: Optional run identifier
    """
    ts = datetime.now().isoformat(timespec="seconds")
    rid = f"[{run_id}]" if run_id else ""
    log_msg = f"{ts} {rid} [{stage}] {message}"
    print(log_msg)
    
    # Also write to file
    with open(log_file, 'a', encoding='utf-8') as f:
        f.write(log_msg + '\n')
