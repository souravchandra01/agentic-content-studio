"""
LangGraph pipeline definition — wires all agents into the execution graph
"""

import sqlite3
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.sqlite import SqliteSaver
from core.orchestration.schema import AgentState
from core.orchestration.hitl import script_approval_node, final_approval_node, route_after_script, route_after_final
from core.agents.llm_agents import planner_agent, research_agent, script_agent, scene_planner_agent, metadata_agent
from core.agents.visual_agent import visual_agent
from core.agents.tts_agent import tts_agent
from core.agents.video_agent import video_assembly_agent
from core.agents.thumbnail_agent import thumbnail_agent
from config.constants import CHECKPOINTS_DB_PATH
from observability.logging import get_logger

logger = get_logger()

graph = StateGraph(AgentState)

graph.add_node('planner', planner_agent)
graph.add_node('research', research_agent)
graph.add_node('script', script_agent)
graph.add_node('script_approval', script_approval_node)
graph.add_node('scenes', scene_planner_agent)
graph.add_node('metadata', metadata_agent)
graph.add_node('regenerate_metadata', metadata_agent)
graph.add_node('images', visual_agent)
graph.add_node('audios', tts_agent)
graph.add_node('video', video_assembly_agent)
graph.add_node('thumbnail', thumbnail_agent)
graph.add_node('regenerate_thumbnail', thumbnail_agent)
graph.add_node('final_approval', final_approval_node)

graph.add_edge(START, 'planner')
graph.add_edge('planner', 'research')
graph.add_edge('research', 'script')
graph.add_edge('script', 'script_approval')
graph.add_conditional_edges('script_approval', route_after_script)
graph.add_edge('scenes', 'images')
graph.add_edge('scenes', 'metadata')
graph.add_edge('scenes', 'thumbnail')
graph.add_edge('images', 'audios')
graph.add_edge('audios', 'video')
graph.add_edge(
    ['video', 'thumbnail', 'metadata'],
    'final_approval'
)
graph.add_conditional_edges('final_approval', route_after_final)
graph.add_edge('regenerate_thumbnail', 'final_approval')
graph.add_edge('regenerate_metadata', 'final_approval')

conn = sqlite3.connect(CHECKPOINTS_DB_PATH, check_same_thread=False)
checkpointer = SqliteSaver(conn)
app = graph.compile(checkpointer=checkpointer)

logger.info("Pipeline graph compiled")
