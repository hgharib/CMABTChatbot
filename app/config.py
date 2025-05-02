import sys
import os
from dotenv import load_dotenv
import logging


def load_configurations(app):
    load_dotenv()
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
    app.config["CF_CLIENT_SECRET"] = os.getenv(
        "CF_CLIENT_SECRET"
    )  # Cloudflare Client Secret
    app.config["OPENAI_API_KEY"] = os.getenv("OPENAI_API_KEY")  # OpenAI API Key
    app.config["TRACKING_API_URL"] = os.getenv(
        "TRACKING_API_URL"
    )  # Container tracking API
    app.config["VESSEL_API_URL"] = os.getenv("VESSEL_API_URL")  # Vessel schedule API
    app.config["COMPANY_PDF_PATH"] = os.getenv("COMPANY_PDF_PATH")


def configure_logging():
    # Only log necessary information at INFO level or above
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        stream=sys.stdout,
    )

    # Reduce logging from external libraries
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("openai").setLevel(logging.WARNING)
    logging.getLogger("requests").setLevel(logging.WARNING)
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
