import asyncio
import logging
import signal
import sys

from app import create_app

# Create the application instance
app = create_app()


# Set up proper signal handling to exit cleanly
def signal_handler(sig, frame):
    if sys.platform == "win32":
        try:
            loop = asyncio.get_running_loop()
            pending = asyncio.all_tasks(loop)
            for task in pending:
                task.cancel()
            sys.exit(0)
        except RuntimeError:
            # No running loop, safe to exit
            sys.exit(0)
        except Exception as e:
            print(f"Error during shutdown: {e}")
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

    # Handle Windows AsyncIO event loop policy to fix the overlapped future cancellation error
    if sys.platform == "win32":
        # Set event loop policy for Windows
        try:
            asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
            # logger.info("Set Windows-specific event loop policy")
        except Exception as e:
            logger.warning(f"Failed to set Windows event loop policy: {e}")

    # Run the app
    app.run(host="0.0.0.0", port=8000, threaded=True)
