# Main application entry point
import logging
import os

from dotenv import load_dotenv

from app import create_app

# Load environment variables
load_dotenv()



# Create the application instance
app = create_app()

if __name__ == "__main__":
    # Set up logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )
    logger = logging.getLogger(__name__)
    logger.info("Flask app started")

    # Log the usage of improved memory and context management
    logger.info(
        "Using ConversationSummaryBufferMemory for improved conversation handling"
    )
    logger.info("Language persistence and container context tracking enabled")

    # Run the app
    port = int(os.getenv("PORT", 8000))
    app.run(host="0.0.0.0", port=port)
