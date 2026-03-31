"""
visualise.py — Render the dev-agent graph as a diagram.

TERMINAL (saves a PNG file):
  uv run python visualise.py

JUPYTER / NOTEBOOK:
  from visualise import show_graph
  show_graph()          # displays inline
  show_graph("my.png")  # also saves to file

The diagram shows every node and edge including the conditional
retry loops, which is the most useful thing to see before running.
"""

from graph.graph import build_graph


def show_graph(output_path: str = "graph_diagram.png") -> None:
    """
    Render the compiled graph to a PNG and display it.

    In a Jupyter notebook this renders inline.
    In a terminal it saves the file and prints the path.
    """
    app = build_graph()

    # draw_mermaid_png() uses the Mermaid diagram spec built into LangGraph
    png_bytes = app.get_graph().draw_mermaid_png()

    with open(output_path, "wb") as f:
        f.write(png_bytes)

    # Try to display inline (works in Jupyter, VS Code notebooks, etc.)
    try:
        from IPython.display import Image, display
        display(Image(png_bytes))
        print(f"   Diagram also saved to: {output_path}")
    except ImportError:
        # Plain terminal — just print the path
        print(f"\n✅ Graph diagram saved to: {output_path}")
        print("   Open it in any image viewer or drag into your browser.\n")
        _try_open(output_path)


def _try_open(path: str) -> None:
    """Best-effort open the image with the OS default viewer."""
    import subprocess, sys
    try:
        if sys.platform == "darwin":
            subprocess.run(["open", path], check=False)
        elif sys.platform == "linux":
            subprocess.run(["xdg-open", path], check=False)
        # Windows: leave it — the user can double-click the file
    except Exception:
        pass


if __name__ == "__main__":
    show_graph()
