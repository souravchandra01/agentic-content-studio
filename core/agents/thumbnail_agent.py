"""
Thumbnail agent — generates a YouTube thumbnail with background, character, and title
"""

import os
import random
import textwrap
import requests
from PIL import Image, ImageDraw, ImageFont
from pydantic import BaseModel
from typing import Literal
from langchain_core.prompts import PromptTemplate
from langgraph.config import get_config
from core.orchestration.schema import AgentState
from core.model.llm_factory import get_model
from config.constants import OUTPUT_DIR, THUMBNAIL_FONT_PATH, CHARACTERS_DIR
from observability.logging import get_logger

logger = get_logger()


class ThumbnailTitleResponse(BaseModel):
    thumbnail_title: str
    character_expression: Literal[
        "thinking",
        "pondering",
        "explaining",
        "excited",
        "surprised",
        "happy_thumbsup",
        "warning",
        "worried",
        "sad",
        "frustration",
        "angry",
        "waving",
    ]


def _generate_condensed_title(hook_text):
    model = get_model(temperature=0.7, max_tokens=500).with_structured_output(ThumbnailTitleResponse)

    template = PromptTemplate(
        template="""
        Convert this video hook into:

        - A short, punchy YouTube thumbnail title.
        - The most suitable character expression.

        Rules:
        - Thumbnail title: 3 to 6 words
        - ALL CAPS
        - No punctuation except ? or !
        - Character expression must be one of the allowed values.

        Video hook:
        {hook_text}
        """,
            input_variables=["hook_text"],
        )
    chain = template | model
    result = chain.invoke({'hook_text': hook_text})
    title = result.thumbnail_title
    expression = result.character_expression

    return title, expression


def _generate_image_prompt(hook_text):
    model = get_model(temperature=0.7, max_tokens=500)

    template = PromptTemplate(
        template="""Create a short, vivid image generation prompt for a YouTube thumbnail background.
        Rules:
        - Describe a single striking visual scene related to the topic
        - Use concrete, dramatic, cinematic descriptive language
        - No text, no words, no letters in the image
        - Keep it under 25 words

        Video hook: "{hook_text}"

        Image prompt:""",
        input_variables=['hook_text']
    )

    chain = template | model
    result = chain.invoke({'hook_text': hook_text})
    return result.content.strip().strip('"')


def _generate_background_image(prompt, temp_path):
    seed = random.randint(0, 999999)
    url = f"https://image.pollinations.ai/prompt/{prompt.replace(' ', '%20')}"
    params = {"width": 1024, "height": 1024, "model": "flux", "seed": seed}

    response = requests.get(url, params=params, timeout=60)
    with open(temp_path, "wb") as f:
        f.write(response.content)
    return temp_path


def _crop_to_canvas(image_path, orientation):
    img = Image.open(image_path)
    w, h = img.size

    if orientation == "landscape":
        CANVAS_W, CANVAS_H = 1280, 720
    else:
        CANVAS_W, CANVAS_H = 720, 1280

    target_ratio = CANVAS_W / CANVAS_H
    current_ratio = w / h

    if current_ratio > target_ratio:
        new_w = int(h * target_ratio)
        left = (w - new_w) // 2
        img = img.crop((left, 0, left + new_w, h))
    else:
        new_h = int(w / target_ratio)
        top = (h - new_h) // 2
        img = img.crop((0, top, w, top + new_h))

    return img.resize((CANVAS_W, CANVAS_H))


