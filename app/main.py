"""
FastAPI application — endpoints for the video generation pipeline
"""

import os
import json
import uuid
import queue
import shutil
import zipfile
from io import BytesIO
from typing import Literal, Optional

import uvicorn
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from langgraph.types import Command

from core.orchestration.graph import app as pipeline
from core.integrations.upload_agent import upload_agent
from app.db import init_runs_db, create_run, update_runs, get_all_runs, get_run, delete_run
from config.constants import OUTPUT_DIR, UPLOAD_ENABLED, HOST, PORT, RELOAD
from observability.logging import get_logger

logger = get_logger()

run_queues: dict[str, queue.Queue] = {}

app = FastAPI()
init_runs_db()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory="frontend/static"), name="static")

# Schemas

class GenerateRequest(BaseModel):
    topic: str
    duration: int
    orientation: Literal["landscape", "portrait"] = "landscape"

class ScriptApproval(BaseModel):
    decision: Literal["approved", "regenerate", "end"]

class FinalApproval(BaseModel):
    decision: Literal["approved", "regenerate", "end"]

class MetadataEdit(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[list[str]] = None


# Helpers

def generate_thread_id():
    return str(uuid.uuid4())


def run_stream(thread_id: str, stream_input):
    """stream_input is either the initial state dict, or Command(resume=decision)"""
    config = {'configurable': {'thread_id': thread_id}}
    q = run_queues[thread_id]

    for mode, chunk in pipeline.stream(
        stream_input, config=config, stream_mode=["updates", "custom"]
    ):
        if mode == "custom":
            q.put({"custom": chunk})
        else:
            if "__interrupt__" in chunk:
                chunk = {"__interrupt__": chunk["__interrupt__"][0].value}
            q.put(chunk)
    q.put({"event": "done"})

    final_state = pipeline.get_state(config).values
    if not pipeline.get_state(config).next:
        update_runs(final_state, thread_id)
        logger.info(f"Run finished: {thread_id}")


# Routes

@app.get("/")
def index():
    return FileResponse("frontend/studio.html")


@app.post("/generate")
def generate(request: GenerateRequest, background_tasks: BackgroundTasks):
    thread_id = generate_thread_id()
    run_queues[thread_id] = queue.Queue()
    create_run(request, thread_id)
    logger.info(f"Run started: {thread_id}, topic: {request.topic}")

    background_tasks.add_task(
        run_stream, thread_id,
        {"topic": request.topic, "duration": request.duration, "orientation": request.orientation}
    )

    return {"thread_id": thread_id}


@app.get("/stream/{thread_id}")
def stream(thread_id: str):
    def event_gen():
        q = run_queues[thread_id]
        while True:
            chunk = q.get()   # blocks until an item is available
            yield f"data: {json.dumps(chunk, default=str)}\n\n"
            if chunk.get("event") == "done":
                break
    return StreamingResponse(event_gen(), media_type="text/event-stream")


@app.post("/script-approval/{thread_id}")
def script_approval(thread_id: str, request: ScriptApproval, background_tasks: BackgroundTasks):
    run_queues[thread_id] = queue.Queue()
    background_tasks.add_task(run_stream, thread_id, Command(resume=request.decision))
    return {"status": "resumed"}


@app.post("/final-approval/{thread_id}")
def final_approval(thread_id: str, request: FinalApproval, background_tasks: BackgroundTasks):
    run_queues[thread_id] = queue.Queue()
    background_tasks.add_task(run_stream, thread_id, Command(resume=request.decision))
    return {"status": "resumed"}


@app.post("/regenerate_thumbnail/{thread_id}")
def regenerate_thumbnail(thread_id: str, background_tasks: BackgroundTasks):
    run_queues[thread_id] = queue.Queue()
    background_tasks.add_task(run_stream, thread_id, Command(resume="regenerate_thumbnail"))
    return {"status": "resumed"}


@app.post("/regenerate_metadata/{thread_id}")
def regenerate_metadata(thread_id: str, background_tasks: BackgroundTasks):
    run_queues[thread_id] = queue.Queue()
    background_tasks.add_task(run_stream, thread_id, Command(resume="regenerate_metadata"))
    return {"status": "resumed"}


@app.put("/metadata/{thread_id}")
def edit_metadata(thread_id: str, request: MetadataEdit):
    config = {'configurable': {'thread_id': thread_id}}

    updates = request.model_dump(exclude_none=True)

    if not updates:
        return {"error": "No fields provided to update"}

    pipeline.update_state(config, updates)

    updated_state = pipeline.get_state(config)

    return {
        "title": updated_state.values.get('title'),
        "description": updated_state.values.get('description'),
        "tags": updated_state.values.get('tags'),
    }


@app.post("/upload/{thread_id}")
def upload_video(thread_id: str):
    if not UPLOAD_ENABLED:
        raise HTTPException(status_code=503, detail="YouTube upload is temporarily disabled.")

    config = {"configurable": {"thread_id": thread_id}}
    state = pipeline.get_state(config).values

    state = upload_agent(state)

    pipeline.update_state(
        config,
        {"youtube_url": state["youtube_url"], "uploaded": True}
    )

    logger.info(f"Uploaded to YouTube: {thread_id}")

    return {"youtube_url": state["youtube_url"], "uploaded": True}


@app.get("/video/{thread_id}")
def get_video(thread_id: str):
    config = {"configurable": {"thread_id": thread_id}}
    state = pipeline.get_state(config).values

    video_path = state.get("video_path")

    if not video_path or not os.path.exists(video_path):
        raise HTTPException(status_code=404, detail="Video not found.")

    return FileResponse(
        video_path,
        media_type="video/mp4",
        filename=os.path.basename(video_path)
    )


@app.get("/thumbnail/{thread_id}")
def get_thumbnail(thread_id: str):
    config = {"configurable": {"thread_id": thread_id}}
    state = pipeline.get_state(config).values

    thumbnail_path = state.get("thumbnail_path")

    if not thumbnail_path or not os.path.exists(thumbnail_path):
        raise HTTPException(status_code=404, detail="Thumbnail not found.")

    return FileResponse(
        thumbnail_path,
        media_type="image/png",
        filename=os.path.basename(thumbnail_path)
    )


@app.get("/metadata/{thread_id}")
def get_metadata(thread_id: str):
    config = {"configurable": {"thread_id": thread_id}}
    state = pipeline.get_state(config).values

    return {
        "title": state.get("title"),
        "description": state.get("description"),
        "tags": state.get("tags", [])
    }


@app.get("/download/{thread_id}")
def download(thread_id: str):
    config = {"configurable": {"thread_id": thread_id}}
    state = pipeline.get_state(config).values

    video_path = state.get("video_path")
    thumbnail_path = state.get("thumbnail_path")

    if not video_path or not os.path.exists(video_path):
        raise HTTPException(status_code=404, detail="Video not found")

    metadata = {
        "title": state.get("title"),
        "description": state.get("description"),
        "tags": state.get("tags", [])
    }

    zip_buffer = BytesIO()

    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zipf:
        zipf.write(video_path, arcname="video.mp4")

        if thumbnail_path and os.path.exists(thumbnail_path):
            zipf.write(thumbnail_path, arcname="thumbnail.png")

        zipf.writestr(
            "metadata.json",
            json.dumps(metadata, indent=4, ensure_ascii=False)
        )

    zip_buffer.seek(0)

    return StreamingResponse(
        zip_buffer,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{thread_id}.zip"'
        }
    )


