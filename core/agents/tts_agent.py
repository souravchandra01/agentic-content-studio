"""
TTS agent — generates narration audio and word timings per scene
"""

import os
import asyncio
import edge_tts
from core.orchestration.schema import AgentState
from langgraph.config import get_config
from config.constants import OUTPUT_DIR, TTS_VOICE
from observability.logging import get_logger

logger = get_logger()


async def _generate_scene_audio(text: str, path: str):
    communicate = edge_tts.Communicate(text=text, voice=TTS_VOICE)

    word_timings = []

    with open(path, "wb") as f:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "SentenceBoundary":
                start = chunk["offset"] / 10_000_000
                end = (chunk["offset"] + chunk["duration"]) / 10_000_000
                word_timings.append({
                    "word": chunk["text"],
                    "start": start,
                    "end": end
                })

    duration = word_timings[-1]["end"] if word_timings else 0
    return duration, word_timings


def tts_agent(state: AgentState):
    config = get_config()
    thread_id = config['configurable']['thread_id']
    audio_dir = os.path.join(OUTPUT_DIR, thread_id, "audio")

    scenes = state["scenes"]
    os.makedirs(audio_dir, exist_ok=True)

    logger.info(f"TTS agent started for {len(scenes)} scenes")

    audio_paths = []
    scene_durations = []
    word_timings_per_scene = []
    errors = []

    for idx, scene in enumerate(scenes):
        text = scene.get("text")
        path = os.path.join(audio_dir, f"scene_{idx}.mp3")

        try:
            duration, word_timings = asyncio.run(_generate_scene_audio(text, path))

            audio_paths.append(path)
            scene_durations.append(duration)
            word_timings_per_scene.append(word_timings)

        except Exception as e:
            logger.error(f"TTS failed on scene {idx}: {e}")
            errors.append(f"TTS failed on scene {idx}: {str(e)}")
            audio_paths.append(None)
            scene_durations.append(0)
            word_timings_per_scene.append([])

    logger.info("TTS agent finished")

    return {
        'audio_paths': audio_paths,
        'scene_durations': scene_durations,
        'word_timings': word_timings_per_scene,
        'errors': errors
    }