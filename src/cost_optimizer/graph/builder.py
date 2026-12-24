"""LangGraph workflow builder for the Cloud Cost Optimizer."""

from typing import Literal

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from cost_optimizer.graph.nodes.analysis import analyze_costs_node
from cost_optimizer.graph.nodes.billing import generate_billing_node
from cost_optimizer.graph.nodes.profile import extract_profile_node, follow_up_node
from cost_optimizer.graph.nodes.recommend import (
    calculate_savings_node,
    generate_recommendations_node,
    generate_report_node,
)
from cost_optimizer.graph.state import CostOptimizerState

MAX_FOLLOW_UP_ROUNDS = 3


def _route_after_profile_full(
    state: CostOptimizerState,
) -> Literal["follow_up", "generate_billing", "__end__"]:
    """Route after profile extraction in the full workflow."""

    status = state.get("status")
    if status == "needs_information":
        if state.get("follow_up_count", 0) >= MAX_FOLLOW_UP_ROUNDS:
            return END
        return "follow_up"
    if status == "profile_complete":
        return "generate_billing"
    return END


def _route_after_profile_only(
    state: CostOptimizerState,
) -> Literal["follow_up", "__end__"]:
    """Route after profile extraction in the standalone profile workflow."""

    status = state.get("status")
    if status == "needs_information":
        if state.get("follow_up_count", 0) >= MAX_FOLLOW_UP_ROUNDS:
            return END
        return "follow_up"
    return END


def build_profile_graph(checkpointer: BaseCheckpointSaver | None = None):
    """Build and compile the profile extraction and follow-up subgraph."""

    graph = StateGraph(CostOptimizerState)
    graph.add_node("extract_profile", extract_profile_node)
    graph.add_node("follow_up", follow_up_node)

    graph.add_edge(START, "extract_profile")
    graph.add_conditional_edges(
        "extract_profile",
        _route_after_profile_only,
        {
            "follow_up": "follow_up",
            END: END,
        },
    )
    graph.add_edge("follow_up", "extract_profile")

    saver = checkpointer if checkpointer is not None else MemorySaver()
    return graph.compile(checkpointer=saver)


def build_analysis_graph(checkpointer: BaseCheckpointSaver | None = None):
    """Build and compile the post-profile cost analysis & optimization workflow."""

    graph = StateGraph(CostOptimizerState)
    graph.add_node("generate_billing", generate_billing_node)
    graph.add_node("analyze_costs", analyze_costs_node)
    graph.add_node("generate_recommendations", generate_recommendations_node)
    graph.add_node("calculate_savings", calculate_savings_node)
    graph.add_node("generate_report", generate_report_node)

    graph.add_edge(START, "generate_billing")
    graph.add_edge("generate_billing", "analyze_costs")
    graph.add_edge("analyze_costs", "generate_recommendations")
    graph.add_edge("generate_recommendations", "calculate_savings")
    graph.add_edge("calculate_savings", "generate_report")
    graph.add_edge("generate_report", END)

    saver = checkpointer if checkpointer is not None else MemorySaver()
    return graph.compile(checkpointer=saver)


def build_workflow_graph(checkpointer: BaseCheckpointSaver | None = None):
    """Build and compile the complete end-to-end Cloud Cost Optimizer workflow."""

    graph = StateGraph(CostOptimizerState)
    graph.add_node("extract_profile", extract_profile_node)
    graph.add_node("follow_up", follow_up_node)
    graph.add_node("generate_billing", generate_billing_node)
    graph.add_node("analyze_costs", analyze_costs_node)
    graph.add_node("generate_recommendations", generate_recommendations_node)
    graph.add_node("calculate_savings", calculate_savings_node)
    graph.add_node("generate_report", generate_report_node)

    graph.add_edge(START, "extract_profile")
    graph.add_conditional_edges(
        "extract_profile",
        _route_after_profile_full,
        {
            "follow_up": "follow_up",
            "generate_billing": "generate_billing",
            END: END,
        },
    )
    graph.add_edge("follow_up", "extract_profile")
    graph.add_edge("generate_billing", "analyze_costs")
    graph.add_edge("analyze_costs", "generate_recommendations")
    graph.add_edge("generate_recommendations", "calculate_savings")
    graph.add_edge("calculate_savings", "generate_report")
    graph.add_edge("generate_report", END)

    saver = checkpointer if checkpointer is not None else MemorySaver()
    return graph.compile(checkpointer=saver)
