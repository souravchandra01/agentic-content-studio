"""
Video assembly agent — combines images, audio, and captions into the final video
"""

import os
import textwrap
from moviepy import ImageClip, AudioFileClip, TextClip, CompositeVideoClip, concatenate_videoclips
from moviepy.video.fx import CrossFadeIn, CrossFadeOut
from proglog import ProgressBarLogger
from core.orchestration.schema import AgentState
from langgraph.config import get_stream_writer, get_config
from config.constants import (
    OUTPUT_DIR, CAPTION_FONT_PATH, WATERMARK_FONT_PATH, WATERMARK_TEXT,
    VIDEO_FPS, VIDEO_CODEC, AUDIO_CODEC, VIDEO_PRESET, VIDEO_THREADS
)
from observability.logging import get_logger

logger = get_logger()


class WriterProgressLogger(ProgressBarLogger):
    def __init__(self, writer):
        super().__init__()
        self.writer = writer

    def bars_callback(self, bar, attr, value, old_value=None):
        if bar == "frame_index":
            total = self.bars[bar].get('total')
            if total:
                pct = int((value / total) * 100)
                self.writer({"video_progress": {"phase": "rendering", "current": pct}})


def _sanitize_text(text):
    return (
        text.replace("—", "-")
            .replace("’", "'")
            .replace("‘", "'")
            .replace("“", '"')
            .replace("”", '"')
    )


def _build_captions_for_scene(word_timings, video_width, orientation):
    caption_clips = []

    if orientation == "landscape":
        VIDEO_SIZE = (1920, 1080)
    else:
        VIDEO_SIZE = (1080, 1920)

    for w in word_timings:
        text = _sanitize_text(w["word"])
        chunks = textwrap.wrap(text, width=31, break_long_words=False)

        if not chunks:
            continue

        total_duration = w["end"] - w["start"]
        chunk_duration = total_duration / len(chunks)

        for i, chunk_text in enumerate(chunks):
            chunk_start = w["start"] + i * chunk_duration

            text_clip = (
                TextClip(
                    text=chunk_text,
                    font_size=60,
                    color="white",
                    font=CAPTION_FONT_PATH,
                    stroke_color="black",
                    stroke_width=2,
                    method="label",
                    margin=(20, 20),
                )
                .with_start(chunk_start)
                .with_duration(chunk_duration)
            )

            if VIDEO_SIZE[0] > VIDEO_SIZE[1]:
                margin_bottom = 150
            else:
                margin_bottom = 400

            y_pos = VIDEO_SIZE[1] - text_clip.h - margin_bottom
            text_clip = text_clip.with_position(("center", y_pos))
            caption_clips.append(text_clip)

    return caption_clips


def _fit_to_frame(clip, target_size):
    target_w, target_h = target_size
    clip_ratio = clip.w / clip.h
    target_ratio = target_w / target_h

    if clip_ratio > target_ratio:
        # image is wider than target — resize by height, crop sides
        clip = clip.resized(height=target_h)
        clip = clip.cropped(x_center=clip.w / 2, width=target_w)
    else:
        # image is taller than target — resize by width, crop top/bottom
        clip = clip.resized(width=target_w)
        clip = clip.cropped(y_center=clip.h / 2, height=target_h)

    return clip


def _add_watermark(duration, position=20):
    watermark_clip = TextClip(
        text=WATERMARK_TEXT,
        font_size=35,
        color="white",
        font=WATERMARK_FONT_PATH,
        method="label",
        margin=(10, 10)
    ).with_opacity(0.5).with_position((position, position)).with_duration(duration)
    return watermark_clip


