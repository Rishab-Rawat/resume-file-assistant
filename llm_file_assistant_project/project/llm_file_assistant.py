"""
llm_file_assistant.py
======================

Wires the tools in fs_tools.py up to an LLM using native tool use /
function calling, and exposes a simple chat loop where the user can ask
natural-language questions about a folder of resumes.

Supports two providers, switchable with the PROVIDER env var:
    - "anthropic"  (default) -- uses the Anthropic Messages API directly
    - "openrouter"            -- uses OpenRouter's OpenAI-compatible API,
                                  so you can use an OpenRouter key instead
                                  of an Anthropic key

Example queries this assistant can handle:
    - "List all resumes in the resumes folder"
    - "Read resume_john_doe.pdf"
    - "Find resumes mentioning Python experience"
    - "Create a summary file for resume_john_doe.pdf"

Usage
-----
    # Anthropic (default)
    export ANTHROPIC_API_KEY=sk-ant-...
    python llm_file_assistant.py                     # interactive chat
    python llm_file_assistant.py "list resumes"       # single query

    # OpenRouter
    export PROVIDER=openrouter
    export OPENROUTER_API_KEY=sk-or-...
    export OPENROUTER_MODEL=anthropic/claude-3.5-sonnet   # optional override
    python llm_file_assistant.py

Requires: anthropic, openai  (pip install -r requirements.txt)
"""

from __future__ import annotations

import json
import os
import sys

import fs_tools

RESUMES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resumes")

PROVIDER = os.environ.get("PROVIDER", "anthropic").strip().lower()

# Default models per provider. Override with ANTHROPIC_MODEL / OPENROUTER_MODEL.
# Note: on OpenRouter, pick a model that supports tool/function calling --
# most instruct-tuned frontier models do (Claude, GPT-4o family, Llama 3.3
# 70B, Gemini, etc). Some small "free" models do NOT support tools well.
ANTHROPIC_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-5")
OPENROUTER_MODEL = os.environ.get("OPENROUTER_MODEL", "anthropic/claude-3.5-sonnet")

SYSTEM_PROMPT = f"""\
You are a file assistant that helps a recruiter work with a folder of
resume files. You have tools to read, list, write, and search files.

The resumes folder is at: {RESUMES_DIR}
Supported resume formats: .txt, .pdf, .docx

Guidelines:
- When the user refers to "the resumes folder" or similar, use the path above.
- When asked to find resumes mentioning a topic (e.g. "Python experience"),
  first list the files in the folder, then use search_in_file on each
  candidate file, and summarize which resumes matched and why.
- When asked to summarize or create a summary file, first read the
  source resume, write a concise summary, then use write_file to save
  it (e.g. alongside the original, with a "_summary.txt" suffix).
- Always explain what you did in plain language after using tools.
"""

# --------------------------------------------------------------------------
# Tool schema -- defined once in a provider-neutral shape, then converted
# below into whichever format each API expects.
# --------------------------------------------------------------------------

TOOL_DEFS = [
    {
        "name": "read_file",
        "description": (
            "Read a resume file (.txt, .pdf, or .docx) and return its "
            "extracted text content plus file metadata."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "filepath": {
                    "type": "string",
                    "description": "Path to the file to read.",
                }
            },
            "required": ["filepath"],
        },
    },
    {
        "name": "list_files",
        "description": (
            "List files in a directory with metadata (name, size, "
            "modified date). Optionally filter by extension."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "directory": {
                    "type": "string",
                    "description": "Directory to list files from.",
                },
                "extension": {
                    "type": "string",
                    "description": (
                        "Optional file extension filter, e.g. '.pdf' or 'pdf'."
                    ),
                },
            },
            "required": ["directory"],
        },
    },
    {
        "name": "write_file",
        "description": (
            "Write text content to a file, creating parent directories "
            "if they don't exist. Use this to save summaries or reports."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "filepath": {
                    "type": "string",
                    "description": "Destination file path.",
                },
                "content": {
                    "type": "string",
                    "description": "Text content to write to the file.",
                },
            },
            "required": ["filepath", "content"],
        },
    },
    {
        "name": "search_in_file",
        "description": (
            "Search for a keyword or phrase inside a file's content "
            "(case-insensitive) and return each match with surrounding "
            "context."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "filepath": {
                    "type": "string",
                    "description": "File to search.",
                },
                "keyword": {
                    "type": "string",
                    "description": "Keyword or phrase to search for.",
                },
            },
            "required": ["filepath", "keyword"],
        },
    },
]

# Map tool name -> actual Python callable (shared by both providers)
TOOL_FUNCTIONS = {
    "read_file": fs_tools.read_file,
    "list_files": fs_tools.list_files,
    "write_file": fs_tools.write_file,
    "search_in_file": fs_tools.search_in_file,
}


def execute_tool(name: str, tool_input: dict):
    """Dispatch a tool call from the LLM to the matching Python function."""
    func = TOOL_FUNCTIONS.get(name)
    if func is None:
        return {"success": False, "error": f"Unknown tool: {name}"}
    try:
        return func(**tool_input)
    except TypeError as exc:
        return {"success": False, "error": f"Bad arguments for {name}: {exc}"}


