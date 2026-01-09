from dataclasses import dataclass
from typing import Dict, Optional


@dataclass
class Command:
    intent: str
    payload: Dict
    constraints: Optional[Dict] = None
    context: Optional[Dict] = None
    run_id: Optional[str] = None
    source: str = "cli"
