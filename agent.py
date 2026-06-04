# agent.py
import openai
import json
import re
from tools import (
    web_search, calculator, read_csv_file, code_executor, get_current_weather
)

client = openai.OpenAI(
    base_url="http://localhost:1234/v1",
    api_key="not-needed"
)

# Tool definitions
tools = [
    {
        "type": "function",
        "function": {
            "name": "execute_python",
            "description": "Execute Python code and return output. Use for data analysis, calculations, or automation.",
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {"type": "string", "description": "Python code to execute (use print for output)"},
                    "timeout": {"type": "integer", "description": "Max seconds (default 30)", "default": 30}
                },
                "required": ["code"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "Search the internet for current information.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search keywords"},
                    "max_results": {"type": "integer", "description": "Number of results (default 5)", "default": 5}
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "calculator",
            "description": "Evaluate a mathematical expression.",
            "parameters": {
                "type": "object",
                "properties": {
                    "expression": {"type": "string", "description": "Math expression (e.g., '2+2')"}
                },
                "required": ["expression"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "read_csv_file",
            "description": "Read and display a CSV file from disk.",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {"type": "string", "description": "Path to CSV file"},
                    "max_rows": {"type": "integer", "description": "Max rows (default 50)", "default": 50}
                },
                "required": ["file_path"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_current_weather",
            "description": "Get current weather for a city.",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "City name"}
                },
                "required": ["city"]
            }
        }
    }
]

available_functions = {
    "execute_python": lambda **kwargs: code_executor.format_output(code_executor.execute(**kwargs)),
    "web_search": web_search,
    "calculator": calculator,
    "read_csv_file": read_csv_file,
    "get_current_weather": get_current_weather
}

def run_agent(messages, enable_thinking=False, verbose=False):
    """
    Process the conversation with tool calling.
    messages: list of dicts (system, user, assistant, tool).
    Returns final assistant response content.
    """
    extra_body = {}
    if not enable_thinking:
        extra_body["chat_template_kwargs"] = {"enable_thinking": False}

    max_turns = 15
    for _ in range(max_turns):
        response = client.chat.completions.create(
            model="qwen/qwen3.6-35b-a3b",
            messages=messages,
            tools=tools,
            tool_choice="auto",
            temperature=0.6,
            top_p=0.95,
            extra_body=extra_body
        )
        msg = response.choices[0].message
        messages.append(msg)

        if msg.tool_calls:
            for tc in msg.tool_calls:
                func_name = tc.function.name
                try:
                    args = json.loads(tc.function.arguments)
                except json.JSONDecodeError:
                    # Sometimes the model sends raw code; try to extract
                    raw = tc.function.arguments
                    if func_name == "execute_python":
                        code_match = re.search(r'```python\n(.*?)```', raw, re.DOTALL)
                        if code_match:
                            args = {"code": code_match.group(1).strip()}
                        else:
                            args = {"code": raw}
                    else:
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tc.id,
                            "name": func_name,
                            "content": f"Invalid JSON: {raw}"
                        })
                        continue
                func = available_functions.get(func_name)
                if func:
                    try:
                        result = func(**args)
                    except Exception as e:
                        result = f"Tool error: {e}"
                else:
                    result = f"Unknown function: {func_name}"
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "name": func_name,
                    "content": result
                })
            continue
        # No tool calls -> final answer
        if msg.content:
            return msg.content
        break
    return "I wasn't able to complete the task."