# --------------------------------------------------------------------------
# Anthropic backend
# --------------------------------------------------------------------------

def _anthropic_tools():
    return [
        {
            "name": t["name"],
            "description": t["description"],
            "input_schema": t["parameters"],
        }
        for t in TOOL_DEFS
    ]


def run_conversation_anthropic(client, user_message: str, verbose: bool = True) -> str:
    """Agentic loop using the Anthropic Messages API's native tool use."""
    tools = _anthropic_tools()
    messages = [{"role": "user", "content": user_message}]

    while True:
        response = client.messages.create(
            model=ANTHROPIC_MODEL,
            max_tokens=2000,
            system=SYSTEM_PROMPT,
            tools=tools,
            messages=messages,
        )

        text_parts = [b.text for b in response.content if b.type == "text"]
        tool_calls = [b for b in response.content if b.type == "tool_use"]

        if verbose and text_parts:
            print("\n[Assistant]:", "\n".join(text_parts))

        if response.stop_reason != "tool_use":
            return "\n".join(text_parts)

        messages.append({"role": "assistant", "content": response.content})

        tool_results = []
        for call in tool_calls:
            if verbose:
                print(f"\n[Tool Call] {call.name}({json.dumps(call.input)})")

            result = execute_tool(call.name, call.input)

            if verbose:
                preview = json.dumps(result)
                if len(preview) > 300:
                    preview = preview[:300] + "..."
                print(f"[Tool Result] {preview}")

            tool_results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": call.id,
                    "content": json.dumps(result),
                }
            )

        messages.append({"role": "user", "content": tool_results})


# --------------------------------------------------------------------------
# OpenRouter backend (OpenAI-compatible chat.completions + function calling)
# --------------------------------------------------------------------------

def _openai_style_tools():
    return [
        {
            "type": "function",
            "function": {
                "name": t["name"],
                "description": t["description"],
                "parameters": t["parameters"],
            },
        }
        for t in TOOL_DEFS
    ]


def run_conversation_openrouter(client, user_message: str, verbose: bool = True) -> str:
    """Agentic loop using OpenRouter's OpenAI-compatible tool calling."""
    tools = _openai_style_tools()
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]

    while True:
        response = client.chat.completions.create(
            model=OPENROUTER_MODEL,
            max_tokens=2000,
            tools=tools,
            messages=messages,
        )

        choice = response.choices[0]
        message = choice.message
        tool_calls = message.tool_calls or []

        if verbose and message.content:
            print("\n[Assistant]:", message.content)

        if not tool_calls:
            return message.content or ""

        # Append the assistant's turn (must include tool_calls to satisfy
        # the OpenAI-compatible message format) then run each tool call.
        messages.append(
            {
                "role": "assistant",
                "content": message.content,
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                    for tc in tool_calls
                ],
            }
        )

        for tc in tool_calls:
            args = json.loads(tc.function.arguments or "{}")

            if verbose:
                print(f"\n[Tool Call] {tc.function.name}({json.dumps(args)})")

            result = execute_tool(tc.function.name, args)

            if verbose:
                preview = json.dumps(result)
                if len(preview) > 300:
                    preview = preview[:300] + "..."
                print(f"[Tool Result] {preview}")

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(result),
                }
            )


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------

def build_client_and_runner():
    """Return (client, run_conversation_fn) for whichever PROVIDER is set."""
    if PROVIDER == "openrouter":
        import openai  # OpenRouter speaks the OpenAI API dialect

        api_key = os.environ.get("OPENROUTER_API_KEY")
        if not api_key:
            print("ERROR: set the OPENROUTER_API_KEY environment variable.")
            sys.exit(1)

        client = openai.OpenAI(
            api_key=api_key,
            base_url="https://openrouter.ai/api/v1",
        )
        return client, run_conversation_openrouter

    # default: anthropic
    import anthropic

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("ERROR: set the ANTHROPIC_API_KEY environment variable.")
        print("(Or set PROVIDER=openrouter and OPENROUTER_API_KEY to use OpenRouter instead.)")
        sys.exit(1)

    client = anthropic.Anthropic(api_key=api_key)
    return client, run_conversation_anthropic


def main():
    client, run_conversation = build_client_and_runner()
    model_used = OPENROUTER_MODEL if PROVIDER == "openrouter" else ANTHROPIC_MODEL

    if len(sys.argv) > 1:
        # Single-shot query mode: python llm_file_assistant.py "list resumes"
        query = " ".join(sys.argv[1:])
        run_conversation(client, query)
        return

    # Interactive chat loop
    print(f"LLM File Assistant -- provider: {PROVIDER}, model: {model_used}")
    print("Resumes folder:", RESUMES_DIR)
    print("Type a query (or 'quit' to exit).\n")
    print("Examples:")
    print("  - Read all resumes in the resumes folder")
    print("  - Find resumes mentioning Python experience")
    print("  - Create a summary file for resume_john_doe.pdf")
    print()

    while True:
        try:
            query = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if not query:
            continue
        if query.lower() in {"quit", "exit"}:
            print("Goodbye!")
            break

        run_conversation(client, query)


if __name__ == "__main__":
    main()
