# Viso Now media pilot

These three files show the same nine seconds at Manly Beach, Sydney, Australia. Use them to compare formats in Viso Now. The aerial viewpoint differs from the proposed Cornwall webcams, so repeat the comparison on an approved webcam sample before choosing a production format.

| File | Input |
| --- | --- |
| [manly-still.jpg](manly-still.jpg) | Middle frame, 4 seconds into the clip |
| [manly-composite.jpg](manly-composite.jpg) | Three frames arranged left to right at 0, 4 and 8 seconds |
| [manly-clip.mp4](manly-clip.mp4) | Nine-second silent clip starting 12 seconds into the source |

## Run the comparison

1. Check the remaining hackathon balance, expiry and available AI modes in the Viso Now workspace. Use the same lowest available mode for each run and keep the prompt constant.
2. Submit each file separately through the manual media upload in Viso Now. Include the source attribution below in the upload message. Use a fresh conversation for each input so results from earlier runs do not carry over.
3. After each run, record the operation's credit charge as shown in the response and compare the result against the actual media. The published ranges are estimates. Check remaining credits before submitting another file.
4. Compare whether the response describes the breaker line and whitewater accurately, limits claims about motion to the evidence available, and reports when it lacks enough evidence to recommend practice. A single scene can surface obvious differences. Confirm any promising format on more than one scene before setting a schedule.

Adapted from [Overhead view of waves on the shore](https://commons.wikimedia.org/wiki/File:Overhead_view_of_waves_on_the_shore.webm) by MGA Photography, licensed under [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). Adaptations include trimming, resizing, transcoding, extracting a frame and arranging three frames into a composite.

### Prompt

> Describe the visible breaking waves, whitewater and surface chop in this recorded sample. The input may be a still, a three-panel image of the same scene shown chronologically from left to right, or a short clip. Explain what the visible conditions suggest for beginner whitewater practice. Only describe changes over time when the input shows them, and never infer water depth, currents, exact wave heights, or safety from the imagery. If visibility or evidence is insufficient, say so. Return a JSON object with suitability (favourable, mixed, unfavourable, or insufficient_evidence), recommendation, explanation, and observations (a list of visible cues).

| Format | AI mode | Credits charged | Visible cues described accurately | Unsupported claims or missed cues |
| --- | --- | --- | --- | --- |
| Still | | | | |
| Composite | | | | |
| Clip | | | | |

## First run results

Recorded 5 December 2026 from the supplied Viso screenshots and operator notes.

| Format | Observed output |
| --- | --- |
| Still | Beginner recommendation was “caution”. Viso rated the top-down view as limited and reported insufficient evidence for intermediate and advanced surfers. |
| Composite | Viso marked the item “Needs review”, rated reliability low, and reported insufficient visible evidence for all skill levels. |
| Nine-second clip | Viso processed the clip, gave a beginner result of “caution”, and returned assessments for all three skill levels. It labelled the break “Reef/sandbar + shore break”. That label was not independently verified. |

The clip produced the most complete output on this sequence. All three inputs shared the same top-down viewpoint, and the screenshots do not establish the accuracy of the assessments, the AI mode, or the credits charged.

Lead with a short clip from a permissioned, shore-facing webcam for the next comparison. Keep the matching still as a control, hold the prompt and AI mode fixed, and capture the per-run charges. Ask Viso to describe visible breaker motion and whitewater, and to report insufficient evidence before assigning a suitability rating when the view is limited.

## Surf webcam follow-up

The operator confirmed that Viso processed a five-second surf webcam clip and charged **1 credit**. This was a separate run from the nine-second Manly clip. The webcam identity, AI mode, matched-still result, and output quality were not recorded.
