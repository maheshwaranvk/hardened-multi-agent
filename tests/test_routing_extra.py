import pytest
from src.hardened_support.routing_logic import (
    deterministic_supervisor_route,
    EXTRA_ROUTING_TESTS,
)


@pytest.mark.parametrize("test_case", EXTRA_ROUTING_TESTS)
def test_extra_routing(test_case):
    """Optional: validate your router against your own test cases."""
    result = deterministic_supervisor_route(test_case["query"])
    assert result == test_case["expected_route"], (
        f"Query: {test_case['query']}\n"
        f"Expected: {test_case['expected_route']}, Got: {result}"
    )