from pydantic import BaseModel
from typing import List, Dict, Any, Optional, Type
import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY"), base_url="https://openrouter.ai/api/v1"
)


class GrokResponse(BaseModel):
    content: str


def helper_function(
    messages: list,
    allow_search: bool = False,
    allow_web_search: bool = False,
    output_model: Optional[Type[BaseModel]] = None,
) -> Any:
    tools = []
    if allow_search:
        tools.append(
            {
                "type": "function",
                "function": {
                    "name": "x_keyword_search",
                    "description": "Search X posts",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {"type": "string"},
                            "limit": {"type": "integer", "default": 3},
                            "mode": {
                                "type": "string",
                                "enum": ["Top", "Latest"],
                                "default": "Top",
                            },
                        },
                        "required": ["query"],
                    },
                },
            }
        )
    if allow_web_search:
        tools.append(
            {
                "type": "function",
                "function": {
                    "name": "web_search",
                    "description": "Search the web",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {"type": "string"},
                            "num_results": {"type": "integer", "default": 10},
                        },
                        "required": ["query"],
                    },
                },
            }
        )

    kwargs = {}
    if tools:
        kwargs["tools"] = tools
        kwargs["tool_choice"] = "auto"

    if output_model:
        response = client.responses.parse(
            model="grok-4-fast-reasoning",
            input=messages,
            text_format=output_model,
            **kwargs,
        )
        return response.output_parsed
    else:
        response = client.responses.create(
            model="grok-4-fast-reasoning", input=messages, **kwargs
        )
        content = response.output[0].content if response.output else ""
        return GrokResponse(content=content)