@app.get("/status/{thread_id}")
def get_status(thread_id: str):
    config = {"configurable": {"thread_id": thread_id}}
    state_snapshot = pipeline.get_state(config)

    if not state_snapshot.values:
        raise HTTPException(status_code=404, detail="Thread not found")

    is_interrupted = bool(state_snapshot.interrupts)
    current_step = None
    if is_interrupted:
        current_step = state_snapshot.interrupts[0].value.get("step")

    return {
        "thread_id": thread_id,
        "interrupted": is_interrupted,
        "current_step": current_step,
        "next_nodes": list(state_snapshot.next),
    }


@app.get("/history")
def get_history():
    return get_all_runs()


@app.get("/history/{thread_id}")
def history_item(thread_id: str):
    run = get_run(thread_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return run


@app.delete("/history/{thread_id}")
def delete_history_item(thread_id: str):
    run = get_run(thread_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    run_dir = os.path.join(OUTPUT_DIR, thread_id)
    if os.path.exists(run_dir):
        shutil.rmtree(run_dir)

    delete_run(thread_id)
    logger.info(f"Run history deleted: {thread_id}")

    return {"status": "deleted", "thread_id": thread_id}


if __name__ == "__main__":
    uvicorn.run("app.main:app", host=HOST, port=PORT, reload=RELOAD)