# Laugh Club Automation

Automated meme-text generation, graphic rendering, and Facebook Page publishing for Laugh Club.

## What it does

- Generates one original, clean meme concept and caption per run with the Gemini API.
- Renders a square 1080×1080 meme graphic locally with Pillow. This uses a branded template, not a paid image-generation API.
- Publishes the image and caption to the configured Facebook Page.
- Runs five times daily at 9 AM, 12 PM, 3 PM, 6 PM, and 9 PM US Eastern Time.
- Can also be started manually from the GitHub Actions tab.

## Required GitHub Actions secrets

Add these under **Settings → Secrets and variables → Actions → New repository secret**:

| Secret | Value |
|---|---|
| `GEMINI_API_KEY` | API key created in Google AI Studio |
| `FACEBOOK_PAGE_ID` | Numeric ID of the Laugh Club Facebook Page |
| `FACEBOOK_PAGE_ACCESS_TOKEN` | Page access token with permission to create Page content |

Never commit tokens or API keys to this repository or paste them into issues or chat.

## Gemini API

The default model is `gemini-3.1-flash-lite`. API access and free-tier quotas are separate from a Gemini Pro app subscription. Check current availability and quotas in Google AI Studio before relying on scheduled runs.

## Facebook permissions

The Meta app/token flow must provide a Page access token for a person who can create content on the Page. The Page publishing endpoint requires the appropriate Page permissions, including `pages_manage_posts`, `pages_read_engagement`, and `pages_show_list`. Meta may require app review or additional setup depending on the app and its mode.

## Run it

1. Add the three repository secrets above.
2. Open **Actions** in this repository.
3. Select **Laugh Club Daily Meme Publisher**.
4. Choose **Run workflow** to test one post.

Do not run the manual test until all three secrets are configured. A successful workflow run should show a Facebook photo ID in its logs.

## Notes

- The scheduled times use the `America/New_York` timezone, so daylight-saving changes are handled by GitHub Actions.
- This workflow publishes one image post each time it runs, for five scheduled posts per day.
- Organic reach by country is not guaranteed by scheduling. The content prompt is written for a US audience, but Facebook decides distribution.
- Scheduled workflows run from the default branch. GitHub may disable scheduled workflows in public repositories after 60 days without repository activity.
- Free API quotas and GitHub usage limits can change. Monitor the Actions tab for failures.
