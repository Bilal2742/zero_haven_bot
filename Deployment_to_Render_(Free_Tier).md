
## Deployment to Render (Free Tier)

Render is an excellent, free platform for hosting Telegram bots. This is the recommended way to keep your bot running 24/7.

### Prerequisites

1.  **A GitHub Account:** You must upload your project files to a GitHub repository first.
2.  **A Render Account:** Sign up at [https://render.com/](https://render.com/).

### Deployment Steps

1.  **Upload to GitHub:**
    *   Initialize a git repository in your `zero_haven_bot` folder.
    *   Create a new repository on GitHub (e.g., `zero-haven-bot`).
    *   Push your local files (`bot.py`, `requirements.txt`, `Procfile`, `README.md`) to this GitHub repository.

2.  **Create a New Worker on Render:**
    *   Log in to your Render dashboard.
    *   Click **New** -> **Background Worker**.
    *   Select **Build and deploy from a Git repository**.
    *   Connect your GitHub account and select the repository you just created (`zero-haven-bot`).

3.  **Configure the Worker:**
    *   **Name:** `zero-haven-bot` (or any name you like)
    *   **Region:** Choose the region closest to you.
    *   **Branch:** `main` (or your primary branch)
    *   **Root Directory:** Leave blank.
    *   **Runtime:** `Python 3`
    *   **Build Command:** `pip install -r requirements.txt`
    *   **Start Command:** `python bot.py`
    *   **Plan:** Select the **Free** plan.

4.  **Add Environment Variables (CRITICAL STEP):**
    *   In the **Environment** section, click **Add Environment Variable** for each of the keys you obtained in the setup section.
    *   **You MUST add the following four variables:**
        | Key | Value |
        | :--- | :--- |
        | `TELEGRAM_BOT_TOKEN` | Your token from BotFather |
        | `GROQ_API_KEY` | Your key from Groq |
        | `OPENROUTER_API_KEY` | Your key from OpenRouter |
        | `BRAVE_SEARCH_API_KEY` | Your key from Brave Search API |

5.  **Deploy:**
    *   Click the **Create Background Worker** button.

Render will now pull your code, install the dependencies, and start the bot using `python bot.py`. Your bot will be running 24/7 without needing your computer's terminal to be open!

---
**Note on Free Tier:** The free tier on Render may spin down after a period of inactivity. This means the first message after a long break might take a few seconds longer as the service wakes up. This is a small trade-off for a completely free 24/7 service.
