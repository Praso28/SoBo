from dataclasses import dataclass, field
from typing import Dict, Any
import uuid
import time

@dataclass
class RunContext:
    run_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    job_id: str | None = None
    data: Dict[str, Any] = field(default_factory=dict)
    timestamps: Dict[str, float] = field(default_factory=dict)

    def mark(self, key: str):
        self.timestamps[key] = time.time()

    @staticmethod
    def generate_run_id() -> str:
        return str(uuid.uuid4())[:8]
