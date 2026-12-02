# LinkedIn DevOps Poster

A Python 3.11, standard-library-only GitHub Actions workflow that writes several DevOps / AIOps / cloud LinkedIn post options on demand and renders them into one HTML page. Each option has a designed 1080×1080 image card, a **Copy text** button and a **Download image (PNG)** button. You pick one and paste it into LinkedIn yourself; nothing is posted automatically, and no LinkedIn app or token is needed.

## Setup

1. Push this project to a **private** repository under your personal GitHub account.
2. Pick an AI provider with an OpenAI-compatible chat completions API (GitHub Models was retired on 30 July 2026). In **Settings → Secrets and variables → Actions** add:
   - Secret `AI_API_KEY`: the provider's API key.
   - Variable `AI_ENDPOINT`: the full chat completions URL.
   - Variable `MODEL`: the model name (for Azure, the deployment name).

   | Provider | `AI_ENDPOINT` | Example `MODEL` |
   |---|---|---|
   | Azure OpenAI / AI Foundry | `https://<resource>.openai.azure.com/openai/v1/chat/completions` | your deployment name |
   | Google Gemini (free tier) | `https://generativelanguage.googleapis.com/v1beta/openai/chat/completions` | `gemini-2.5-flash` |
   | OpenAI | `https://api.openai.com/v1/chat/completions` | `gpt-4o-mini` |

3. Optional variables `AUTHOR_NAME` and `AUTHOR_ROLE`: shown on the page and image cards.

## Use

1. **Actions → Generate LinkedIn post options → Run workflow**. Choose how many options (default 5) and optionally a topic. With a topic, every option covers it from a different angle; without one, about half the options summarise fresh articles from `feeds.txt` and the rest use random entries from `topics.txt`.
2. When the run finishes, download the `linkedin-post-options` artifact from the run page, unzip it and open `index.html` in a browser.
3. Pick an option, click **Copy text**, paste into LinkedIn, then attach the downloaded PNG. Check facts and the source link before posting.

To preview the layout without running the workflow: `python scripts/render.py samples/posts.json samples/linkedin-posts-sample.html`.

## Local tests

```sh
python -m unittest discover -s tests -v
```

No third-party Python packages are required.
