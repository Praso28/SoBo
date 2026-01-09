from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError
import time
from logger import log


class YouTubeExecutor:
    def __init__(self, creds):
        self.creds = creds
        self.youtube = build("youtube", "v3", credentials=creds)

    def execute(self, payload: dict):
        """
        payload = {
            "video_path": str,
            "title": str,
            "description": str,
            "job_id": str
        }
        """

        video_path = payload["video_path"]
        title = payload["title"]
        description = payload["description"]
        job_id = payload.get("job_id", "SYSTEM")

        try:
            log("UPLOAD", f"Uploading {video_path}", job_id)

            request_body = {
                "snippet": {
                    "title": title,
                    "description": description + " #shorts #motivational #quote",
                    "tags": ["quote", "motivation", "shorts"],
                    "categoryId": "22",
                },
                "status": {"privacyStatus": "public"},
            }

            media = MediaFileUpload(
                video_path,
                chunksize=1024 * 1024,  # 1MB chunks
                resumable=True,
            )

            request = self.youtube.videos().insert(
                part="snippet,status",
                body=request_body,
                media_body=media,
            )

            start_time = time.time()
            MAX_UPLOAD_TIME = 300  # 5 minutes

            response = None
            while response is None:
                if time.time() - start_time > MAX_UPLOAD_TIME:
                    raise TimeoutError("Upload exceeded max allowed time")

                status, response = request.next_chunk()
                if status:
                    log(
                        "UPLOAD",
                        f"Progress {int(status.progress() * 100)}%",
                        job_id,
                    )

            log("UPLOAD", f"Success video_id={response['id']}", job_id)

            return {
                "status": "success",
                "video_id": response["id"],
            }

        except TimeoutError as e:
            log("ERROR", f"Upload timeout: {e}", job_id)
            raise

        except HttpError as e:
            log("ERROR", f"YouTube API error: {e}", job_id)
            raise

        except Exception as e:
            log("ERROR", f"Unexpected upload error: {e}", job_id)
            raise
