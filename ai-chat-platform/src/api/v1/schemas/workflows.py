from pydantic import BaseModel
from typing import List, Optional

class WorkflowStep(BaseModel):
    step_id: str
    description: str
    action: str
    parameters: Optional[dict] = None

class Workflow(BaseModel):
    workflow_id: str
    name: str
    steps: List[WorkflowStep]
    status: str

class WorkflowCreate(BaseModel):
    name: str
    steps: List[WorkflowStep]

class WorkflowUpdate(BaseModel):
    name: Optional[str] = None
    steps: Optional[List[WorkflowStep]] = None
    status: Optional[str] = None