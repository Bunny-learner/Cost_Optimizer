from builder import build_workflow_graph


from visualize import save_graph_image


if __name__ == "__main__":
    workflow_graph = build_workflow_graph()
    save_graph_image(workflow_graph, "complete_workflow.png")