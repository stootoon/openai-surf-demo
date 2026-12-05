# Project goals

Build a small open-source demonstration of Viso.ai computer vision that gives beginner surfers experimental recommendations based on publicly accessible beach webcams. Feature prominent Viso.ai attribution and a configurable affiliate link. Clearly label mock results and explain that recommendations are not safety assessments.

## Constraints

- Target zero or near-zero running costs and stay within five Viso hackathon credits per day.
- Start with three Cornwall beaches and aim for three refreshes per day.
- Use static HTML, CSS and JavaScript, Leaflet, and OpenStreetMap. Host on GitHub Pages.
- Use a Python capture and analysis script and GitHub Actions to update the latest recommendations in JSON. Keep credentials in GitHub Secrets.
- Keep dependencies minimal. No dedicated backend, database, accounts, or payments.

## Implementation plan

1. Build the responsive frontend with a map, beach details, and explicitly labelled mock JSON.
2. Verify Viso's documented API, authentication, automation support, and billing. Compare single stills, successive frames in a composite, and video for both credit cost and analytical value. Never assume an endpoint or billing unit.
3. Select a publicly accessible feed for the short-clip pilot. Verify that it can supply usable clips without a login or access workaround. Keep source clips out of the published site.
4. Implement the Python pipeline only after those checks. Preserve the last successful result on failure. Fit processing and retries within the daily credit budget. Three beaches at three refreshes would require nine analyses per day if each beach is processed separately.
5. Configure scheduled GitHub Actions and GitHub Pages deployment once the pipeline and credit budget are verified.

The mock frontend is complete. The next milestone is a one-beach trial with a reliable public feed and a supported Viso automation route.
