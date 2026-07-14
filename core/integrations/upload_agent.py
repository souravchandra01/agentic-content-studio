"""
YouTube upload agent
"""

from googleapiclient.http import MediaFileUpload
from core.orchestration.schema import AgentState
from core.integrations.youtube_auth import get_authenticated_service
from observability.logging import get_logger

logger = get_logger()


def upload_agent(state: AgentState) -> AgentState:
    logger.info("YouTube upload started")

    youtube = get_authenticated_service()

    body = {
        'snippet': {
            'title': state['title'],
            'description': state['description'],
            'tags': state.get('tags', []),
            'categoryId': '22',
        },
        'status': {
            'privacyStatus': 'unlisted',
            'selfDeclaredMadeForKids': False,
        }
    }

    media = MediaFileUpload(state['video_path'], resumable=True, mimetype='video/*')

    request = youtube.videos().insert(part='snippet,status', body=body, media_body=media)
    response = request.execute()

    video_id = response['id']
    logger.info(f"Upload complete, video ID: {video_id}")

    if state.get('thumbnail_path'):
        youtube.thumbnails().set(
            videoId=video_id,
            media_body=MediaFileUpload(state['thumbnail_path'])
        ).execute()

    state['youtube_url'] = f"https://youtu.be/{video_id}"

    return state