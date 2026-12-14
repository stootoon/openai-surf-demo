# First Break with OpenAI

A GitHub Pages surf demo for Cornwall and California. The map shows webcam assessments from the past 24 hours. Beaches awaiting a fresh report show a pending status and a camera link. Beginner suitability determines the marker colour. The details show ratings for all three skill levels and a frame from the assessed clip when available. These experimental ratings describe visible surf conditions and are not safety assessments.

## Try one clip locally

Install Python 3.10+, FFmpeg and FFprobe. Set `OPENAI_API_KEY` in the shell. The OpenAI API call runs in Python and the browser only loads `recommendations.json`.

```sh
python3 scripts/process_clips.py --clip pilot/manly-clip.mp4
```

The Manly clip is the same asset used in the earlier comparison. The result includes the model version, token counts, and skill-level assessment. Each short clip is sampled into five chronological JPEGs for one Responses API call with structured output. The prompt asks for visible breakers, whitewater and chop, and lets the model return insufficient evidence separately for each skill. [Vision inputs](https://developers.openai.com/api/docs/guides/images-vision?api-mode=responses) · [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=responses)

## Run the pipeline locally

```sh
mkdir -p /tmp/first-break/incoming /tmp/first-break/processed
python3 scripts/capture_camera.py --beach manhattan-beach --output-dir /tmp/first-break/incoming
python3 scripts/process_clips.py --incoming-dir /tmp/first-break/incoming --processed-dir /tmp/first-break/processed
python3 -m http.server 8000
```

Open [the local demo](http://localhost:8000). You can also drop a clip named `BEACH-ID_YYYYMMDDTHHMMSSZ.mp4` into the incoming folder. Processing updates `recommendations.json` and the matching JPEG under `frames/`. The processed folder holds the local MP4, JPEG and text assessment.

## Webcam sources

Each scheduled run checks for a readable video stream before recording. It skips unavailable cameras and keeps their last published reports. Both maps list assessed feeds with a capture from the past 24 hours, so the last daylight report can remain visible overnight. A manual capture for a single beach reports a failed availability check as an error.

Failed Pages deployments retry after 30 seconds and then 90 seconds using the same artifact. The final attempt reports any remaining failure.

Cornwall capture runs hourly from 09:13 through 15:13 UTC. California capture runs hourly from 17:13 through 23:13 UTC. The map opens on Cornwall in daylight and on California after sunset or before sunrise in Cornwall. It estimates sunrise and sunset at Fistral using the [NOAA solar position equations](https://gml.noaa.gov/grad/solcalc/solareqns.PDF).

| Beach ID | Source | Capture |
| --- | --- | --- |
| `la-jolla-shores` | [La Jolla Beach & Tennis Club south camera](https://www.ljbtc.com/beach-cam/) | Direct live HLS. Use this first for a shore-facing demo. |
| `san-elijo` | [WebCOOS San Elijo State Beach camera](https://webcoos.org/cameras/san_elijo/) | Direct live HLS from the lifeguard tower with a close view of breaking waves. |
| `stinson` | [WebCOOS Stinson Beach northwest camera](https://webcoos.org/cameras/stinson/) | Direct live HLS looking along the beach and across the surf zone. |
| `santa-cruz-main` | [WebCOOS Santa Cruz Wharf camera](https://webcoos.org/cameras/santacruzwharf) | Direct live HLS looking toward Main Beach and the Boardwalk. |
| `capitola` | [WebCOOS Capitola Wharf camera](https://webcoos.org/cameras/capitola_wharf/) | Direct live HLS looking across the shore break. |
| `carpinteria` | [WebCOOS Carpinteria State Beach camera](https://webcoos.org/cameras/carpinteria/) | Direct live HLS with a view of waves breaking along the coast. |
| `crescent-beach` | [WebCOOS Crescent City camera](https://webcoos.org/cameras/crescent_city/) | Direct live HLS looking across Crescent Beach. |
| `manhattan-beach` | [The Surfers View El Porto camera](https://thesurfersview.com/live-cams/california/el-porto-beach-cam-and-surf-report/) · [YouTube livestream](https://www.youtube.com/watch?v=tBEIYdw1HeM) | Scheduled capture uses a fresh JPEG from the camera operator and assesses it as a still. Use `--youtube` with yt-dlp installed to capture the YouTube feed locally. |
| `santa-monica` | [Explore.org Santa Monica Beach and Pier](https://explore.org/livecams/santa-monica-beach) · [YouTube livestream](https://www.youtube.com/watch?v=v97JpT3ZA0w) | Live clip capture with yt-dlp. |
| `huntington-beach-pier` | [City of Huntington Beach YouTube livestream](https://www.youtube.com/watch?v=mhQjsLBfOoY) | Live clip capture with yt-dlp. |
| `fistral` | [Seaspray Cafe via Aspects Holidays](https://www.aspects-holidays.co.uk/webcams/newquay) | Uses the public webcam player. |
| `porthmeor` | [Aspects Holidays Porthmeor webcam](https://www.aspects-holidays.co.uk/st-ives-porthmeor-webcam) | Public webcam player overlooking the beach at St Ives. |
| `polzeath` | [Polzeath Beach House webcam](https://polzeathbeachhouse.co.uk/webcam/) | Direct live HLS across Hayle Bay. |
| `crooklets` | [Crooklets Beach, Bude](https://www.aspects-holidays.co.uk/webcams/bude) | Scheduled clip capture |
| `gwithian` | [Gwithian](https://www.sunset-surf.com/gwithian-webcam/) | Scheduled still capture |
| `hayle` | [Hayle Beach](https://www.camsecure.co.uk/hayle_webcam.html) | Scheduled clip capture |
| `mawgan-porth` | [Mawgan Porth](https://www.camsecure.co.uk/mawgan%20porth%20surf%20webcam.html) | Scheduled clip capture |
| `watergate-bay` | [Watergate Bay](https://www.watergatebay.co.uk/webcam/) | Scheduled still capture |
| `porthtowan` | [Porthtowan](https://www.blue-bar.co.uk/webcam/) | Scheduled still capture |

Gwithian, Watergate Bay and Porthtowan use Playwright with Chrome to sample the playing video on the public webcam page. Low-detail frames are skipped. Still assessments use one image and do not infer motion.

For another camera, set `CAMERA_URL` to a direct HTTPS video URL for the selected beach. This also overrides a built-in feed.

## Run on GitHub Actions

Push to your OpenAI demo repository and select **GitHub Actions** under **Settings → Pages → Source**. In **Settings → Secrets and variables → Actions**, configure the OpenAI key and these optional capture settings.

| Kind | Name | Value |
| --- | --- | --- |
| Variable | `BEACH_ID` | Default capture beach and the beach to which a scheduled `CAMERA_URL` override applies |
| Variable | `CAPTURE_BEACHES` | Space-separated California IDs for the hourly California slots, up to ten |
| Variable | `UK_CAPTURE_BEACHES` | Space-separated Cornwall IDs for the hourly Cornwall slots, up to ten |
| Secret | `OPENAI_API_KEY` | OpenAI project API key |
| Variable | `OPENAI_MODEL` | Optional vision model that supports structured output. Defaults to `gpt-5.4-mini`. |
| Secret | `CAMERA_URL` | Optional direct HTTPS stream override for the selected beach |
| Variable | `CAPTURE_ENABLED` | Set `true` to enable both regions’ hourly capture windows |

Under **Actions → Publish First Break**, choose **deploy** to publish the latest reports or **capture-and-process** to refresh them first. Enter a beach ID for a single capture, or leave it blank for the configured California list.

GitHub Actions captures and assesses on the runner, then commits the latest public report and preview per beach. Raw clips and text sidecars live in temporary runner storage. Pages publishes the static site, report JSON and preview JPEGs.

## Compare cost and setup

The first La Jolla Shores clip used 2,272 input tokens and 69 output tokens with `gpt-5.4-mini-2026-03-17`. At standard rates of $0.75 per million input tokens, $0.075 per million cached input tokens and $4.50 per million output tokens, its estimated API cost was $0.0020. The Responses API returns those token counts for each completed assessment, and the processor records them in the text file and Actions log. [OpenAI API pricing](https://developers.openai.com/api/docs/pricing)

For a fair comparison, use the same source clip, record the time from capture to assessment and compare the content and cost. OpenAI receives five frames sampled from the clip, so the model may miss events between frames. Both the local and hosted pipelines use the OpenAI key. See the [original media pilot](pilot/README.md) for the earlier comparison.
