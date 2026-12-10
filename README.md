# First Break with OpenAI

A GitHub Pages surf demo for Cornwall and California. The map shows the latest assessment for each beach and labels mock data and beaches awaiting a clip. Beginner suitability determines the marker colour. The details show ratings for all three skill levels and a frame from the assessed clip when available. These experimental ratings describe visible surf conditions and are not safety assessments.

## Try one clip locally

Install Python 3.10+, FFmpeg and FFprobe. Set `OPENAI_API_KEY` in the shell. The OpenAI API call runs in Python and the browser only loads `recommendations.json`.

```sh
python3 scripts/process_drive.py --clip pilot/manly-clip.mp4
```

The Manly clip is the same asset used in the earlier comparison. The result includes the model version, token counts, and skill-level assessment. Each short clip is sampled into five chronological JPEGs for one Responses API call with structured output. The prompt asks for visible breakers, whitewater and chop, and lets the model return insufficient evidence separately for each skill. [Vision inputs](https://developers.openai.com/api/docs/guides/images-vision?api-mode=responses) · [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=responses)

## Run with Google Drive for desktop

Use an existing synced folder called `openai-surf-demo` for incoming clips and another called `openai-surf-proc` for completed clips. Set the two shell variables to their local paths.

```sh
python3 scripts/capture_to_drive.py --beach la-jolla-shores --output-dir "$SURF_INCOMING"
python3 scripts/process_drive.py --incoming-dir "$SURF_INCOMING" --processed-dir "$SURF_PROCESSED"
python3 -m http.server 8000
```

Open [the local demo](http://localhost:8000). If there is already a clip waiting in the incoming folder, start with the processor. It accepts MP4s named `BEACH-ID_YYYYMMDDTHHMMSSZ.mp4` using the actual UTC capture time. The processor writes a same-stem `.txt` containing a readable JSON assessment, saves the middle frame as a same-stem JPEG, updates the map data, then moves the original MP4 alongside both files. The default is up to three clips per run. Use `--limit 1` for a single paid trial. Run one processor at a time and use either desktop sync or the API workflow for a given folder pair.

## Webcam sources

Each scheduled run checks for a readable video stream before recording. It skips unavailable cameras and keeps their last published reports. The Cornwall map lists assessed feeds with a capture less than 24 hours old, so the last daylight report can remain visible overnight. A manual capture for a single beach reports a failed availability check as an error.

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
| `manhattan-beach` | [El Porto on YouTube](https://www.youtube.com/watch?v=tBEIYdw1HeM) | The capture script uses yt-dlp to resolve live video. Install yt-dlp for local capture. |
| `cowells` | [USGS Santa Cruz CoastCams](https://www.usgs.gov/centers/pcmsc/science/using-video-imagery-study-coastal-change-santa-cruz-beaches) | Public imagery. Clip capture needs a working video feed. |
| `fistral` | [Seaspray Cafe via Aspects Holidays](https://www.aspects-holidays.co.uk/webcams/newquay) | Uses the public webcam player. |
| `porthmeor` | [Aspects Holidays Porthmeor webcam](https://www.aspects-holidays.co.uk/st-ives-porthmeor-webcam) | Public webcam player overlooking the beach at St Ives. |
| `polzeath` | [Polzeath Beach House webcam](https://polzeathbeachhouse.co.uk/webcam/) | Direct live HLS across Hayle Bay. |

For another camera, set `CAMERA_URL` to a direct HTTPS video URL for the selected beach. This also overrides a built-in feed.

## Run on GitHub Actions

Push to your OpenAI demo repository and select **GitHub Actions** under **Settings → Pages → Source**. In **Settings → Secrets and variables → Actions**, add the following for the Drive API and analysis jobs.

| Kind | Name | Value |
| --- | --- | --- |
| Variable | `DRIVE_INCOMING_FOLDER_ID` | ID of `openai-surf-demo` |
| Variable | `DRIVE_PROCESSED_FOLDER_ID` | ID of `openai-surf-proc` |
| Variable | `BEACH_ID` | Default capture beach and the beach to which a scheduled `CAMERA_URL` override applies |
| Variable | `CAPTURE_BEACHES` | Space-separated California IDs for the hourly California slots, up to ten |
| Variable | `UK_CAPTURE_BEACHES` | Space-separated Cornwall IDs for the hourly Cornwall slots, up to ten |
| Secret | `DRIVE_CLIENT_ID` | Google OAuth client ID |
| Secret | `DRIVE_CLIENT_SECRET` | Google OAuth client secret |
| Secret | `DRIVE_REFRESH_TOKEN` | Offline refresh token with access to both folders and their clips |
| Secret | `OPENAI_API_KEY` | OpenAI project API key |
| Variable | `OPENAI_MODEL` | Optional vision model that supports structured output. Defaults to `gpt-5.4-mini`. |
| Secret | `CAMERA_URL` | Optional direct HTTPS stream override for the selected beach |
| Variable | `CAPTURE_ENABLED` | Set `true` to enable both regions’ hourly capture windows |

Enable the Google Drive API for the OAuth client. With `drive.file`, grant the app access to both folders and upload clips using the same OAuth app so they are visible to the processor. Files dropped in via other clients also need to be accessible to the OAuth app. [Google Drive scopes](https://developers.google.com/workspace/drive/api/guides/api-specific-auth)

Under **Actions → Publish First Break**, choose **deploy** to publish the site, **process** to assess clips already in Drive, or **capture-and-process** to capture fresh clips first. Enter a beach ID to run a single camera, or leave it blank to run the configured California list. Actions saves each assessment and its JPEG to Drive, commits the latest site data and frames, and then moves the clip. A retry can reuse an existing assessment linked to the source file ID. Older clips get text assessments without replacing newer map data. The Pages artifact contains the static site, the latest public assessment data and a single frame per assessed beach.

## Compare cost and setup

The first La Jolla Shores clip used 2,272 input tokens and 69 output tokens with `gpt-5.4-mini-2026-03-17`. At standard rates of $0.75 per million input tokens, $0.075 per million cached input tokens and $4.50 per million output tokens, its estimated API cost was $0.0020. The Responses API returns those token counts for each completed assessment, and the processor records them in the text file and Actions log. [OpenAI API pricing](https://developers.openai.com/api/docs/pricing)

For a fair comparison, use the same source clip, record the time from upload to assessment and compare the content and cost. OpenAI receives five frames sampled from the clip, so the model may miss events between frames. The Drive desktop route needs only the OpenAI key. The hosted route also needs Drive OAuth and Pages setup. See the [original media pilot](pilot/README.md) for the earlier comparison.
