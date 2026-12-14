"""Capture five seconds from a public webcam and export the clip."""
import argparse
import base64
import binascii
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
    "hayle": "https://camsecure.co/HLS/penellenzwebcam.m3u8",
    "mawgan-porth": "https://camsecure.co/HLS/carolw.m3u8",
    "polzeath": "https://camsecure.uk/HLS/atlantichouse.m3u8",
}
OZOLIO_CAMERAS = {
    "crooklets": ("CID_PXRL00000903", "https://www.aspects-holidays.co.uk/webcams/bude"),
    "fistral": ("CID_UUEL0000164B", "https://www.aspects-holidays.co.uk/webcams/newquay"),
    "porthmeor": ("CID_RPRZ0000098A", "https://www.aspects-holidays.co.uk/st-ives-porthmeor-webcam"),
}


def request_json(url, *, token=None, body=None, content_type=None):
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if content_type:
        headers["Content-Type"] = content_type
    try:
        with urlopen(Request(url, data=body, headers=headers), timeout=120) as response:
            return json.load(response)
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
        raise CameraUnavailable("Capture did not produce a usable five-second clip")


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


PLAYER_STILLS = {"gwithian", "porthtowan", "watergate-bay"}


def player_frame(url):
    """Read the playing video itself so page dialogs cannot obscure the sea."""
    from playwright.sync_api import Error, sync_playwright

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="chrome")
            page = browser.new_page()
            page.goto(url, wait_until="commit", timeout=20000)
            selector = 'iframe[src^="https://embed.cdn-surfline.com/cams/"]'
            page.locator(selector).first.scroll_into_view_if_needed(timeout=25000)
            player = page.frame_locator(selector).first
            video = player.locator("video").first
            video.wait_for(state="visible", timeout=25000)
            video.evaluate("v => { v.muted = true; v.play(); }")
            for _ in range(30):
                page.wait_for_timeout(500)
                encoded = video.evaluate("""v => {
                    if (v.paused || v.currentTime < 2 || v.readyState < 2 || v.videoWidth < 320)
                        return null;
                    const canvas = document.createElement("canvas");
                    canvas.width = Math.min(960, v.videoWidth);
                    canvas.height = Math.round(canvas.width * v.videoHeight / v.videoWidth);
                    canvas.getContext("2d").drawImage(v, 0, 0, canvas.width, canvas.height);
                    return canvas.toDataURL("image/jpeg", 0.9).split(",")[1];
                }""", timeout=5000)
                if encoded:
                    return base64.b64decode(encoded, validate=True)
    except Error as error:
        reason = str(error).splitlines()[0].split(":")[0][:60]
        raise CameraUnavailable(f"Public player failed at {reason}.") from error
    raise CameraUnavailable("The webcam did not start playing.")


def capture_surf_frame(beach, workspace):
    try:
        jpeg = player_frame(beach["webcamUrl"])
    except CameraUnavailable as error:
        print(f"Retrying {beach['id']}: {error}")
        jpeg = player_frame(beach["webcamUrl"])
    # Exclude timestamp and logo margins when checking for blank or fogged lenses.
    pixels = subprocess.run([
        "ffmpeg", "-v", "error", "-i", "-", "-vf", "crop=iw*0.8:ih*0.7,scale=160:90",
        "-pix_fmt", "gray", "-f", "rawvideo", "-"
    ], input=jpeg, capture_output=True, check=True, timeout=10).stdout
    if len(pixels) != 160 * 90 or sum(abs(a-b) > 8 for a,b in zip(pixels, pixels[160:])) < 50:
        raise CameraUnavailable("No clear detail in the webcam frame.")
    return package_snapshot(jpeg, workspace, beach["id"], datetime.now(timezone.utc))


def capture_el_porto_frame(workspace):
    """Wrap the broadcaster's current camera frame for the assessment pipeline."""
    try:
        request = Request(EL_PORTO_FRAME, headers={"Cache-Control": "no-cache"})
        with urlopen(request, timeout=15) as response:
            captured_at = parsedate_to_datetime(response.headers["Last-Modified"])
            jpeg = response.read(MAX_CLIP_BYTES + 1)
    except (OSError, TypeError, ValueError, KeyError) as error:
        raise CameraUnavailable("The El Porto frame could not be fetched.") from error
    if captured_at.tzinfo is None:
        raise CameraUnavailable("The El Porto frame has no usable timestamp.")
    age = datetime.now(timezone.utc) - captured_at
    if not timedelta(seconds=-30) <= age <= timedelta(minutes=10):
        raise CameraUnavailable(f"The El Porto frame is out of date ({age.total_seconds():.0f} seconds old).")
    if not jpeg.startswith(b"\xff\xd8") or len(jpeg) > MAX_CLIP_BYTES:
        raise CameraUnavailable("The El Porto camera did not return a usable JPEG.")

    return package_snapshot(jpeg, workspace, "manhattan-beach", captured_at)


