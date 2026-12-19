from datetime import datetime 
from typing import Annotated, Literal, Optional
from pydantic import BaseModel, Field

class CreateRun(BaseModel):
    dataset_name:  Annotated[str, Field(default="default", min_length=1, examples=["smoke-test"])]

class RunOut(BaseModel):
    id: Annotated[str, Field(..., description="ID of the run", examples=['run_101'])]
    prompt_id: Annotated[str, Field(..., min_length=6, description="Prompt ID", examples=["pr_101"])]
    dataset_name: Annotated[str, Field(default="default", min_length=1, examples=["smoke-test"])]
    status: Literal["queued", "running","completed", "failed"]
    created_at: datetime
    completed_at: datetime | None = None
    total_cases: int = 0
    passed_cases: int = 0
    pass_rate: float | None = None
    error: str | None = None