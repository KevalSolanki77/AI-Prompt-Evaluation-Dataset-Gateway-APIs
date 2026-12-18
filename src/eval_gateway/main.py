from typing import Annotated
from fastapi import FastAPI, status, Query, Request, Depends
from fastapi.responses import JSONResponse
from src.eval_gateway.store import load_prompts, save_prompts
from src.eval_gateway.schemas import CreatePrompt, UpdatePrompt
from src.eval_gateway.exceptions import APIException
from src.eval_gateway.dependencies import get_current_role, require_admin


app = FastAPI(
    title="AI Prompt Evaluation Gateway",
    description="FastAPI App" 
)

@app.exception_handler(APIException)
async def api_exception_handler(request: Request, e: APIException) -> JSONResponse:
    return JSONResponse(
        status_code=e.status_code,
        media_type="application/problem+json",
        content={
            "type": e.type,
            "title": e.title,
            "status": e.status_code,
            "detail": e.detail,
            "instance": str(request.url.path)
        }
    )

@app.get("/")
async def home():
    return {
        "Service": "AI Prompt Evaluation Gateway",
    }


# List all prompts that are in the Database
@app.get("/v1/prompts")
async def list_prompts(
    role: Annotated[str, Depends(get_current_role)],
    tag: Annotated[str | None, Query(min_length=2, max_length=30, description='Filter Prompts by tags')] = None,
    limit: Annotated[int, Query(ge=1, le = 100, description='Max number of items to return')] = 3,
    offset: Annotated[int, Query(ge=0, description='Number of items to skip')] = 0
):
    prompts = list(load_prompts().values())
    
    if tag:
        prompts = [v for v in prompts if tag in v['tags']]

    return JSONResponse({
        "total": len(prompts),
        "limit": limit,
        "offset": offset,
        "result": prompts[offset: offset+limit]
    }, status_code=status.HTTP_200_OK)


# Fetch a particular Prompt
@app.get("/v1/prompts/{prompt_id}")
async def fetch_prompt(prompt_id: str, role: Annotated[str, Depends(get_current_role)]):
    prompts = load_prompts()

    if prompt_id not in prompts:
        raise APIException(
            title="Prompt Not Found",
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Prompt {prompt_id} does not exist."
        )

    prompt = prompts[prompt_id]
    return JSONResponse(content=prompt, status_code=status.HTTP_200_OK)


# Create a new prompt
@app.post("/v1/prompts", status_code=status.HTTP_201_CREATED)
async def create_prompt(prompt: CreatePrompt, role: Annotated[str, Depends(require_admin)]):

    prompts = load_prompts()

    if prompt.id in prompts:
        raise APIException(
            title="Prompt already exists",
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Prompt {prompt.id} already exists."
        )

    prompts[prompt.id] = prompt.model_dump()

    save_prompts(prompts)


## Update existing prompt
@app.patch("/v1/prompts/{prompt_id}", status_code=status.HTTP_200_OK)
async def update_prompt(prompt_id:str, prompt_data: UpdatePrompt, role: Annotated[str, Depends(require_admin)]):
    prompts = load_prompts()

    if prompt_id not in prompts:
        raise APIException(
            title="Prompt does not exists",
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Prompt {prompt_id} does not exist."
        )

    for key, value in prompt_data.model_dump(exclude_unset=True).items():
        prompts[prompt_id][key] = value

    save_prompts(prompts)

@app.delete("/v1/prompts/{prompt_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_prompt(prompt_id:str, role: Annotated[str, Depends(require_admin)]):

    prompts = load_prompts()

    if prompt_id not in prompts:
        raise APIException(
            title="Prompt does not exist.",
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Prompt {prompt_id} does not exist."
        )

    del prompts[prompt_id]

    save_prompts(prompts)