def package_snapshot(jpeg, workspace, beach, captured_at):
    image = workspace / "source.jpg"
    image.write_bytes(jpeg)
    clip = workspace / f"{beach}_{captured_at:%Y%m%dT%H%M%SZ}.mp4"
    subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-loop", "1", "-i", str(image), "-an",
        "-vf", "scale=-2:'min(540,ih)'", "-t", "5", "-c:v", "libx264",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        "-metadata", f"comment={SNAPSHOT_COMMENT}", str(clip),
    ], check=True, timeout=20, stderr=subprocess.DEVNULL)
    if not 0 < clip.stat().st_size <= MAX_CLIP_BYTES:
        raise CameraUnavailable("The packaged camera frame exceeds the size limit.")
    return clip


def resolve_feed(beach, data):
    feed = os.getenv("CAMERA_URL") or CAMERAS.get(beach)
    if not feed and beach in OZOLIO_CAMERAS:
        try:
            feed = ozolio_stream(beach)
        except (SystemExit, OSError, ValueError) as error:
            raise CameraUnavailable("Could not open the Ozolio webcam.") from error
    if not feed and beach in {"manhattan-beach", "santa-monica", "huntington-beach-pier"}:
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
    parser.add_argument("--output-dir", type=Path, required=True, help="Save to an existing local folder")
    parser.add_argument("--youtube", action="store_true", help="For Manhattan Beach, use its YouTube video via yt-dlp")
    parser.add_argument("--frame-event", type=Path, help="Import an operator-provided JPEG from a workflow event")
    args = parser.parse_args()

    if args.frame_event:
        if not args.beach or not args.output_dir.is_dir():
            parser.error("Choose a beach and an existing output folder")
        inputs = json.loads(args.frame_event.read_text())["inputs"]
        try:
            captured_at = datetime.strptime(inputs["captured_at"], "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
            jpeg = base64.b64decode(inputs["frame_base64"], validate=True)
        except (KeyError, ValueError, binascii.Error):
            parser.error("Provide a JPEG and its UTC capture time")
        if not jpeg.startswith(b"\xff\xd8") or not 0 < len(jpeg) <= 45_000:
            parser.error("Use a JPEG up to 45 KB")
        age = datetime.now(timezone.utc) - captured_at
        if not timedelta(seconds=-30) <= age <= timedelta(hours=24):
            parser.error("The capture time must be within the past 24 hours")
        with TemporaryDirectory() as directory:
            copy_clip(package_snapshot(jpeg, Path(directory), args.beach, captured_at), args.output_dir)
        return

    schedule = os.getenv("CAPTURE_SCHEDULE")
    if args.beach not in beaches:
        parser.error("choose a beach with --beach or BEACH_ID")
    if not args.output_dir.is_dir():
        parser.error("--output-dir must be an existing folder")

    now = datetime.now(timezone.utc)
    beach = next(item for item in data["beaches"] if item["id"] == args.beach)
    if schedule:
        first_hour, _, last_hour = schedule.split()[1].partition("-")
        if not int(first_hour) <= now.hour <= int(last_hour or first_hour):
            print("Skipping a delayed run outside its capture window.")
            return

        if beach.get("capturedAt") and datetime.fromisoformat(beach["capturedAt"]).strftime("%Y%m%dT%H") == now.strftime("%Y%m%dT%H"):
            print(f"Skipping {args.beach}: This hour's capture is already published.")
            return

    def unavailable(reason):
        if args.skip_offline:
            print(f"Skipping {args.beach}: {reason}")
            return
        parser.exit(1, f"Camera unavailable for {args.beach}: {reason}\n")

    use_snapshot = args.beach in PLAYER_STILLS | {"manhattan-beach"} and not os.getenv("CAMERA_URL") and not args.youtube
    if not use_snapshot:
        try:
            feed = resolve_feed(args.beach, data)
        except CameraUnavailable as error:
            return unavailable(str(error))
        except FileNotFoundError:
            parser.error("Install yt-dlp to capture this YouTube livestream")
        if not feed:
            parser.error("set CAMERA_URL to a direct public HTTPS video source")
        source = urlsplit(feed)
        if source.scheme != "https" or not source.hostname or source.username or source.password:
            parser.error("set CAMERA_URL to a direct public HTTPS video source")

    with TemporaryDirectory() as directory:
        workspace = Path(directory)
        try:
            if use_snapshot and args.beach != "manhattan-beach":
                clip = capture_surf_frame(beach, workspace)
            elif use_snapshot:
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
            return unavailable("The configured feed did not return a usable clip.")
        if use_snapshot and beach.get("frame") == f"frames/{clip.stem}.jpg":
            print("Skipping manhattan-beach: This webcam frame is already published.")
            return
        copy_clip(clip, args.output_dir)


if __name__ == "__main__":
    main()
