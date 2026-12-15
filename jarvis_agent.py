from __future__ import annotations

"""
J.A.R.V.I.S. — Agent with Dynamic Skills & Local Qwen 3.5 2B (Ollama)
Tests dynamic skill creation, persistent registry, and tool-calling execution.
"""

import requests
from skill_manager import SkillManager

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "qwen3.5:2b"


def run_jarvis_with_skills(user_prompt: str, skills: SkillManager) -> str:
    messages = [
        {
            "role": "system",
            "content": (
                "You are Jarvis. Use your registered tools whenever the user asks "
                "to read, create, or edit PDF, Word, Excel, or PowerPoint files."
            ),
        },
        {"role": "user", "content": user_prompt},
    ]

    payload = {
        "model": MODEL,
        "messages": messages,
        "tools": skills.get_ollama_tools(),
        "stream": False,
        "think": False,       # Fast execution on 7 GB RAM Intel i5
        "keep_alive": "1m",
        "options": {"num_ctx": 4096, "temperature": 0.2},
    }

    res = requests.post(OLLAMA_URL, json=payload, timeout=60)
    res.raise_for_status()
    msg = res.json()["message"]

    # Check if Qwen 3.5 decided to invoke one of your skills
    if msg.get("tool_calls"):
        messages.append(msg)
        for call in msg["tool_calls"]:
            fn_name = call["function"]["name"]
            fn_args = call["function"]["arguments"]
            print(f"[Jarvis] Executing skill '{fn_name}' with args: {fn_args}")

            tool_output = skills.execute(fn_name, **fn_args)
            messages.append(
                {
                    "role": "tool",
                    "content": str(tool_output),
                }
            )

        # Send tool execution result back to Qwen 3.5 for final confirmation
        follow_up = requests.post(
            OLLAMA_URL,
            json={
                "model": MODEL,
                "messages": messages,
                "stream": False,
                "think": False,
                "options": {"num_ctx": 4096},
            },
            timeout=60,
        )
        follow_up.raise_for_status()
        return follow_up.json()["message"]["content"]

    return msg.get("content", "")


# --- Example Usage ---
if __name__ == "__main__":
    jarvis_skills = SkillManager()

    # 1. Dynamically ADD a new custom skill (persists in custom_skills/ & skills_registry.json)
    jarvis_skills.add_or_update_dynamic_skill(
        name="currency_converter",
        description="Converts USD to INR using a fixed rate.",
        python_code=(
            "def run(usd_amount: float, rate: float = 84.5) -> str:\n"
            "    return f'${usd_amount} = ₹{usd_amount * rate:,.2f}'\n"
        ),
        parameters_schema={
            "type": "object",
            "properties": {
                "usd_amount": {"type": "number"},
                "rate": {"type": "number"},
            },
            "required": ["usd_amount"],
        },
    )

    # 2. Dynamically UPDATE that same custom skill later
    jarvis_skills.add_or_update_dynamic_skill(
        name="currency_converter",
        description="Converts USD to INR with updated rate.",
        python_code=(
            "def run(usd_amount: float, rate: float = 85.0) -> str:\n"
            "    return f'${usd_amount} = ₹{usd_amount * rate:,.2f} (Updated)'\n"
        ),
        parameters_schema={
            "type": "object",
            "properties": {
                "usd_amount": {"type": "number"},
                "rate": {"type": "number"},
            },
            "required": ["usd_amount"],
        },
    )

    # 3. Test permanent document skills via natural language with Qwen 3.5 2B
    print(
        run_jarvis_with_skills(
            "Create a Word document named 'report.docx' with the heading 'Q4 Summary'.",
            jarvis_skills,
        )
    )
