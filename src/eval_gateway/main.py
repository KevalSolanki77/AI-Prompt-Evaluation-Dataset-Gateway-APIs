import json
from typing import Annotated
from fastapi import FastAPI, HTTPException, status, Query
from fastapi.responses import JSONResponse, Response
from src.eval_gateway.store import load_prompts, save_prompts
from src.eval_gateway.schemas import CreatePrompt, UpdatePrompt

app = FastAPI(
    title="AI Prompt Evaluation Gateway",
    description="FastAPI App" 
)

@app.get("/")
async def home():
    return {
        "Service": "AI Prompt Evaluation Gateway",
    }


# List all prompts that are in the Database
@app.get("/v1/prompts")
async def list_prompts(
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
async def fetch_prompt(prompt_id: str):
    prompts = load_prompts()

    if prompt_id not in prompts:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prompt Not Found!!")

    prompt = prompts[prompt_id]
    return JSONResponse(content=prompt, status_code=status.HTTP_200_OK)


# Create a new prompt
@app.post("/v1/prompts", status_code=status.HTTP_201_CREATED)
async def create_prompt(prompt: CreatePrompt):

    prompts = load_prompts()

    if prompt.id in prompts:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Prompt already exists in the Database")

    prompts[prompt.id] = prompt.model_dump()

    save_prompts(prompts)


@app.patch("/v1/prompts/{prompt_id}", status_code=status.HTTP_200_OK)
async def update_prompt(prompt_data: UpdatePrompt, prompt_id:str):
    prompts = load_prompts()

    if prompt_id not in prompts:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prompt Not Found")

    for key, value in prompt_data.model_dump(exclude_unset=True).items():
        prompts[prompt_id][key] = value

    save_prompts(prompts)

@app.delete("/v1/prompts/{prompt_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_prompt(prompt_id:str):

    prompts = load_prompts()

    if prompt_id not in prompts:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Prompt Not Found!!!"
        )

    del prompts[prompt_id]

    save_prompts(prompts)

