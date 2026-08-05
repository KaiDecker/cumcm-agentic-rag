"""Stable stage graph for the evidence-grounded Agentic RAG query flow."""

from __future__ import annotations

from enum import StrEnum


class AgentGraphNode(StrEnum):
    """Ordered application stages executed by the PR24 query service."""

    PLAN = "plan"
    RETRIEVE = "retrieve"
    SYNTHESIZE = "synthesize"
    VERIFY = "verify"
    FINALIZE = "finalize"


AGENT_QUERY_GRAPH: tuple[AgentGraphNode, ...] = (
    AgentGraphNode.PLAN,
    AgentGraphNode.RETRIEVE,
    AgentGraphNode.SYNTHESIZE,
    AgentGraphNode.VERIFY,
    AgentGraphNode.FINALIZE,
)


def agent_query_graph() -> tuple[AgentGraphNode, ...]:
    """Return the immutable stage order used for documentation and inspection."""

    return AGENT_QUERY_GRAPH
