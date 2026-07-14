"""
Human-in-the-loop approval nodes
"""

from langgraph.types import interrupt
from core.orchestration.schema import AgentState
from langgraph.graph import END


def script_approval_node(state: AgentState) -> dict:
    decision = interrupt({"step": "script_approval", "script": state['script']})
    return {"script_approved": decision}

def route_after_script(state: AgentState):
    decision = state.get('script_approved', '').strip().lower()
    if decision == "approved":
        return 'scenes'
    elif decision == "regenerate":
        return 'script'
    else:
        return END

def final_approval_node(state: AgentState) -> dict:
    decision = interrupt({
        "step": "final_approval",
        "video_path": state.get('video_path'),
        "thumbnail_path": state.get('thumbnail_path'),
        "title": state.get('title'),
        "description": state.get('description'),
        "tags": state.get('tags')
    })
    return {"final_approved": decision}

def route_after_final(state: AgentState):
    decision = state.get('final_approved', '').strip().lower()
    if decision == "approved":
        return END
    elif decision == "regenerate":
        return 'scenes'
    elif decision == "regenerate_thumbnail":
        return 'regenerate_thumbnail'
    elif decision == "regenerate_metadata":
        return 'regenerate_metadata'
    else:
        return END
