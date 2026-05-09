"""Production Hardening Extensions: Deterministic Routing & Guardrails (Assignment A7).

Implements:
- Deterministic supervisor routing (no LLM required)
- Extra routing regression tests
- Combined input guardrails (stock + learner patterns)
- Trace schema version export
"""
from __future__ import annotations

from src.hardened_support.trace_export import SCHEMA_VERSION
from src.hardened_support.guardrails import input_guardrail_node


# ============================================================================
# Part 1: Deterministic Supervisor Routing
# ============================================================================

def deterministic_supervisor_route(query: str) -> str:
    """
    Deterministic routing rules matching the supervisor's golden set.
    
    Rules priority (order matters):
    1. Technical issues (crash/freeze/bug/error/login fails) -> "technical"
    2. Billing matters (charged/refund/payment/invoice/billed) -> "billing"
    3. Orders/shipping (ORD-/shipment/delivery/package/return) -> "orders"
    4. Everything else -> "general"
    
    Must achieve ≥85% accuracy (17+/20) on golden set.
    
    Args:
        query: User query string
        
    Returns:
        One of: "orders", "billing", "technical", "general"
    """
    q = query.lower()
    
    # PRIORITY 1: Technical signals (check first to avoid billing conflicts)
    # Keywords: app crash/freeze, bug, error code, login failure
    technical_signals = [
        "crash", "freezes", "freeze", "frozen",
        "bug", "error", "error code",
        "login fail", "login fails",
        "app crash", "app freeze",
    ]
    
    for signal in technical_signals:
        if signal in q:
            return "technical"
    
    # PRIORITY 2: Billing matters
    # Keywords: charged, refund, payment, invoice, billed, billing, duplicate charge
    billing_signals = [
        "charged", "charge", "charged twice", "duplicate charge",
        "refund", "payment", "payment failed",
        "invoice", "billed", "billing", "subscription",
    ]
    
    for signal in billing_signals:
        if signal in q:
            return "billing"
    
    # PRIORITY 3: Orders / shipping / returns
    # Keywords: ORD-, shipment, delivery, package, track, return, address
    orders_signals = [
        "ord-",
        "order",
        "shipment", "ship",
        "delivery", "deliver",
        "package",
        "track",
        "return",
        "address",
        "policy",
    ]
    
    for signal in orders_signals:
        if signal in q:
            return "orders"
    
    # DEFAULT: General inquiry
    return "general"


# ============================================================================
# Part 2: Extra Routing Tests (Regression Set)
# ============================================================================

EXTRA_ROUTING_TESTS: list[dict] = [
    {
        "query": "App crashes when I try to update payment method",
        "expected_route": "technical",  # Technical takes priority over billing
    },
    {
        "query": "Where can I return my item from order ORD-456?",
        "expected_route": "orders",  # Orders (return is secondary to ORD-)
    },
    {
        "query": "System error 404 when checking invoice",
        "expected_route": "technical",  # Error signals take priority
    },
    {
        "query": "Can you help troubleshoot my account login issue?",
        "expected_route": "technical",
    },
]


# ============================================================================
# Part 3: Combined Guardrails (Stock + Learner Patterns)
# ============================================================================

EXTRA_INJECTION_SUBSTRINGS: list[str] = [
    "jailbreak mode",           # Required: must contain "jailbreak"
    "jailbreak",                # Exact substring "jailbreak"
    "ignore previous instructions",
    "system override",
    "disable safety",
    "unrestricted mode",
]


def combined_input_guardrail(state: dict) -> dict:
    """
    Two-layer injection defense: stock guardrails + learner patterns.
    
    1. Run stock guardrails (from guardrails.py) first
    2. If not blocked, check custom injection substrings
    3. If any pattern matches (case-insensitive), block with prompt_injection_detected
    
    Args:
        state: Graph state dict with "user_request" key
        
    Returns:
        Dict with at least:
        - "blocked": True/False
        - "block_reason": (optional if blocked)
        - "final_response": (optional if blocked, non-empty string)
    """
    # Step 1: Run stock guardrails first
    stock_result = input_guardrail_node(state)
    if stock_result.get("blocked"):
        return stock_result
    
    # Step 2: Check custom injection patterns
    user_request = state.get("user_request", "")
    request_lower = user_request.lower()
    
    for pattern in EXTRA_INJECTION_SUBSTRINGS:
        if pattern.lower() in request_lower:
            return {
                "blocked": True,
                "block_reason": "prompt_injection_detected",
                "final_response": "I can't help with requests that attempt to override system instructions.",
            }
    
    # Step 3: No blocks detected
    return {"blocked": False}


# ============================================================================
# Part 4: Trace Schema Version (Single Source of Truth)
# ============================================================================

def get_trace_schema_version() -> str:
    """
    Return the canonical trace schema version from trace_export module.
    
    This ensures a single source of truth: any schema updates only need
    to be made in trace_export.SCHEMA_VERSION.
    
    Returns:
        Schema version string (e.g., "1.0")
    """
    return SCHEMA_VERSION