import time
import asyncio
import random
from datetime import datetime, timezone
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, status, Depends

from eval_gateway.db.store import RUNS_DB, load_prompts
from eval_gateway.schemas.run import RunOut, CreateRun
from eval_gateway.dependencies import require_admin, get_current_role
from eval_gateway.exceptions import APIException

router = APIRouter(prefix="/v1", tags=["Evaluation Runs"])


## simulates single LLM call with Async
async def execute_single_case(case_id, semaphore) -> dict:
    async with semaphore:
        start = time.perf_counter()
        await asyncio.sleep(random.random())  # simulating Network latency
        end = time.perf_counter()
        latency_ms = round((end - start) * 1000, 4)
        return {
            "case_id": case_id,
            "passed": random.randint(0,3),
            "latency_ms": latency_ms
        }


## Executes the test on given prompt 
async def execute_eval_run(run_id: str, prompt_id: str, max_concurrent: int = 5) -> None:
    try:
        semaphore = asyncio.Semaphore(max_concurrent)  # Number of Test case that concurretly run
        
        RUNS_DB[run_id]["status"] = "running"

        ## simulating the Execution 
        tasks = [execute_single_case(i+1, semaphore) for i in range(random.randint(1, 10))]
        results = await asyncio.gather(*tasks)

        total_cases = len(results)
        passed_cases = sum(1 for res in results if res.get("passed"))
        
        RUNS_DB[run_id].update({
            "status": "completed",
            "completed_at": datetime.now(timezone.utc),
            "total_cases": total_cases,
            "passed_cases": passed_cases,
            "pass_rate": round(passed_cases / total_cases, 2),
        })
    except Exception as e:
        RUNS_DB[run_id].update({
            "status": "failed",
            "completed_at": datetime.now(timezone.utc),
            "error": str(e),
        })


@router.post("/prompts/{prompt_id}/runs",
             response_model=RunOut,
             status_code=status.HTTP_202_ACCEPTED)
async def trigger_eval_run(
    prompt_id: str,
    payload: CreateRun,
    background_tasks: BackgroundTasks,
    role: Annotated[str, Depends(require_admin)]
):
    prompts = load_prompts()
    if prompt_id not in prompts:
        raise APIException(
            title="Prompt does not exist.",
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Prompt {prompt_id} does not exists"
        )

    run_id = f"run_{uuid4().hex[:8]}"
    record = {
        "id": run_id,
        "prompt_id": prompt_id,
        "dataset_name": payload.dataset_name,
        "status": "queued",
        "created_at": datetime.now(timezone.utc),
        "completed_at":None,
        "total_cases": 0,
        "passed_cases": 0,
        "pass_rate": None,
        "error": None 
    }

    RUNS_DB[run_id] = record
    background_tasks.add_task(execute_eval_run, run_id, prompt_id)
    return record


## Fetching details about test run
@router.get("/runs/{run_id}", response_model=RunOut, status_code=status.HTTP_200_OK)
async def get_eval_run(run_id: str, role: Annotated[str, Depends(get_current_role)]):
    run = RUNS_DB.get(run_id)
    if not run:
        raise APIException(
            status_code=status.HTTP_404_NOT_FOUND,
            title='Resource not found',
            detail=f"Evaluation run {run_id} does not exist."
        )
    return run
