"""
YouTube OAuth authentication
"""

import os
import pickle
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from config.constants import YOUTUBE_SCOPES, YOUTUBE_CLIENT_SECRET_FILE, YOUTUBE_TOKEN_FILE
from observability.logging import get_logger

logger = get_logger()


def get_authenticated_service():
    creds = None

    if os.path.exists(YOUTUBE_TOKEN_FILE):
        with open(YOUTUBE_TOKEN_FILE, 'rb') as token:
            creds = pickle.load(token)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            logger.info("YouTube credentials refreshed")
        else:
            flow = InstalledAppFlow.from_client_secrets_file(YOUTUBE_CLIENT_SECRET_FILE, YOUTUBE_SCOPES)
            creds = flow.run_local_server(port=0)
            logger.info("YouTube authentication completed")

        with open(YOUTUBE_TOKEN_FILE, 'wb') as token:
            pickle.dump(creds, token)

    return build('youtube', 'v3', credentials=creds)


if __name__ == '__main__':
    youtube = get_authenticated_service()
    logger.info("Authenticated successfully")