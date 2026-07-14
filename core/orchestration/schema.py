"""
Shared LangGraph pipeline state
"""

from typing import TypedDict, Annotated, Literal
import operator

class AgentState(TypedDict):
    topic: str
    duration: int
    orientation: str
    plan: dict
    research_data: list
    script: str
    script_approved: str
    scenes: list[dict]
    images: list[str]
    audio_paths: list[str]
    scene_durations: list[float]
    word_timings: list[list[dict]]
    video_path: str  
    thumbnail_path: str
    final_approved: str
    title: str
    description: str
    tags: list[str]
    youtube_url: str
    uploaded: bool
    errors: Annotated[list, operator.add]
    cost_log: Annotated[list, operator.add]       