from abc import ABC, abstractmethod
from typing import Any, Dict

class Agent(ABC):
    def __init__(self, name: str):
        self.name = name

    @abstractmethod
    def act(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Perform the agent's responsibility.
        Must be deterministic given context.
        """
        pass