def _build_scene_clip(image_paths, audio_path, duration, word_timings, orientation):
    audio_clip = AudioFileClip(audio_path)

    if orientation == "landscape":
        VIDEO_SIZE = (1920, 1080)
    else:
        VIDEO_SIZE = (1080, 1920)

    caption_clips = _build_captions_for_scene(word_timings, VIDEO_SIZE[0], orientation)
    watermark_margin = 30 if VIDEO_SIZE[1] > VIDEO_SIZE[0] else 20

    THRESHOLD = 5
    if duration < THRESHOLD:
        clip = ImageClip(image_paths[0]).with_duration(duration)
        clip = _fit_to_frame(clip, VIDEO_SIZE)
        clip = clip.resized(lambda t: 1 + 0.03 * (t / duration))
        watermark = _add_watermark(duration, position=watermark_margin)

        scene = CompositeVideoClip([clip, watermark, *caption_clips], size=VIDEO_SIZE)
    else:
        half_duration = duration / 2

        img1_path, img2_path = image_paths[0], image_paths[1]

        clip1 = ImageClip(img1_path).with_duration(half_duration)
        clip1 = _fit_to_frame(clip1, VIDEO_SIZE)
        clip1 = clip1.resized(lambda t: 1 + 0.03 * (t / half_duration))
        clip1 = clip1.with_effects([CrossFadeOut(0.7)])

        clip2 = ImageClip(img2_path if img2_path else img1_path).with_duration(half_duration + 0.7)
        clip2 = _fit_to_frame(clip2, VIDEO_SIZE)
        clip2 = clip2.resized(lambda t: 1.03 - 0.03 * (t / (half_duration + 0.7)))
        clip2 = clip2.with_start(half_duration - 0.7)
        clip2 = clip2.with_effects([CrossFadeIn(0.7)])

        watermark = _add_watermark(duration, position=watermark_margin)
        scene = CompositeVideoClip([clip1, clip2, watermark, *caption_clips], size=VIDEO_SIZE)

    scene = scene.with_audio(audio_clip)
    scene = scene.with_duration(duration)
    return scene


def video_assembly_agent(state: AgentState) -> dict:
    config = get_config()
    thread_id = config['configurable']['thread_id']
    run_dir = os.path.join(OUTPUT_DIR, thread_id)

    writer = get_stream_writer()
    scenes = state['scenes']
    orientation = state['orientation']
    images = state['images']
    audio_paths = state['audio_paths']
    scene_durations = state['scene_durations']
    word_timings = state['word_timings']

    os.makedirs(run_dir, exist_ok=True)

    logger.info(f"Video assembly started for {len(scenes)} scenes")

    clips = []
    errors = []
    total = len(scenes)

    for idx in range(total):
        try:
            if images[idx] is None or None in images[idx] or audio_paths[idx] is None or scene_durations[idx] <= 0:
                logger.warning(f"Skipping scene {idx}: missing image/audio or zero duration")
                errors.append(f"Skipping scene {idx}: missing image/audio or zero duration")
                writer({"video_progress": {"phase": "scenes", "current": idx + 1, "total": total}})
                continue

            clip = _build_scene_clip(
                images[idx], audio_paths[idx], scene_durations[idx], word_timings[idx], orientation,
            )
            clips.append(clip)
            writer({"video_progress": {"phase": "scenes", "current": idx + 1, "total": total}})

        except Exception as e:
            logger.error(f"Video assembly failed on scene {idx}: {e}")
            errors.append(f"Video assembly failed on scene {idx}: {str(e)}")
            writer({"video_progress": {"phase": "scenes", "current": idx + 1, "total": total}})

    if not clips:
        logger.error("No valid scene clips to assemble")
        errors.append("No valid scene clips to assemble")
        return {'video_path': None, 'errors': errors}

    writer({"video_progress": {"phase": "rendering"}})

    final_video = concatenate_videoclips(clips, method="compose")
    video_path = os.path.join(run_dir, "video.mp4")
    final_video.write_videofile(
        video_path, fps=VIDEO_FPS, codec=VIDEO_CODEC, audio_codec=AUDIO_CODEC,
        threads=VIDEO_THREADS, preset=VIDEO_PRESET,
        logger=WriterProgressLogger(writer)
    )

    writer({"video_progress": {"phase": "done"}})

    logger.info("Video assembly finished")

    return {'video_path': video_path, 'errors': errors}