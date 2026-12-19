from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from src.eval_gateway.exceptions import APIException
from src.eval_gateway.routers import prompts, runs

app = FastAPI(
    title="AI Prompt Evaluation Gateway",
    description="A RESTful backend API built with FastAPI and Pydantic v2 for managing versioned LLM prompt templates evaluation datasets, and async batch evaluation runs." 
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


app.include_router(prompts.router)
app.include_router(runs.router)