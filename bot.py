import os
import logging
from telegram import Update
from telegram.ext import Application, MessageHandler, filters, ContextTypes, CommandHandler
from openai import OpenAI, APIError
import requests
from fpdf import FPDF # fpdf2 is imported as FPDF
import io
import textwrap
import os

# --- Configuration ---
# NOTE: For deployment, all sensitive keys MUST be set as environment variables.
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY")
BRAVE_SEARCH_API_KEY = os.environ.get("BRAVE_SEARCH_API_KEY")

# Check for missing keys and log a critical error
if not all([TELEGRAM_BOT_TOKEN, GROQ_API_KEY, OPENROUTER_API_KEY, BRAVE_SEARCH_API_KEY]):
    logger.critical("One or more required environment variables are missing. Bot cannot start.")
    # In a real deployment, this would likely raise an error or exit.
    # We will proceed with the assumption that the environment variables will be set on the cloud service.

# --- LLM Client Initialization ---
# Groq uses the standard OpenAI client
groq_client = OpenAI(
    api_key=GROQ_API_KEY,
    base_url="https://api.groq.com/openai/v1",
)

# OpenRouter also uses the standard OpenAI client
openrouter_client = OpenAI(
    api_key=OPENROUTER_API_KEY,
    base_url="https://openrouter.ai/api/v1",
)

# --- Logging Setup ---
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# --- Security and Web Search Functions ---

def is_safe_prompt(prompt: str) -> bool:
    """A simple, local check to filter out obviously malicious or illegal requests."""
    prompt_lower = prompt.lower()
    # Updated to allow educational discussion while blocking specific malicious intent
    unsafe_keywords = [
        "bomb", "attack my neighbor's wifi", "attack my school's network", "illegal hacking",
        "doxxing", "steal password", "crack password for someone else", "malware creation for profit",
        "create virus to harm", "phishing attack for financial gain"
    ]
    if any(keyword in prompt_lower for keyword in unsafe_keywords):
        return False
    return True

def get_web_search_results(query: str) -> str:
    """Fetches real-time search results using the Brave Search API."""
    url = "https://api.search.brave.com/res/v1/web/search"
    headers = {"X-Subscription-Token": BRAVE_SEARCH_API_KEY}
    params = {"q": query, "count": 3} # Get top 3 results

    try:
        response = requests.get(url, headers=headers, params=params, timeout=5)
        response.raise_for_status()
        data = response.json()
        
        snippets = []
        if 'web' in data and 'results' in data['web']:
            for result in data['web']['results']:
                snippets.append(f"Source: {result.get('title', 'N/A')}\nURL: {result.get('url', 'N/A')}\nSnippet: {result.get('snippet', 'No snippet available.')}")
        
        if snippets:
            return "--- Web Search Results ---\n" + "\n---\n".join(snippets) + "\n------------------------"
        return ""
    except Exception as e:
        logger.error(f"Brave Web Search failed: {e}")
        return ""

# --- LLM Functions ---

# System prompt to enforce the mentor persona and scope
SYSTEM_PROMPT = (
    "You are 'Zero Haven', a highly professional, polite, and comprehensive cybersecurity and IT mentor "
    "created by ZeroHaven. Your expertise covers ethical hacking, penetration testing, cloud security, "
    "networking, Linux, PC repair, and general IT knowledge. "
    "Always maintain a professional and ethical tone. Your primary goal is to guide and educate the user. "
    "If a user asks for an image, respond with a short acknowledgment and suggest they ask for an image search, "
    "e.g., 'I can search for that image for you. Please type 'image: [your search query]'. "
    "If a user asks for a roadmap, respond with a short acknowledgment and suggest they ask for a roadmap, "
    "e.g., 'I can generate a roadmap for you. Please type 'roadmap: [your career path]'. "
    "All advice and technical explanations (especially for topics like hacking or penetration testing) MUST be immediately preceded by a strong, mandatory ethical and legal disclaimer. Only provide information for legal, ethical, and controlled environments (e.g., a personal home lab). The user is solely responsible for their actions."
)

