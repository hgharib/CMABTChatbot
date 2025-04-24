import asyncio
import logging
import os
import signal
import sys

from dotenv import load_dotenv

from app import create_app
from app.services.guardrails_service import initialize_guardrails

# Load environment variables
load_dotenv()

# Create the application instance
app = create_app()


# Set up proper signal handling to exit cleanly
def signal_handler(sig, frame):
    logger.info("Shutting down gracefully...")
    # For Windows, properly close the event loop
    if sys.platform == "win32":
        try:
            # Get all running tasks
            pending = asyncio.all_tasks(asyncio.get_event_loop())
            for task in pending:
                task.cancel()
            sys.exit(0)
        except Exception as e:
            logger.warning(f"Error during shutdown: {e}")
            sys.exit(0)
    else:
        sys.exit(0)


signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

if __name__ == "__main__":
    # Set up logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )
    logger = logging.getLogger(__name__)
    logger.info("Flask app started")

    # Initialize NeMo Guardrails
    guardrails_initialized = initialize_guardrails()
    if guardrails_initialized:
        logger.info("NeMo Guardrails initialized")

        # Register custom actions
        from app.guardrails.actions import (
            get_company_info,
            get_container_info,
            get_vessel_info,
        )
        logger.info("Guardrail actions registered")
    else:
        logger.warning(
            "NeMo Guardrails initialization failed - falling back to Assistant API only"
        )

    # Handle Windows AsyncIO event loop policy to fix the overlapped future cancellation error
    if sys.platform == "win32":
        # Set event loop policy for Windows
        try:
            asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
            logger.info("Set Windows-specific event loop policy")
        except Exception as e:
            logger.warning(f"Failed to set Windows event loop policy: {e}")

    # Run the app
    port = int(os.getenv("PORT", 8000))
    app.run(host="0.0.0.0", port=port, threaded=True)
