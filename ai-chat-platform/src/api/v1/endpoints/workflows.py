from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Any
from src.services.workflow_service import WorkflowService

router = APIRouter()
workflow_service = WorkflowService()

class WorkflowCreate(BaseModel):
    name: str
    steps: List[Dict[str, Any]]

class WorkflowResponse(BaseModel):
    id: str
    name: str
    steps: List[Dict[str, Any]]

@router.post("/workflows/", response_model=WorkflowResponse)
async def create_workflow(workflow: WorkflowCreate):
    try:
        created_workflow = await workflow_service.create_workflow(workflow)
        return created_workflow
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/workflows/{workflow_id}", response_model=WorkflowResponse)
async def get_workflow(workflow_id: str):
    try:
        workflow = await workflow_service.get_workflow(workflow_id)
        if not workflow:
            raise HTTPException(status_code=404, detail="Workflow not found")
        return workflow
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/workflows/", response_model=List[WorkflowResponse])
async def list_workflows():
    try:
        workflows = await workflow_service.list_workflows()
        return workflows
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))