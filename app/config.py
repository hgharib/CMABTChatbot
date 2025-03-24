
import sys
import os
from dotenv import load_dotenv
import logging
from pathlib import Path


def load_configurations(app):
    load_dotenv()
    # Log the environment variables for debugging
    logging.info("Loading environment variables...")
    
    # Check if OPENAI_API_KEY is set
    if not os.getenv("OPENAI_API_KEY"):
        logging.error("OPENAI_API_KEY is not set in the environment variables")
    else:
        logging.info("OPENAI_API_KEY is set")
    
    app.config["ACCESS_TOKEN"] = os.getenv("ACCESS_TOKEN")
    app.config["YOUR_PHONE_NUMBER"] = os.getenv("YOUR_PHONE_NUMBER")
    app.config["APP_ID"] = os.getenv("APP_ID")
    app.config["APP_SECRET"] = os.getenv("APP_SECRET")
    app.config["RECIPIENT_WAID"] = os.getenv("RECIPIENT_WAID")
    app.config["VERSION"] = os.getenv("VERSION")
    app.config["PHONE_NUMBER_ID"] = os.getenv("PHONE_NUMBER_ID")
    app.config["VERIFY_TOKEN"] = os.getenv("VERIFY_TOKEN")
    app.config["DB_USERNAME"] = os.getenv("DB_USERNAME")  # Database Username
    app.config["DB_PASSWORD"] = os.getenv("DB_PASSWORD")  # Database Password
    app.config["CF_CLIENT_ID"] = os.getenv("CF_CLIENT_ID")  # Cloudflare Client ID
    app.config["CF_CLIENT_SECRET"] = os.getenv("CF_CLIENT_SECRET")  # Cloudflare Client Secret
    
    # Guardrails configuration
    current_dir = Path(__file__).parent
    guardrails_dir = str(current_dir / "guardrails")
    app.config["GUARDRAILS_CONFIG_DIR"] = guardrails_dir
    
    # Log the guardrails path for debugging
    logging.info(f"Guardrails config directory: {guardrails_dir}")
    if os.path.exists(guardrails_dir):
        logging.info("Guardrails directory exists")
    else:
        logging.error(f"Guardrails directory does not exist at: {guardrails_dir}")


def configure_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        stream=sys.stdout,
    )
