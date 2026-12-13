"""
FastAPI dependency injectors.

Usage in a router:
    graph = Depends(get_graph)
"""
from fastapi import Request
from langgraph.graph.state import CompiledStateGraph


def get_graph(request: Request) -> CompiledStateGraph:
    """Return the compiled LangGraph instance stored on app.state."""
    return request.app.state.graph
