"""Capture five seconds from a public webcam and export the clip."""
import argparse
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import json
import os
from pathlib import Path
import re
from shutil import copyfile
import subprocess
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4

DRIVE = "https://www.googleapis.com/drive/v3/files"
MAX_CLIP_BYTES = 5_000_000
EL_PORTO_FRAME = "https://ccn-media.coastalcameranetwork.com/California/elporto.stream/latest.jpg"
SNAPSHOT_COMMENT = "First Break webcam still"
CAMERAS = {
    "la-jolla-shores": "https://s59.ipcamlive.com/streams/3btnkcdpny9o7xkyw/stream.m3u8",
    "santa-cruz-main": "https://stage-ams.srv.axds.co/stream/adaptive/cencoos/santacruzwharf/hls.m3u8",
    "san-elijo": "https://stage-ams.srv.axds.co/stream/adaptive/sccoos/san_elijo/hls.m3u8",
    "stinson": "https://stage-ams.srv.axds.co/stream/adaptive/cencoos/stinson/hls.m3u8",
    "capitola": "https://stage-ams.srv.axds.co/stream/adaptive/cencoos/capitola_wharf/hls.m3u8",
    "carpinteria": "https://stage-ams.srv.axds.co/stream/adaptive/sccoos/carpinteria/hls.m3u8",
    "crescent-beach": "https://stage-ams.srv.axds.co/stream/adaptive/cencoos/crescent_city/hls.m3u8",
    "polzeath": "https://camsecure.uk/HLS/atlantichouse.m3u8",
}
OZOLIO_CAMERAS = {
    "fistral": ("CID_UUEL0000164B", "https://www.aspects-holidays.co.uk/webcams/newquay"),
    "porthmeor": ("CID_RPRZ0000098A", "https://www.aspects-holidays.co.uk/st-ives-porthmeor-webcam"),
}


def request(url, *, token=None, body=None, content_type=None, method=None, limit=None):
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if content_type:
        headers["Content-Type"] = content_type
    try:
        with urlopen(Request(url, data=body, headers=headers, method=method), timeout=120) as response:
            data = response.read() if limit is None else response.read(limit + 1)
            if limit is not None and len(data) > limit:
                raise SystemExit("Response exceeds the allowed download size")
            return data
    except HTTPError as error:
        host = urlsplit(url).hostname
        message = f"Request to {host} failed with HTTP {error.code}"
        with error:
            if host == "api.openai.com":
                try:
                    details = json.loads(error.read(8192))["error"]
                    code = details.get("code") or details.get("type")
                except (ValueError, TypeError, KeyError, AttributeError, OSError):
                    code = None
                if isinstance(code, str) and re.fullmatch(r"[a-z][a-z0-9_]{0,79}", code):
                    message += f" ({code})"
                retry_after = error.headers.get("Retry-After", "")
                if error.code == 429 and re.fullmatch(r"[0-9]{1,8}", retry_after):
                    message += f". Retry after {retry_after} seconds."
        raise SystemExit(message) from None


def request_json(url, **kwargs):
    return json.loads(request(url, **kwargs))


def ozolio_stream(beach):
    """Open the public webcam player session and return its HLS URL."""
    camera_id, page = OZOLIO_CAMERAS[beach]
    endpoint = "https://relay.ozolio.com/ses.api?"
    session = request_json(endpoint + urlencode({
        "cmd": "init",
        "oid": camera_id,
        "ver": 5,
        "channel": "",
        "control": 0,
        "document": page,
    }))
    output = next((item for item in session.get("outputs", []) if "M3U8" in item["formats"]), None)
    if not output:
        raise SystemExit("The webcam did not offer a live HLS stream")
    playback = request_json(endpoint + urlencode({
        "cmd": "open",
        "oid": session["session"]["id"],
        "output": output["id"],
        "format": "M3U8",
        "profile": "",
        "timeout": 75,
    }))
    output = playback.get("output", {})
    if output.get("state") != "Active" or output.get("format") != "M3U8":
        raise SystemExit("The webcam stream is unavailable")
    return output["source"]


def input_options(feed):
    host = urlsplit(feed).hostname or ""
    return ["-live_start_index", "0"] if host.endswith(".ipcamlive.com") else []


def check_camera(feed):
    """Confirm that the source offers a readable video stream before recording."""
    streams = subprocess.check_output([
        "ffprobe", "-v", "error", *input_options(feed), "-select_streams", "v:0",
        "-show_entries", "stream=codec_type", "-of", "csv=p=0", feed,
    ], text=True, timeout=15, stderr=subprocess.DEVNULL)
    if "video" not in streams.split():
        raise ValueError("The source did not offer a video stream.")