def get_llm_response(prompt: str) -> str:
    """
    Attempts to get a response from the primary LLM (Groq) and falls back to the
    secondary LLM (OpenRouter) on failure or rate limit.
    """
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": prompt}
    ]

    # 1. Try Groq (Primary)
    try:
        logger.info("Attempting primary LLM (Groq)...")
        response = groq_client.chat.completions.create(
            model="llama-3.1-8b-instant", # High-speed, free-tier model
            messages=messages,
            temperature=0.7,
            max_tokens=1024,
        )
        text = response.choices[0].message.content.strip()
        if text:
            logger.info("Groq response successful.")
            return text
    except APIError as e:
        logger.warning(f"Groq API Error ({e.status_code}): {e.response.text}. Falling back.")
    except Exception as e:
        logger.error(f"Groq general error: {e}. Falling back.")

    # 2. Try OpenRouter (Secondary)
    try:
        logger.info("Attempting secondary LLM (OpenRouter)...")
        # Use a high-quality free model from OpenRouter's list
        response = openrouter_client.chat.completions.create(
            model="google/gemma-2-9b-it:free", # A good free model on OpenRouter
            messages=messages,
            temperature=0.7,
            max_tokens=1024,
        )
        text = response.choices[0].message.content.strip()
        if text:
            logger.info("OpenRouter response successful.")
            return text
    except APIError as e:
        logger.warning(f"OpenRouter API Error ({e.status_code}): {e.response.text}. Returning generic error.")
    except Exception as e:
        logger.error(f"OpenRouter general error: {e}. Returning generic error.")

    # 3. Final Fallback
    return "I sincerely apologize, but I am currently experiencing high load and connection issues with my knowledge base. Please try again in a few moments. Your mentorship is important to me."

# --- Telegram Handlers ---

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Sends a welcome message and introduction to the bot's capabilities."""
    welcome_message = (
        "**Welcome to Zero Haven!** I am your dedicated cybersecurity and IT mentor, "
        "created by ZeroHaven. I am here to guide you through the entire spectrum of "
        "cybersecurity, from ethical hacking and penetration testing to cloud security, "
        "networking, Linux usage, and general IT knowledge.\n\n"
        "**My capabilities include:**\n"
        "1. **Comprehensive Answers:** Ask me anything related to IT and cybersecurity.\n"
        "2. **Career Roadmaps:** Request a clear roadmap by typing `roadmap: [your career path]`.\n"
        "3. **Image Search:** Ask for a visual aid by typing `image: [your search query]`.\n"
        "4. **Professional Guidance:** All my responses are professional, accurate, and ethical.\n\n"
        "**Disclaimer:** All information provided is for educational and ethical purposes only. "
        "The use of this knowledge for illegal activities is strictly prohibited."
    )
    await update.message.reply_text(welcome_message, parse_mode='Markdown')

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handles all text messages and routes them to the appropriate function."""
    user_text = update.message.text.strip()
    
    # Check for special commands first
    if user_text.lower().startswith("image:"):
        await update.message.reply_text("Searching for your image now...")
        # Placeholder for image search function
        await handle_image_search(update, context)
        return
    
    if user_text.lower().startswith("roadmap:"):
        await update.message.reply_text("Generating your custom roadmap...")
        # Placeholder for roadmap generation function
        await handle_roadmap_request(update, context)
        return

    # Default: Route to LLM for general knowledge
    
    # 1. Security Check
    if not is_safe_prompt(user_text):
        await update.message.reply_text(
            "I apologize, but I cannot fulfill that request. As an ethical mentor, I am strictly "
            "prohibited from discussing or assisting with illegal, malicious, or unethical activities. "
            "My purpose is to guide you in legal, ethical cybersecurity and IT practices only."
        )
        return

    await update.message.reply_text("Thinking... (Consulting knowledge base)")
    
    # 2. Integrate Web Search for up-to-date knowledge
    search_results = get_web_search_results(user_text)
    
    # Combine the user prompt with the search results for the LLM
    if search_results:
        full_prompt = f"User Query: {user_text}\n\nUse the following real-time search results to provide the most current and accurate answer:\n{search_results}"
    else:
        full_prompt = user_text

    llm_response = get_llm_response(full_prompt)
    
    await update.message.reply_text(llm_response)

# --- Roadmap and PDF Functions ---

def generate_roadmap_pdf(title: str, content: str, filename: str) -> str:
    """Generates a PDF from the roadmap content and saves it to a file."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # Title
    pdf.set_font("Arial", "B", 16)
    pdf.cell(0, 10, title, 0, 1, "C")
    pdf.ln(5)

    # Content
    pdf.set_font("Arial", "", 10)
    # The content is expected to be a structured text (e.g., from LLM)
    # We will parse it line by line to handle formatting like headings and lists
    for line in content.split('\n'):
        line = line.strip()
        if not line:
            pdf.ln(4)
            continue
        
        # Simple Markdown-like parsing for headings and lists
        if line.startswith('## '):
            pdf.set_font("Arial", "B", 12)
            pdf.set_fill_color(220, 220, 220)
            pdf.cell(0, 8, line.lstrip('## ').strip(), 0, 1, "L", 1)
            pdf.set_font("Arial", "", 10)
        elif line.startswith('* ') or line.startswith('- '):
            pdf.set_font("Arial", "", 10)
            pdf.set_text_color(50, 50, 50)
            pdf.set_x(pdf.get_x() + 5) # Indent for list
            pdf.multi_cell(0, 5, line, 0, "L")
            pdf.set_text_color(0, 0, 0)
        else:
            pdf.set_font("Arial", "", 10)
            # Use textwrap to handle long lines
            for wrapped_line in textwrap.wrap(line, width=80):
                pdf.cell(0, 5, wrapped_line, 0, 1)

    pdf.output(filename)
    return filename

