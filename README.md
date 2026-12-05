# First Break

A static Cornwall surf demo for beginner surfers. This version uses explicitly labelled mock recommendations for Gwithian, Perranporth and Fistral. It makes no webcam or Viso analysis requests.

Run from the repository root with `python3 -m http.server 8000` and visit `http://localhost:8000`. Leaflet and OpenStreetMap tiles require internet access. The beach list still works if the map library is unavailable.

Edit `recommendations.json` to change the sample results. Set `affiliateUrl` in `app.js` to an approved HTTPS referral URL to enable the sponsored link and disclosure. The default link goes to Viso.ai.

The static files use relative paths for GitHub Pages project sites. See [AGENTS.md](AGENTS.md) for the implementation plan.

## Viso Now research

Checked 2 December 2026. The project assumes five hackathon credits per day. The [event listing](https://luma.com/4je68w8f) confirms attendee credits but gives no renewal, expiry, monthly cap, or connector entitlements. The public Free plan resets its daily allocation at midnight UTC and caps it at 30 credits per month. Check the hackathon workspace's **Plans & credits** screen and the offer terms before relying on either rule. Workspace usage is shared, and building or refining agents consumes credits too. [Viso credit documentation](https://docs.now.viso.ai/plans-and-credits) · [Public pricing](https://viso.ai/viso-now/pricing/)

### Automation and authentication

- Viso documents manual uploads and automatic processing from watched cloud folders, including Amazon S3. A scheduled GitHub Action could place short captures in a watched folder. This route adds external storage and requires verifying connector access and storage costs. [Media processing model](https://docs.now.viso.ai/media-processing-model) · [Input connectors](https://docs.now.viso.ai/input-connectors)
- The documented REST connector sends results **from Viso** via HTTPS POST. It supports Basic, Bearer, OAuth client credentials, or an API-key header for authenticating to the receiving service. The public docs reviewed have no verified inbound analysis endpoint, service credential issuance, or result-polling contract for the proposed Python client. [Viso webhook documentation](https://docs.now.viso.ai/webhook-api) · [Full Viso documentation](https://docs.now.viso.ai/llms-full.txt)
- A backend-free fallback worth testing is a custom outbound Viso webhook sent directly to GitHub's documented repository-dispatch endpoint. It depends on the hackathon workspace exposing the webhook, reliable triggers for every completed result, and a custom payload matching GitHub's format. A fine-grained token for this route needs repository Contents write permission. Validate and deduplicate results by item ID and reject stale results before publishing JSON. [Viso custom output messages](https://docs.now.viso.ai/custom-output-messages) · [GitHub repository dispatch](https://docs.github.com/en/rest/repos/repos#create-a-repository-dispatch-event)

### Media and budget

Viso gives the same estimated **0.2–1 credit** range for image and short-clip analysis. The examples for longer video start at **2 credits**. Viso lists a 5 MB image limit and a 200 MB video limit. The ranges are estimates. There is no published separate composite rate. [Viso credit documentation](https://docs.now.viso.ai/plans-and-credits)

| Format | What to test |
| --- | --- |
| One still | Baseline for visible breaking waves and whitewater. One moment gives little evidence of how conditions vary across sets. |
| Successive frames in one labelled composite | Compare visible changes over several moments. Check whether smaller panels obscure wave detail or the agent misreads frame order. |
| Short clip | Check whether motion and the sequence of breakers improve the recommendation enough to justify the measured cost. |

Nine separate runs per day would cost an estimated **1.8–9 credits/day**, or **54–270 credits over 30 days**. If one image containing three beach views can reliably return three distinct results in one analysis, three runs per day would cost an estimated **0.6–3 credits/day**, or **18–90 credits over 30 days**. With a 30-credit monthly cap, that combined approach would need to average **at most 0.33 credits per run** over a 30-day month, before spending any credits on setup or retries.

For a controlled comparison, use one owned or permissioned recording. Test a still, a chronological composite, and a short clip from the same interval with the same prompt and AI mode. Record the actual charge shown by Viso and whether the output is grounded in visible details. Test a three-beach composite separately for beach mix-ups and per-beach output. [Vision agents](https://docs.now.viso.ai/vision-agents)

One five-second surf webcam clip was processed at **1 credit**. At that measured rate, three refreshes at one beach or one refresh at each of three beaches would use **3 credits/day**. Three refreshes at each beach would use **9 credits/day**. These projections exclude setup and retries and assume the same per-clip charge. The hackathon monthly allowance remains unverified. [Pilot follow-up](pilot/README.md#surf-webcam-follow-up)

## Webcam shortlist

| Beach | Public viewing page | Capture notes |
| --- | --- | --- |
| Gwithian | [Sunset Surf](https://www.sunset-surf.com/gwithian-webcam/) | The page embeds a Surfline player. Excluded from automatic capture under Surfline's published restrictions. |
| Perranporth | [The Watering Hole](https://thewateringhole.co.uk/webcam/) | Public viewing page identified. A working short-clip source has yet to be verified. |
| Fistral | [The Headland](https://www.headlandhotel.co.uk/watch-the-waves/) | Embeds a Roundshot viewer. A working short-clip source has yet to be verified. |

The pilot will use a few seconds at a time from a public feed. The site will publish only text findings and timestamps. The Sunset Surf and Fistral Beach pages both embed Surfline players, whose [terms](https://www.surfline.com/terms-of-use) restrict automated access and extraction.

## Affiliate setup

Viso's [Referral Affiliate programme](https://viso.ai/partner-program/) supplies a tracked link after approval. Use that approved link for the commission-bearing referral in `app.js`. Viso also documents workspace credit referrals under [Plans & credits](https://docs.now.viso.ai/plans-and-credits).

## Media pilot results

The [pilot results](pilot/README.md#first-run-results) document the first Manly Beach comparison. The nine-second video returned assessments for all three skill levels. The still gave a limited beginner assessment, and the composite returned insufficient visible evidence. A subsequent five-second webcam clip processed successfully for 1 credit. Assessment accuracy and repeatable per-clip pricing remain unverified. The Cornwall demo continues to use mock data.

## Connect the one-beach pilot

The two GitHub Actions workflows cover capture and publication separately. The Pages workflow publishes only the four static frontend files. It runs on pushes to `main`, manual dispatch, and valid Viso results.

1. Push this project to a GitHub repository with `main` as its default branch. Set **Settings → Pages → Source** to **GitHub Actions**, then run **Publish First Break** from the Actions tab to publish the mock site.
2. Create a private Drive folder for incoming clips and select it in Viso's Google Drive input connector. Attach that connector to the vision agent.
3. Give the agent the four exact tags `favourable`, `mixed`, `unfavourable`, and `insufficient_evidence`. Ask it to assign exactly one per clip and write a short plain-text summary limited to visible wave conditions. Route all four outcomes to the webhook, including insufficient evidence.
4. Configure the Viso webhook to POST JSON to `https://api.github.com/repos/OWNER/REPO/dispatches`. Select **Bearer Token** and enter a fine-grained GitHub token restricted to this repository with **Contents: write**. Set `Accept: application/vnd.github+json` in **Additional headers**. The token lives in the Viso connector. [GitHub dispatch endpoint](https://docs.github.com/en/rest/repos/repos#create-a-repository-dispatch-event)
5. Ask Viso Agent in chat to use the following custom webhook body, using the documented filename, tags and AI summary variables. The rendered tags must be a JSON array and the summary a JSON-escaped string. [Viso custom output messages](https://docs.now.viso.ai/custom-output-messages)

   ```json
   {
     "event_type": "viso_result",
     "client_payload": {
       "filename": "perranporth_20261205T120000Z.mp4",
       "tags": ["insufficient_evidence"],
       "summary": "Spray obscures the breaking waves."
     }
   }
   ```

   Map those example values to `{{file.name}}`, `{{item.tags}}`, and `{{ai.summary}}`. Configure the body on the agent. **Advanced JSON** in the webhook connector configures request headers. [Viso webhook docs](https://docs.now.viso.ai/webhook-api)

6. Upload one five-second clip to Drive. Use the exact filename pattern `BEACH-ID_YYYYMMDDTHHMMSSZ.mp4` with its UTC capture time and an existing beach ID. A valid result updates that beach and deploys the site. Older or duplicate capture timestamps preserve the current entry. The map displays the webcam capture time and labels other beaches as mock until their first result arrives.

### Enable scheduled capture

Set these in **Settings → Secrets and variables → Actions** after the manual upload succeeds.

| Kind | Name | Value |
| --- | --- | --- |
| Variable | `BEACH_ID` | `gwithian`, `perranporth`, or `fistral` |
| Variable | `DRIVE_FOLDER_ID` | ID of the folder watched by Viso |
| Secret | `CAMERA_URL` | Direct public HTTPS video URL readable by FFmpeg |
| Secret | `DRIVE_CLIENT_ID` | Google OAuth client ID for the uploader |
| Secret | `DRIVE_CLIENT_SECRET` | Google OAuth client secret |
| Secret | `DRIVE_REFRESH_TOKEN` | Offline refresh token for the account with upload access to the folder |
| Variable | `CAPTURE_ENABLED` | `true` to enable uploads |

The uploader uses the Google Drive API with user OAuth. Its credential is separate from the Google OAuth connection inside Viso. If using the limited `drive.file` scope, grant the uploader app access to the watched folder as well. For a durable schedule, use an OAuth configuration whose refresh token will survive beyond Google's seven-day Testing expiry. [Google access scopes](https://developers.google.com/workspace/drive/api/guides/api-specific-auth) · [Google OAuth token expiration](https://developers.google.com/identity/protocols/oauth2#expiration)

The schedule runs once at 09:13, 12:13 and 15:13 UTC. It uploads at most one clip per slot with the scheduled uploader. Three successful imports at the observed rate of 1 credit per clip use 3 credits. Manual imports and any changes to the agent's charge count separately.

### If Viso's connection test rejects the GitHub URL

Use the [relay](relay/worker.mjs) as the Viso webhook endpoint. It acknowledges authenticated connection probes and forwards completed results to GitHub in the dispatch format, including results from Viso's default webhook body. Configure the agent to attach exactly one of the four surf suitability tags and send all four outcomes.

Deploy the Worker from `relay/` using Wrangler and add the two credentials as [Cloudflare Worker secrets](https://developers.cloudflare.com/workers/configuration/secrets/):

- `VISO_WEBHOOK_SECRET` is a random secret generated for this connector.
- `GITHUB_DISPATCH_TOKEN` is a fresh fine-grained token for `stootoon/viso-surf-demo` with Contents write access.

In Viso, paste the deployed Worker URL as **Endpoint URL**, choose **Bearer Token**, and enter the value of `VISO_WEBHOOK_SECRET`. Use JSON and leave additional headers empty. Save and test, then attach the connector to the vision agent and upload a correctly named clip to the watched Drive folder.