def capture(feed, clip):
    subprocess.run([
        "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
        *input_options(feed), "-i", feed, "-map", "0:v:0", "-an", "-t", "5",
        "-vf", "scale=-2:'min(540,ih)'", "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-maxrate", "3M", "-bufsize", "3M", "-movflags", "+faststart", str(clip),
    ], check=True, timeout=55, stderr=subprocess.DEVNULL)
    duration = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(clip),
    ], text=True, timeout=10)
    if float(duration) < 4.5 or clip.stat().st_size > MAX_CLIP_BYTES:
        raise SystemExit("Capture did not produce a usable five-second clip")


def drive_token():
    credentials = urlencode({
        "client_id": os.environ["DRIVE_CLIENT_ID"],
        "client_secret": os.environ["DRIVE_CLIENT_SECRET"],
        "refresh_token": os.environ["DRIVE_REFRESH_TOKEN"],
        "grant_type": "refresh_token",
    }).encode()
    return request_json(
        "https://oauth2.googleapis.com/token", body=credentials,
        content_type="application/x-www-form-urlencoded",
    )["access_token"]



def already_uploaded(token, slot):
    query = urlencode({
        "q": f"trashed = false and appProperties has {{ key='captureSlot' and value='{slot}' }}",
        "fields": "files(id)",
        "pageSize": 1,
    })
    return bool(request_json(f"{DRIVE}?{query}", token=token)["files"])


def upload_file(data, metadata, mime_type, token):
    boundary = uuid4().hex
    body = (
        f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n"
        f"{json.dumps(metadata)}\r\n--{boundary}\r\nContent-Type: {mime_type}\r\n\r\n"
    ).encode() + data + f"\r\n--{boundary}--\r\n".encode()
    return request_json(
        "https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&fields=id",
        token=token, body=body, content_type=f"multipart/related; boundary={boundary}",
    )


def upload_clip(clip, folder, token, slot):
    metadata = {"name": clip.name, "parents": [folder]}
    if slot:
        metadata["appProperties"] = {"captureSlot": slot}
    upload_file(clip.read_bytes(), metadata, "video/mp4", token)
    print(f"Uploaded {clip.name} to Drive.")


def copy_clip(clip, output_dir):
    destination = output_dir / clip.name
    if destination.exists():
        raise SystemExit("A clip with this timestamp already exists")
    with TemporaryDirectory(dir=output_dir, prefix=".first-break-") as staging:
        staged = Path(staging) / "clip.part"
        copyfile(clip, staged)
        staged.replace(destination)
    print(f"Saved {destination}")


class CameraUnavailable(Exception):
    pass


def capture_el_porto_frame(workspace):
    """Wrap the broadcaster's current camera frame for the existing Drive queue."""
    try:
        with urlopen(EL_PORTO_FRAME, timeout=15) as response:
            captured_at = parsedate_to_datetime(response.headers["Last-Modified"])
            jpeg = response.read(MAX_CLIP_BYTES + 1)
    except (OSError, TypeError, ValueError, KeyError) as error:
        raise CameraUnavailable("The El Porto frame could not be fetched.") from error
    if captured_at.tzinfo is None:
        raise CameraUnavailable("The El Porto frame has no usable timestamp.")
    age = datetime.now(timezone.utc) - captured_at
    if not timedelta(seconds=-30) <= age <= timedelta(minutes=3):
        raise CameraUnavailable("The El Porto frame is out of date.")
    if not jpeg.startswith(b"\xff\xd8") or len(jpeg) > MAX_CLIP_BYTES:
        raise CameraUnavailable("The El Porto camera did not return a usable JPEG.")

    image = workspace / "el-porto.jpg"
    image.write_bytes(jpeg)
    clip = workspace / f"manhattan-beach_{captured_at:%Y%m%dT%H%M%SZ}.mp4"
    subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-loop", "1", "-i", str(image), "-an",
        "-vf", "scale=-2:'min(540,ih)'", "-t", "5", "-c:v", "libx264",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        "-metadata", f"comment={SNAPSHOT_COMMENT}", str(clip),
    ], check=True, timeout=20, stderr=subprocess.DEVNULL)
    if not 0 < clip.stat().st_size <= MAX_CLIP_BYTES:
        raise CameraUnavailable("The packaged El Porto frame is too large.")
    return clip


