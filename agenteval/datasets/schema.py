from __future__ import annotations

from pydantic import BaseModel, Field

from agenteval.core.task import Task


class Dataset(BaseModel):
    name: str
    description: str = ""
    version: str = "0.1"
    tasks: list[Task] = Field(default_factory=list)

    def __len__(self) -> int:
        return len(self.tasks)

    def __iter__(self):
        return iter(self.tasks)
