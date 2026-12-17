from pydantic import BaseModel, Field
from typing import Annotated, Optional

class CreatePrompt(BaseModel):
    id: Annotated[str, Field(..., min_length=6, description="Prompt ID", examples=["pr_101"])]
    name: Annotated[str, Field(..., min_length=5, description="Description of the Prompt", examples=["RAG Context Summarizer"])]
    template: Annotated[str, Field(..., description="Templete that was used for the prompt", examples=['Answer {{question}} using only: {{context}}'])]
    model: Annotated[str, Field(..., description="Name of the model", examples=["gpt-4o-mini"])]
    tags: Annotated[list[str], Field(default_factory=list, min_length=2, description="Tags that represents the prompts", examples=[["rag", "production"]])]

class UpdatePrompt(BaseModel):
    name: Annotated[Optional[str], Field(default=None,min_length=5,description="Description of the Prompt", examples=["RAG Context Summarizer"])]
    template: Annotated[Optional[str], Field(default=None,description="Templete that was used for the prompt", examples=['Answer {{question}} using only: {{context}}'])]
    model: Annotated[Optional[str], Field(default=None,description="Name of the model", examples=["gpt-4o-mini"])]
    tags: Annotated[Optional[list[str]], Field(default=None, min_length=2, description="Tags that represents the prompts", examples=[["rag", "production"]])]