def resolve_feed(beach, data):
    feed = os.getenv("CAMERA_URL") or CAMERAS.get(beach)
    if not feed and beach in OZOLIO_CAMERAS:
        try:
            feed = ozolio_stream(beach)
        except (SystemExit, OSError, ValueError) as error:
            raise CameraUnavailable("Could not open the Ozolio webcam.") from error
    if not feed and beach == "manhattan-beach":
        webcam = next(item["webcamUrl"] for item in data["beaches"] if item["id"] == beach)
        try:
            feed = subprocess.check_output([
                "yt-dlp", "--ignore-config", "--no-playlist", "--match-filters", "is_live",
                "--socket-timeout", "10", "--get-url", "--format",
                "bestvideo[protocol^=m3u8][height<=720]/best[protocol^=m3u8][height<=720]",
                webcam,
            ], text=True, timeout=45, stderr=subprocess.DEVNULL).strip()
        except subprocess.SubprocessError as error:
            raise CameraUnavailable("Could not resolve the YouTube livestream.") from error
        if not feed or "\n" in feed:
            raise CameraUnavailable("YouTube did not provide a live video stream.")
    return feed


def main():
    data_file = Path(__file__).resolve().parents[1] / "recommendations.json"
    data = json.loads(data_file.read_text(encoding="utf-8"))
    beaches = [item["id"] for item in data["beaches"]]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--beach", choices=beaches, default=os.getenv("BEACH_ID"))
    parser.add_argument("--skip-offline", action="store_true", help="Skip cameras that fail the availability check")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--output-dir", type=Path, help="Save to an existing local or Google Drive-synced folder")
    mode.add_argument("--upload", action="store_true", help="Upload directly to Drive using OAuth")
    args = parser.parse_args()

    schedule = os.getenv("CAPTURE_SCHEDULE")
    if not schedule and not (args.output_dir or args.upload):
        parser.error("choose --output-dir or --upload")
    if args.beach not in beaches:
        parser.error("choose a beach with --beach or BEACH_ID")
    if args.output_dir and not args.output_dir.is_dir():
        parser.error("--output-dir must be an existing folder")

    now = datetime.now(timezone.utc)
    if schedule:
        first_hour, _, last_hour = schedule.split()[1].partition("-")
        if not int(first_hour) <= now.hour <= int(last_hour or first_hour):
            print("Skipping a delayed run outside its capture window.")
            return

    def unavailable(reason):
        if args.skip_offline:
            print(f"Skipping {args.beach}: {reason}")
            return
        parser.exit(1, f"Camera unavailable for {args.beach}: {reason}\n")

    use_snapshot = args.beach == "manhattan-beach" and not os.getenv("CAMERA_URL") and args.upload
    if not use_snapshot:
        try:
            feed = resolve_feed(args.beach, data)
        except CameraUnavailable as error:
            return unavailable(str(error))
        except FileNotFoundError:
            parser.error("Install yt-dlp to capture the Manhattan Beach YouTube livestream locally")
        if not feed:
            parser.error("set CAMERA_URL to a direct public HTTPS video source")
        source = urlsplit(feed)
        if source.scheme != "https" or not source.hostname or source.username or source.password:
            parser.error("set CAMERA_URL to a direct public HTTPS video source")

    slot = f"{args.beach}_{now:%Y%m%dT%H}" if schedule else None
    if not args.output_dir:
        folder = os.getenv("DRIVE_INCOMING_FOLDER_ID", "")
        if not re.fullmatch(r"[A-Za-z0-9_-]+", folder):
            parser.error("set DRIVE_INCOMING_FOLDER_ID to the folder ID")
        required = ("DRIVE_CLIENT_ID", "DRIVE_CLIENT_SECRET", "DRIVE_REFRESH_TOKEN")
        missing = [name for name in required if not os.getenv(name)]
        if missing:
            parser.error("set " + ", ".join(missing))
        token = drive_token()
        if slot and already_uploaded(token, slot):
            print("This scheduled capture is already in Drive.")
            return

    with TemporaryDirectory() as directory:
        workspace = Path(directory)
        try:
            if use_snapshot:
                clip = capture_el_porto_frame(workspace)
            else:
                try:
                    check_camera(feed)
                except (subprocess.SubprocessError, ValueError) as error:
                    raise CameraUnavailable("The video feed failed its availability check.") from error
                clip = workspace / f"{args.beach}_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.mp4"
                capture(feed, clip)
        except CameraUnavailable as error:
            return unavailable(str(error))
        except FileNotFoundError:
            parser.exit(1, "Install FFmpeg and ensure ffmpeg and ffprobe are on PATH.\n")
        except (subprocess.SubprocessError, ValueError):
            parser.exit(1, "The configured feed did not return a usable clip.\n")
        if args.output_dir:
            copy_clip(clip, args.output_dir)
        else:
            upload_clip(clip, folder, token, slot)


if __name__ == "__main__":
    main()
