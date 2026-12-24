from pathlib import Path

from langgraph.graph.state import CompiledStateGraph


def save_graph_image(graph: CompiledStateGraph, filename: str) -> None:
    """Save a compiled LangGraph workflow as a PNG image."""

    output_dir = Path("graphs")
    output_dir.mkdir(parents=True, exist_ok=True)

    image_bytes = graph.get_graph().draw_mermaid_png()

    output_path = output_dir / filename
    output_path.write_bytes(image_bytes)

    print(f"Graph saved to: {output_path}")