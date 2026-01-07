from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError
from moviepy import VideoFileClip, ImageClip, CompositeVideoClip, AudioFileClip
from PIL import Image, ImageDraw, ImageFont, ImageStat
import time
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload
import numpy as np
from PIL import Image
from moviepy.video.io.VideoFileClip import VideoFileClip
from moviepy.video.VideoClip import ImageClip
from moviepy.video.compositing.CompositeVideoClip import CompositeVideoClip
from moviepy.audio.io.AudioFileClip import AudioFileClip
import os
from logger import log
from textwrap import wrap
import uuid
import warnings

SCOPES = ['https://www.googleapis.com/auth/youtube.upload']

def get_average_brightness(video_path, job_id):
    try:
        with VideoFileClip(video_path) as video:
            frames = [
                video.get_frame(0),
                video.get_frame(video.duration / 2),
                video.get_frame(max(video.duration - 0.1, 0))
            ]
            avg_brightness = (
                sum(ImageStat.Stat(Image.fromarray(f)).mean[0] for f in frames)
                / len(frames)
            )

            log("RENDER", f"BG brightness={avg_brightness:.2f}", job_id)
            return avg_brightness

    except Exception as e:
        log("ERROR", f"Brightness calc failed: {e}", job_id)
        return None


def create_quote_image(quote, author, output_path, font_path, bg_brightness,job_id):
    img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))  # MUST be RGBA
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(font_path, 70)

    text_color = (255, 255, 255, 255) if bg_brightness < 128 else (0, 0, 0, 255)

    wrapped_text = "\n".join(wrap(f'"{quote}"\n\n— {author}', width=25))
    draw.multiline_text(
        (540, 960),
        wrapped_text,
        font=font,
        fill=text_color,
        anchor="mm",
        align="center"
    )

    # IMPORTANT: preserve alpha
    img.save(output_path, format="PNG")

def overlay_text_on_video(video_path, image_path, audio_path, output_path, bg_brightness, job_id):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)

            with VideoFileClip(video_path).subclipped(0, 15) as video:
                video = video.resized((1080, 1920))

                quote_image = ImageClip(image_path).with_duration(video.duration)

                position = choose_text_position(bg_brightness)
                final_video = CompositeVideoClip(
                    [video, quote_image.with_position(position)]
                )

                audio = AudioFileClip(audio_path).subclipped(0, video.duration)
                final_video = final_video.with_audio(audio)

                final_video.write_videofile(
                    output_path,
                    codec="libx264",
                    fps=24,
                    logger=None  # disables MoviePy progress spam
                )

        log("RENDER", f"Video written: {output_path}", job_id)

    except Exception as e:
        log("ERROR", f"Video render failed: {e}", job_id)
        raise


def read_quotes(quotes_folder):
    quotes = []
    for file_name in sorted(os.listdir(quotes_folder), key=lambda x: int(os.path.splitext(x)[0])):
        if file_name.endswith('.txt'):
            with open(os.path.join(quotes_folder, file_name), 'r') as file:
                quote = file.readline().strip()
                author = file.readline().strip()
                quotes.append((quote, author))
    return quotes

def choose_text_position(brightness):
    if brightness < 90:
        return ("center", "top")
    elif brightness < 160:
        return ("center", "center")
    else:
        return ("center", "bottom")

def upload_video_to_youtube(video_path, title, description, creds, job_id):
    try:
        log("UPLOAD", f"Uploading {video_path}", job_id)

        youtube = build('youtube', 'v3', credentials=creds)

        request_body = {
            'snippet': {
                'title': title,
                'description': description + ' #shorts #motivational #quote',
                'tags': ['quote', 'motivation', 'shorts'],
                'categoryId': '22'
            },
            'status': {
                'privacyStatus': 'public'
            }
        }

        media = MediaFileUpload(
            video_path,
            chunksize=1024 * 1024,  # 1 MB chunks (more visible progress)
            resumable=True
        )

        request = youtube.videos().insert(
            part='snippet,status',
            body=request_body,
            media_body=media
        )

        # --- Upload loop with progress + timeout ---
        start_time = time.time()
        MAX_UPLOAD_TIME = 300  # seconds (5 minutes)

        response = None
        while response is None:
            if time.time() - start_time > MAX_UPLOAD_TIME:
                raise TimeoutError("Upload exceeded max allowed time")

            status, response = request.next_chunk()

            if status:
                progress = int(status.progress() * 100)
                log("UPLOAD", f"Progress {progress}%", job_id)

        log("UPLOAD", f"Success video_id={response['id']}", job_id)

    except TimeoutError as e:
        log("ERROR", f"Upload timeout: {e}", job_id)
        raise

    except HttpError as e:
        log("ERROR", f"YouTube API error: {e}", job_id)
        raise

    except Exception as e:
        log("ERROR", f"Unexpected upload error: {e}", job_id)
        raise

def main():
    quotes_folder = 'D:/Mission/quotes'
    bg_videos_folder = 'D:/Mission/bg_videos'
    output_videos_folder = 'D:/Mission/output_videos'
    font_path = 'D:/Mission/font.ttf'
    audio_path = 'D:/Mission/audio.mp3'  # Path to your constant audio file

    RUN_ID = str(uuid.uuid4())[:8]
    log("RUN", "Started run", RUN_ID)

    # Authenticate YouTube API
    creds = None
    if os.path.exists('token.json'):
        creds = Credentials.from_authorized_user_file('token.json', SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                'credentials.json', SCOPES)
            creds = flow.run_local_server(port=0)
            with open('token.json', 'w') as token:
                token.write(creds.to_json())

    quotes = read_quotes(quotes_folder)

    for i, (quote, author) in enumerate(quotes):
        job_id = f"{RUN_ID}-{i+1}"
        log("JOB", f"Started job index={i+1}", job_id)
        
        try:
            video_filename = f'{i+1}.mp4'
            video_path = os.path.join(bg_videos_folder, video_filename)
            quote_image_path = f'D:/Mission/output/quote_image_{i+1}.png'
            output_video_path = os.path.join(output_videos_folder, f'{i+1}.mp4')

            # INPUT boundary
            log("INPUT", f"Quote='{quote[:60]}...'", job_id)
            log("INPUT", f"Author='{author}'", job_id)
            log("INPUT", f"BG video={video_path}", job_id)

            # Decision boundary
            bg_brightness = get_average_brightness(video_path, job_id)
            if bg_brightness is None:
                log("ERROR", "Failed to calculate background brightness", job_id)
                continue

            # RENDER
            create_quote_image(
                quote,
                author,
                quote_image_path,
                font_path,
                bg_brightness,
                job_id
            )

            overlay_text_on_video(
                video_path,
                quote_image_path,
                audio_path,
                output_video_path,
                bg_brightness,
                job_id
            )

            # UPLOAD
            title = f'Quote {i+1}'
            description = f'Daily Motivational Quote {i+1} #shorts'

            upload_video_to_youtube(
                output_video_path,
                title,
                description,
                creds,
                job_id
            )

            log("JOB", "Completed successfully", job_id)
        
        except Exception as e:
            log("ERROR", f"Job failed: {e}", job_id)
            continue

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        log("RUN", "Execution interrupted by operator", "SYSTEM")

