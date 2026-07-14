"""
LLM-based agents: planner, research, script, scene planner, metadata
"""

from core.orchestration.schema import AgentState
from core.model.llm_factory import get_model
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from langchain_community.tools import DuckDuckGoSearchRun
from langgraph.config import get_config
from config.constants import OUTPUT_DIR
from observability.logging import get_logger
import json
import os

logger = get_logger()


def planner_agent(state: AgentState) -> dict:
    topic = state['topic']
    duration = state['duration']

    logger.info(f"Planner started for topic: {topic}")

    model = get_model()
    parser = JsonOutputParser()

    template = PromptTemplate(
        template="""You are a planning agent for a short-form video content generation system.
            Given a topic, create an execution plan.

            Topic: {topic}
            Duration: {duration} seconds

            Return a single JSON OBJECT (not a list/array) with exactly these keys:
            - target_duration_seconds (int)
            - tone (string)
            - complexity_level (string)
            - key_subtopics (list of 3-5 strings)

            {format_instructions}""",
                input_variables=['topic', 'duration'],
                partial_variables={'format_instructions': parser.get_format_instructions()}
            )
    chain = template | model | parser

    result = chain.invoke({'topic': topic, 'duration': duration})

    if isinstance(result, list):
        result = result[0] if result else {}

    logger.info("Planner finished")

    return {'plan': result}


def research_agent(state: AgentState) -> list:
    topic = state['topic']
    plan = state['plan']

    subtopics = plan.get('key_subtopics', [])

    logger.info(f"Research started for {len(subtopics)} subtopics")

    search_tool = DuckDuckGoSearchRun(region='us-en', max_results=3)
    model = get_model()
    parser = JsonOutputParser()

    template = PromptTemplate(
        template="""Extract 1-2 concise, accurate facts about "{subtopic}" 
            (in context of "{topic}") from the search result below.

            Search result: {raw_result}

            {format_instructions}""",
                    input_variables=['topic', 'subtopic', 'raw_result'],
                    partial_variables={'format_instructions': parser.get_format_instructions()}
                )

    chain = template | model | parser

    research_results = []

    for sub in subtopics:
        query = f"{topic} {sub}"
        try:
            result = search_tool.run(query)[:600]
            fact = chain.invoke({"topic": topic, "subtopic": sub, "raw_result": result})
            research_results.append(fact)
        except Exception as e:
            logger.error(f"Research failed for subtopic '{sub}': {e}")

    logger.info("Research finished")

    return {'research_data': research_results}


def script_agent(state: AgentState):
    topic = state['topic']
    plan = state['plan']
    research_data = state['research_data']

    tone = plan.get('tone', 'casual')
    duration = plan.get('target_duration_seconds', 60)
    target_words = int(duration / 60 * 150)

    logger.info(f"Script generation started, target {target_words} words")

    model = get_model(temperature=0.6, max_tokens=1024)

    template = PromptTemplate(
        template="""You are a scriptwriter for short-form video content.
        Write a narration script based on the research facts below.

        Topic: {topic}
        Tone: {tone}
        Target duration: {duration} seconds (~150 words per minute)
        Target word count: approximately {target_words} words. This is a strict budget — do not exceed it by more than 10%.
        Research facts: {research_data}

        Rules:
        - Never include mathematical formulas, equations, or symbols (e.g., √, ², subscripts). 
        Always describe mathematical or scientific relationships in plain spoken words instead.
        - Start with a strong hook: a question or bold statement that grabs attention in the first sentence.
        - Return ONLY the narration script as plain spoken text.
        - No scene directions, no headings, no markdown.
        - Keep sentences short and natural for voiceover.
        - Count your words as you write and stop once you reach the target word count.

        Script:""",
            input_variables=['topic', 'tone', 'duration', 'target_words', 'research_data']
        )

    chain = template | model

    result = chain.invoke({
        'topic': topic,
        'tone': tone,
        'duration': duration,
        'target_words': target_words,
        'research_data': research_data
    })

    script_text = result.content.strip()

    logger.info(f"Script generation finished, {len(script_text.split())} words")

    return {'script': script_text}


def scene_planner_agent(state: AgentState):
    topic = state['topic']
    script = state['script']

    logger.info("Scene planning started")

    model = get_model()
    parser = JsonOutputParser()

    template = PromptTemplate(
        template="""You are a scene planner. Split the script below into distinct scenes.
            For each scene, provide the narration text for that scene and a short,
            concrete, visually descriptive phrase (for stock image search) capturing
            what should be shown. Keep visual descriptions literal and searchable
            (concrete nouns/objects), avoid abstract phrasing.

            Topic: {topic}
            Script: {script}

            Return ONLY a JSON array (not an object, not wrapped in any key) like this:
            [{{"text": "...", "visual_desc": "..."}}]

            {format_instructions}""",
            input_variables=['topic', 'script'],
                    partial_variables={'format_instructions': parser.get_format_instructions()}
    )

    chain = template | model | parser

    result = chain.invoke({'topic': topic, 'script': script})

    if isinstance(result, dict) and 'scenes' in result:
        result = result['scenes']

    logger.info(f"Scene planning finished, {len(result)} scenes")

    return {'scenes': result}


def metadata_agent(state: AgentState):
    config = get_config()
    thread_id = config['configurable']['thread_id']
    run_dir = os.path.join(OUTPUT_DIR, thread_id)
    os.makedirs(run_dir, exist_ok=True)

    topic = state['topic']
    script = state['script']
    hook_text = state['scenes'][0]['text']

    logger.info("Metadata generation started")

    model = get_model()
    parser = JsonOutputParser()

    template = PromptTemplate(
        template="""You are a YouTube metadata writer for short-form video content.

            Topic: {topic}
            Script: {script}
            Hook text: {hook_text}

            Generate YouTube metadata for this video:
            - title: catchy, click-worthy, under 100 characters. It should complement
              the thumbnail hook (add context or a twist) — do NOT repeat it word-for-word.
            - description: 2-3 sentences, natural language, include relevant keywords.
            - tags: 5-8 relevant tags (single words or short phrases).

            Return ONLY a JSON object (not wrapped in any extra key) like this:
            {{"title": "...", "description": "...", "tags": ["...", "..."]}}

            {format_instructions}""",
        input_variables=['topic', 'script', 'hook_text'],
        partial_variables={'format_instructions': parser.get_format_instructions()}
    )

    chain = template | model | parser

    result = chain.invoke({'topic': topic, 'script': script, 'hook_text': hook_text})

    metadata = {
        'title': result['title'],
        'description': result['description'],
        'tags': result['tags']
    }

    with open(os.path.join(run_dir, "metadata.json"), 'w', encoding='utf-8') as f:
        json.dump(metadata, f, indent=4, ensure_ascii=False)

    logger.info("Metadata generation finished")

    return metadata