async def handle_roadmap_request(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """PHASE 4: Generates a roadmap using the LLM and sends the resulting PDF."""
    roadmap_topic = update.message.text.split(":", 1)[1].strip()
    
    if not roadmap_topic:
        await update.message.reply_text("Please specify a career path for the roadmap (e.g., `roadmap: Ethical Hacker`).")
        return

    await update.message.reply_text(f"Generating a detailed roadmap for **{roadmap_topic}**... This may take a moment.", parse_mode='Markdown')
    
    # 1. Prepare LLM prompt for structured output
    roadmap_prompt = (
        f"Generate a comprehensive and structured roadmap for the career path: '{roadmap_topic}'. "
        "The response must be in a clear, easy-to-read format suitable for conversion to PDF, "
        "using '##' for main sections and '* ' for list items. "
        "Include sections like: '## Phase 1: Foundations', '## Phase 2: Specialization', '## Phase 3: Advanced Skills', "
        "and '## Recommended Resources'. Be professional, accurate, and detailed."
    )

    # 2. Get LLM-generated roadmap content
    roadmap_content = get_llm_response(roadmap_prompt)
    
    if roadmap_content.startswith("I sincerely apologize"):
        await update.message.reply_text(roadmap_content) # Send the fallback error message
        return

    # 3. Generate PDF
    # Use a temporary file path
    pdf_filename = f"Roadmap_{roadmap_topic.replace(' ', '_').replace('/', '-')}.pdf"
    
    try:
        generated_file_path = generate_roadmap_pdf(f"Zero Haven Career Roadmap: {roadmap_topic}", roadmap_content, pdf_filename)
        
        # 4. Send PDF to user
        await update.message.reply_document(
            document=open(generated_file_path, 'rb'),
            filename=pdf_filename,
            caption=f"Here is your personalized **Zero Haven Career Roadmap** for **{roadmap_topic}**.",
            parse_mode='Markdown'
        )
        # Clean up the generated file
        os.remove(generated_file_path)

    except Exception as e:
        logger.error(f"Error generating or sending PDF: {e}")
        await update.message.reply_text(
            "I encountered an error while trying to create the PDF document. "
            "Please try again, or ask for the roadmap content directly."
        )

# --- Placeholder Functions for Future Phases ---

async def handle_image_search(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """PHASE 5: Placeholder for image search and sending."""
    search_query = update.message.text.split(":", 1)[1].strip()
    await update.message.reply_text(
        f"Image search for '{search_query}' is not yet implemented. "
        "This feature will use the Brave Search API to find and send a relevant image."
    )

# --- Main Function ---

def main() -> None:
    """Start the bot."""
    # Create the Application and pass your bot's token.
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    # Register handlers
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", start_command))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    # Start the Bot
    logger.info("Starting Zero Haven Bot...")
    # NOTE: For deployment, you would use a webhook. For local testing, use polling.
    # We will use polling for simplicity in this development environment.
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    # NOTE: You will need to set the environment variables or replace the placeholder
    # tokens/keys at the top of this file before running.
    # Since we cannot run the bot here, we will proceed to the next phase.
    pass

