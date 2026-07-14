"""
Visual agent — fetches stock images per scene from Pexels
"""

import os
import requests
from core.orchestration.schema import AgentState
from langgraph.config import get_config
from config.constants import OUTPUT_DIR, PEXELS_API_KEY, PEXELS_URL
from observability.logging import get_logger

logger = get_logger()


def visual_agent(state: AgentState):
    config = get_config()
    thread_id = config['configurable']['thread_id']
    image_dir = os.path.join(OUTPUT_DIR, thread_id, "images")

    scenes = state['scenes']
    orientation = state['orientation']

    os.makedirs(image_dir, exist_ok=True)

    logger.info(f"Visual agent started for {len(scenes)} scenes")

    headers = {"Authorization": PEXELS_API_KEY}
    images = []
    errors = []

    for idx, scene in enumerate(scenes):
        query = scene.get('visual_desc', '')
        scene_images = []

        try:
            response = requests.get(
                PEXELS_URL,
                headers=headers,
                params={"query": query, "per_page": 3, "orientation": orientation},
                timeout=10
            )

            response.raise_for_status()
            data = response.json()

            photos = data.get('photos', [])
            for i in range(min(2, len(photos))):  # take up to 2 results
                image_url = photos[i]['src']['large']
                image_data = requests.get(image_url, timeout=10).content
                image_path = os.path.join(image_dir, f"scene_{idx}_{i}.jpg")
                with open(image_path, 'wb') as f:
                    f.write(image_data)
                scene_images.append(image_path)

            if not scene_images:
                logger.warning(f"No images found for scene {idx}: '{query}'")
                errors.append(f"No images found for scene {idx}: '{query}'")

        except Exception as e:
            logger.error(f"Visual agent failed on scene {idx}: {e}")
            errors.append(f"Visual agent failed on scene {idx}: {str(e)}")

        while len(scene_images) < 2:
            scene_images.append(scene_images[0] if scene_images else None)

        images.append(scene_images)

    logger.info("Visual agent finished")

    return {'images': images, 'errors': errors}