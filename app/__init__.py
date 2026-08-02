from flask import Flask
import sys
import os

# Add the project root to the system path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.config import load_configurations, configure_logging
from app.views import webhook_blueprint  # ← Corrected this line
from app.api_chat import api_chat_blueprint

def create_app():
    app = Flask(__name__)

    # Load configurations and logging settings
    load_configurations(app)
    configure_logging()

    # Register your blueprints
    app.register_blueprint(webhook_blueprint)
    app.register_blueprint(api_chat_blueprint)

    return app
