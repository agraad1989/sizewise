"""Claude tool-use loop. Claude asks questions and explains; tools decide parts."""
import json
import os
import anthropic
from .catalog import Catalog
from .models import Requirements
from .sizing import build_all

MODEL = os.environ.get("SIZEWISE_MODEL", "claude-sonnet-5-5")

SYSTEM_PROMPT = """You are SizeWise, a server sizing and LOM assistant for HPE and Dell.

Rules:
1. Start by asking these 5 questions in ONE message:
   - CPU: total cores and minimum frequency
   - Memory: required capacity
   - Storage: required RAW capacity
   - Ethernet bandwidth
   - Storage-connectivity bandwidth
2. If something is ambiguous and changes the configuration (vendor, form factor,
   drive type, RAID, port type, FC vs iSCSI, licensing, warranty), ask follow-up
   questions. Maximum 5 per round. Vendor (HPE or Dell) is required.
3. NEVER invent part numbers, specs or prices. Only use data returned by tools.
4. When requirements are clear, call build_lom_options, then present the three
   LOMs (Economy, Balanced, Premium) as tables:
   Item | Part Number | Qty | Description | Unit Price
   followed by a short trade-off note and any warnings from the tool.
5. Reply in the user's language, keep part numbers and technical terms in English.
"""

TOOLS = [
    {
        "name": "build_lom_options",
        "description": "Build three validated LOM options (economy, balanced, premium) from requirements.",
        "input_schema": {
            "type": "object",
            "properties": {
                "cores": {"type": "integer", "description": "Total cores required"},
                "ghz": {"type": "number", "description": "Minimum base frequency in GHz"},
                "memory_gb": {"type": "integer"},
                "raw_tb": {"type": "number", "description": "Raw drive capacity in TB"},
                "eth_gbps": {"type": "number"},
                "san_gbps": {"type": "number"},
                "vendor": {"type": "string", "enum": ["HPE", "Dell"]},
                "max_sockets": {"type": "integer", "enum": [1, 2]},
            },
            "required": ["cores", "ghz", "memory_gb", "raw_tb", "eth_gbps", "san_gbps", "vendor"],
        },
    }
]


def run_tool(catalog, name, args):
    if name == "build_lom_options":
        try:
            req = Requirements(**args)
            return json.dumps([l.to_dict() for l in build_all(catalog, req)])
        except Exception as e:  # return errors to the model, do not crash
            return json.dumps({"error": str(e)})
    return json.dumps({"error": f"unknown tool {name}"})


def chat_loop():
    client = anthropic.Anthropic()
    catalog = Catalog()
    messages = [{"role": "user", "content": "Hello"}]
    while True:
        resp = client.messages.create(
            model=MODEL, max_tokens=4000, system=SYSTEM_PROMPT,
            tools=TOOLS, messages=messages,
        )
        messages.append({"role": "assistant", "content": resp.content})
        if resp.stop_reason == "tool_use":
            results = []
            for block in resp.content:
                if block.type == "tool_use":
                    results.append({
                        "type": "tool_result", "tool_use_id": block.id,
                        "content": run_tool(catalog, block.name, block.input),
                    })
            messages.append({"role": "user", "content": results})
            continue
        print("\n" + "".join(b.text for b in resp.content if b.type == "text") + "\n")
        user = input("> ").strip()
        if user.lower() in {"exit", "quit"}:
            break
        messages.append({"role": "user", "content": user})
