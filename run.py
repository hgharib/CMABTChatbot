import logging

from app import create_app


app = create_app()

if __name__ == "__main__":
    logging.info("Flask app started")
    # Log the usage of improved memory and context management
    logging.info("Using ConversationSummaryBufferMemory for improved conversation handling")
    logging.info("Language persistence and container context tracking enabled")
    app.run(host="0.0.0.0", port=8000)
