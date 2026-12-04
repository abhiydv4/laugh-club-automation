# Laugh Club Automation

Automated photographic meme generation and Facebook Page publishing for Laugh Club.

## What it does

- Uses Gemini to write an original, clean meme setup, caption, and photo-search phrase for a US audience.
- Retrieves a real photograph from Pixabay using the Pixabay API.
- Creates a classic photo-meme layout: a clear white caption strip above the real photograph.
- Publishes the image and caption to the configured Facebook Page.
- Runs five times daily at 9 AM, 12 PM, 3 PM, 6 PM, and 9 PM US Eastern Time.
- Can also be started manually from the GitHub Actions tab.

## Required GitHub Actions secrets

Add these under **Settings → Secrets and variables → Actions → New repository secret**:

| Secret | Value |
|---|---|
| `GEMINI_API_KEY` | API key created in Google AI Studio |
| `PIXABAY_API_KEY` | Your Pixabay API key |
| `FACEBOOK_PAGE_ID` | Numeric ID of the Laugh Club Facebook Page |
| `FACEBOOK_PAGE_ACCESS_TOKEN` | Page access token with permission to create Page content |

Never commit tokens or API keys to this repository or paste them into issues or chat.

## Image source and cost

The image source is Pixabay's photo API, not a paid image-generation API. Pixabay API access is subject to its current terms, rate limits, and usage restrictions. Do not hotlink Pixabay image URLs in posts; this workflow downloads the selected photo and uploads the resulting meme image to Facebook. Check Pixabay's current API terms before commercial use.

## Gemini API

The default text model is `gemini-3.1-flash-lite`. API access and free-tier quotas are separate from a Gemini Pro app subscription. Check current availability and quotas in Google AI Studio before relying on scheduled runs.

## Facebook permissions

The Meta app/token flow must provide a Page access token for a person who can create content on the Page. The Page publishing endpoint requires the appropriate Page permissions. Meta may require app review or additional setup depending on the app and its mode.

## Run it

1. Add all four repository secrets above.
2. Open **Actions** in this repository.
3. Select **Laugh Club Daily Meme Publisher**.
4. Choose **Run workflow** to test one post.

Do not run the manual test until all four secrets are configured. A successful workflow run should show a Facebook photo ID in its logs.

## Notes

- Scheduled posts run at 9 AM, 12 PM, 3 PM, 6 PM, and 9 PM US Eastern Time.
- This workflow publishes one image post each time it runs, for five scheduled posts per day.
- Organic reach by country is not guaranteed by scheduling. The content prompt is written for a US audience, but Facebook decides distribution.
- Scheduled workflows run from the default branch. GitHub may disable scheduled workflows in public repositories after 60 days without repository activity.
- Free API quotas and GitHub usage limits can change. Monitor the Actions tab for failures.