def _add_character(img, orientation, expression):
    char_img = Image.open(os.path.join(CHARACTERS_DIR, f"{expression}.png")).convert("RGBA")

    if orientation == "landscape":
        CANVAS_W, CANVAS_H = 1280, 720
    else:
        CANVAS_W, CANVAS_H = 720, 1280

    if CANVAS_H > CANVAS_W:
        # Portrait — character at bottom, centered
        char_height = int(CANVAS_H * 0.55)
        ratio = char_height / char_img.height
        char_width = int(char_img.width * ratio)
        char_img = char_img.resize((char_width, char_height))

        x = (CANVAS_W - char_width) // 2
        y = CANVAS_H - char_height
    else:
        # Landscape — character on left
        char_height = int(CANVAS_H * 0.95)
        ratio = char_height / char_img.height
        char_width = int(char_img.width * ratio)
        char_img = char_img.resize((char_width, char_height))

        x = 0
        y = CANVAS_H - char_height

    img.paste(char_img, (x, y), char_img)
    return img


def _overlay_title(img, title, orientation):
    draw = ImageDraw.Draw(img)
    if orientation == "landscape":
        CANVAS_W, CANVAS_H = 1280, 720
    else:
        CANVAS_W, CANVAS_H = 720, 1280

    font_size = 90
    font = ImageFont.truetype(THUMBNAIL_FONT_PATH, font_size)

    wrap_width = 12 if CANVAS_H > CANVAS_W else 14
    lines = textwrap.wrap(title, width=wrap_width)
    wrapped_title = "\n".join(lines)

    bbox = draw.multiline_textbbox((0, 0), wrapped_title, font=font, align="center")
    text_w, text_h = bbox[2] - bbox[0], bbox[3] - bbox[1]
    text_area_x_start = int(CANVAS_W * 0.5)
    max_width = (CANVAS_W - text_area_x_start - 60) if CANVAS_H <= CANVAS_W else (CANVAS_W - 80)

    character_top = CANVAS_H * 0.45
    max_height = (character_top - 150 - 30) if CANVAS_H > CANVAS_W else CANVAS_H

    while (text_w > max_width or text_h > max_height) and font_size > 30:
        font_size -= 5
        font = ImageFont.truetype(THUMBNAIL_FONT_PATH, font_size)
        bbox = draw.multiline_textbbox((0, 0), wrapped_title, font=font, align="center")
        text_w, text_h = bbox[2] - bbox[0], bbox[3] - bbox[1]

    if CANVAS_H > CANVAS_W:
        x = (CANVAS_W - text_w) / 2 - bbox[0]
        y = 150 - bbox[1]
        align = "center"
    else:
        x = text_area_x_start - bbox[0]
        y = (CANVAS_H - text_h) / 2 - bbox[1]
        align = "left"

    for dx in range(-6, 7, 3):
        for dy in range(-6, 7, 3):
            draw.multiline_text((x + dx, y + dy), wrapped_title, font=font, align=align, fill="black")
    draw.multiline_text((x, y), wrapped_title, font=font, align=align, fill="yellow")

    return img


def thumbnail_agent(state: AgentState) -> dict:
    config = get_config()
    thread_id = config['configurable']['thread_id']
    run_dir = os.path.join(OUTPUT_DIR, thread_id)

    scenes = state['scenes']
    orientation = state['orientation']
    hook_text = scenes[0]['text'] if scenes else state['topic']

    os.makedirs(run_dir, exist_ok=True)
    errors = []
    thumbnail_path = None

    logger.info("Thumbnail agent started")

    try:
        title, expression = _generate_condensed_title(hook_text)
        image_prompt = _generate_image_prompt(hook_text)

        temp_path = os.path.join(run_dir, "temp_bg.png")
        _generate_background_image(image_prompt, temp_path)

        img = _crop_to_canvas(temp_path, orientation)
        img = _add_character(img, orientation, expression)
        img = _overlay_title(img, title, orientation)

        thumbnail_path = os.path.join(run_dir, "thumbnail.png")
        img.save(thumbnail_path)

        logger.info("Thumbnail agent finished")

    except Exception as e:
        logger.error(f"Thumbnail agent failed: {e}")
        errors.append(f"Thumbnail agent failed: {str(e)}")

    return {'thumbnail_path': thumbnail_path, 'errors': errors}