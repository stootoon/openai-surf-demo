"""Capture five seconds from the configured public feed and upload to Drive."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4

DRIVE = "https://www.googleapis.com/drive/v3/files"


def request_json(url, *, token=None, body=None, content_type=None):
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if content_type:
        headers["Content-Type"] = content_type
    try:
        with urlopen(Request(url, data=body, headers=headers), timeout=45) as response:
            return json.load(response)
    except HTTPError as error:
        raise SystemExit(f"Google API request failed with HTTP {error.code}") from None


def capture(feed, clip):
    subprocess.run([
        "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
        "-i", feed, "-map", "0:v:0", "-an", "-t", "5",
        "-vf", "scale=-2:'min(540,ih)'", "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(clip),
    ], check=True, timeout=55, stderr=subprocess.DEVNULL)
    duration = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(clip),
    ], text=True, timeout=10)
    if float(duration) < 4.5 or clip.stat().st_size > 200_000_000:
        raise SystemExit("Capture did not produce a usable five-second clip")


def main():
    now = datetime.now(timezone.utc)
    hour = int(os.environ["CAPTURE_SCHEDULE"].split()[1])
    if now.hour != hour:
        print("Skipping a delayed run outside its scheduled UTC hour.")
        return

    beach = os.environ["BEACH_ID"]
    feed = os.environ["CAMERA_URL"]
    folder = os.environ["DRIVE_FOLDER_ID"]
    data = json.loads(Path("recommendations.json").read_text(encoding="utf-8"))
    if beach not in {item["id"] for item in data["beaches"]}:
        raise SystemExit("BEACH_ID is not in recommendations.json")
    source = urlsplit(feed)
    if source.scheme != "https" or not source.hostname or source.username or source.password:
        raise SystemExit("CAMERA_URL must be a direct, public HTTPS video source")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", folder):
        raise SystemExit("DRIVE_FOLDER_ID must be a folder ID")

    credentials = urlencode({
        "client_id": os.environ["DRIVE_CLIENT_ID"],
        "client_secret": os.environ["DRIVE_CLIENT_SECRET"],
        "refresh_token": os.environ["DRIVE_REFRESH_TOKEN"],
        "grant_type": "refresh_token",
    }).encode()
    token = request_json(
        "https://oauth2.googleapis.com/token", body=credentials,
        content_type="application/x-www-form-urlencoded",
    )["access_token"]

    slot = f"{beach}_{now:%Y%m%dT%H}"
    query = urlencode({
        "q": f"'{folder}' in parents and trashed = false and appProperties has {{ key='captureSlot' and value='{slot}' }}",
        "fields": "files(id)",
        "pageSize": 1,
    })
    if request_json(f"{DRIVE}?{query}", token=token)["files"]:
        print("This scheduled capture is already in Drive.")
        return

    filename = f"{beach}_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.mp4"
    with TemporaryDirectory() as directory:
        clip = Path(directory) / filename
        try:
            capture(feed, clip)
        except (subprocess.SubprocessError, ValueError):
            raise SystemExit("The configured feed did not return a usable clip") from None
        metadata = {"name": filename, "parents": [folder], "appProperties": {"captureSlot": slot}}
        boundary = uuid4().hex
        body = (
            f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n"
            f"{json.dumps(metadata)}\r\n--{boundary}\r\nContent-Type: video/mp4\r\n\r\n"
        ).encode() + clip.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
        request_json(
            "https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&fields=id",
            token=token, body=body, content_type=f"multipart/related; boundary={boundary}",
        )
    print(f"Uploaded {filename} to Drive.")


if __name__ == "__main__":
    main()
