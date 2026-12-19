import re
from pydantic import BaseModel, Field, field_validator, computed_field
from typing import Annotated, Optional

class CreatePrompt(BaseModel):
    id: Annotated[str, Field(..., min_length=6, description="Prompt ID", examples=["pr_101"])]
    name: Annotated[str, Field(..., min_length=5, description="Description of the Prompt", examples=["RAG Context Summarizer"])]
    template: Annotated[str, Field(..., description="Templete that was used for the prompt", examples=['Answer {{question}} using only: {{context}}'])]
    model: Annotated[str, Field(..., description="Name of the model", examples=["gpt-4o-mini"])]
    tags: Annotated[list[str], Field(default_factory=list, min_length=2, description="Tags that represents the prompts", examples=[["rag", "production"]])]


    ## Extracting the Input variables from the templates 
    @computed_field
    @property
    def input_variables(self) -> list[str]:
        variables = re.findall(r'\{\{(\w+)\}\}', self.template)
        return list(dict.fromkeys(variables))

    @field_validator('tags', mode='before')
    @classmethod
    def coerce_none_tags(cls, value) -> list[str]:
        return [] if value is None else value

    @field_validator('tags', mode='after')
    @classmethod
    def validate_template(cls, value:list[str]):
        cleaned = [v.strip().lower() for v in value]
        return list(dict.fromkeys(cleaned))
        
        
        
class UpdatePrompt(BaseModel):
    name: Annotated[Optional[str], Field(default=None,min_length=5,description="Description of the Prompt", examples=["RAG Context Summarizer"])]
    template: Annotated[Optional[str], Field(default=None,description="Templete that was used for the prompt", examples=['Answer {{question}} using only: {{context}}'])]
    model: Annotated[Optional[str], Field(default=None,description="Name of the model", examples=["gpt-4o-mini"])]
    tags: Annotated[Optional[list[str]], Field(default=None, description="Tags that represents the prompts", examples=[["rag", "production"]])]

    @computed_field
    @property
    def input_variables(self) -> list[str]:
        if self.template is None:
            return None
        variables = re.findall(r'\{\{(\w+)\}\}', self.template)
        return list(dict.fromkeys(variables))

    @field_validator('tags', mode='after')
    @classmethod
    def validate_template(cls, tags:list[str]):
        if tags is None:
            return None 
        cleaned_tags = [tag.strip().lower() for tag in tags]
        return list(dict.fromkeys(cleaned_tags))

