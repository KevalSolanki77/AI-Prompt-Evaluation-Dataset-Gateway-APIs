import json
from pathlib import Path

PROMPT_PATH = Path("store.py").parent / "prompts.json"

def load_prompts() -> dict:
    with open(PROMPT_PATH, 'r', encoding='utf-8') as f:
        data = json.load(f)
    return data

def save_prompts(prompts):
    with open(PROMPT_PATH, 'w') as f:
        json.dump(prompts, f)

# def save_prompts()