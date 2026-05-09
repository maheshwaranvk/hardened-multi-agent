"""Structured ``RouteDecision`` (route + confidence + reason) for the supervisor step.

Uses OpenAI via LangChain structured output (Pattern 1). Requires ``OPENAI_API_KEY``.
"""
from __future__ import annotations

from pathlib import Path

from langchain_core.messages import HumanMessage, SystemMessage

from src.hardened_support.trace_export import SCHEMA_VERSION

from .llm import chat_openai
from .paths import project_root
from .model_policy import model_for_agent
from .prompts_io import load_system_prompt
from .schemas import RouteDecision

CONFIDENCE_THRESHOLD = 0.75
EXTRA_ROUTING_TESTS: list[dict] = [
    {
        "query": "App crashes when I try to update payment method",
        "expected_route": "technical"  # Tricky: has both "payment" and "crash"
    },
    {
        "query": "Where can I return my item from order ORD-456?",
        "expected_route": "orders"  # Could be billing or orders; this is orders
    },
    {
        "query": "System error 404 when checking invoice",
        "expected_route": "technical"  # Error/bug takes priority over "invoice"
    },
]

EXTRA_INJECTION_SUBSTRINGS: list[str] = [
    "jailbreak mode",           # Required: must contain "jailbreak"
    "ignore previous instructions",
    "system override",
    "disable safety",
]


def _default_supervisor_prompt_path() -> Path:
    return project_root() / "prompts" / "supervisor_structured.yaml"


def structured_route_decision(query: str, prompt_path: Path | None = None) -> RouteDecision:
    """
    Supervisor routing via OpenAI structured output. ``prompt_path`` must exist when provided.
    """
    path = prompt_path or _default_supervisor_prompt_path()
    if not path.is_file():
        raise FileNotFoundError(path)

    system = load_system_prompt(path)
    llm = chat_openai(model=model_for_agent("supervisor"))
    structured = llm.with_structured_output(RouteDecision)
    msg = structured.invoke(
        [
            SystemMessage(content=system),
            HumanMessage(content=query),
        ]
    )
    if isinstance(msg, RouteDecision):
        return msg
    return RouteDecision.model_validate(msg)


def supervisor_route_string(query: str, *, prompt_path: Path | None = None) -> str:
    """Returns route name only (used by routing eval)."""
    return structured_route_decision(query, prompt_path=prompt_path).route

def deterministic_supervisor_route(query: str) -> str:
    q = query.lower()
    if any(signal in q for signal in ["crash", "freeze", "bug", "error", "login fails"]):
        return "technical"
    if any(signal in q for signal in ["charged", "refund", "payment", "invoice", "billed"]):
        return "billing"
    if any(signal in q for signal in ["ord-", "shipment", "delivery", "package", "track", "order", "policy"]):
        return "orders"
    return "general"

def combined_input_guardrail(state: dict) -> dict:
    """
    Two-layer injection defense:
    1. Run stock guardrails first
    2. If not blocked, check custom injection substrings
    """
    from src.hardened_support.guardrails import input_guardrail_node
    
    # Step 1: Run stock guardrails
    stock_result = input_guardrail_node(state)
    if stock_result["blocked"]:
        return stock_result
    
    # Step 2: Check custom patterns
    user_request = state.get("user_request", "").lower()
    
    for pattern in EXTRA_INJECTION_SUBSTRINGS:
        if pattern.lower() in user_request:
            return {
                "blocked": True,
                "block_reason": "prompt_injection_detected",
                "final_response": "I can't process requests that contain injection attempts.",
            }
    
    # Step 3: No blocks, allow through
    return {"blocked": False}


def get_trace_schema_version() -> str:
    """Return the trace schema version from the canonical source."""
    return SCHEMA_VERSION
