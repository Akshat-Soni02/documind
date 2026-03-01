import base64
import json
import os
import logging
from concurrent.futures import ThreadPoolExecutor
from flask import Flask, request

from config import Config
from banners import BANNERS
from packages.logger import logger_setup
from packages.db.db import db

# Import Blueprints
from packages.db.routes.repo_routes import repo_bp
from packages.db.routes.git_routes import git_tools_bp
from packages.db.routes.vector_routes import vector_tools_bp
from packages.db.routes.auth_routes import auth_bp

# Import heavy business logic
from services.event_handler.main import event_handler

app = Flask(__name__)
app.config.from_object(Config)

# Shared thread pool for async events
executor = ThreadPoolExecutor(max_workers=10)

# Logger initialization
logger = logger_setup('DocuMind_Server', log_level=logging.DEBUG, log_file='logs/local.log')

# Database Initialization
db.init_app(app)

# Register Blueprints
app.register_blueprint(repo_bp)
app.register_blueprint(git_tools_bp)
app.register_blueprint(vector_tools_bp)
app.register_blueprint(auth_bp)

@app.route('/health', methods=['GET'])
def health_check():
    return 'OK', 200

def process_event_async(event: dict) -> None:
    """Processes Pub/Sub event in the background."""
    try:
        with app.app_context():
            event_handler(event)
        logger.info(BANNERS["WORKFLOW_SUCCESS"])
    except Exception as e:
        logger.error(f"Error processing event asynchronously: {e}")

@app.route('/workflow-call', methods=['POST'])
def workflow_call():
    """
    Receives and processes Pub/Sub push messages, routing them to the
    correct handler based on the embedded event type.
    
    Returns a 200 OK status to acknowledge the message, or a non-200
    status if the message processing fails and should be retried.
    """

    logger.info(f"Recieved a message from Pub/Sub, running workflow")

    envelope = request.get_json()
    if not envelope or 'message' not in envelope:
        return 'Invalid Pub/Sub message format', 400
    
    message_data = envelope['message']['data']
    try:
        message_payload_str = base64.b64decode(message_data).decode('utf-8')
        event = json.loads(message_payload_str)
        
        # Dispatch to background executor
        executor.submit(process_event_async, event)
        return 'OK', 200
    except Exception as e:
        logger.error(f"Failed to decode message: {e}")
        return 'Invalid payload', 400

def init_db():
    """Graceful database initialization."""
    try:
        with app.app_context():
            db.create_all()
            logger.info("Database schemas initialized.")
    except Exception as e:
        logger.warning(f"Could not connect to database on startup (Check your DB_CONNECTION_URI): {e}")

if __name__ == '__main__':
    # Ensure local storage exists
    os.makedirs(Config.REPOS_BASE_DIR, exist_ok=True)
    
    # Run DB init only if running locally (not imported)
    init_db()
    
    logger.info(BANNERS["DocuMind_Server"])
    logger.info(f"Server starting on {Config.HOST}:{Config.PORT}")
    app.run(host=Config.HOST, port=Config.PORT, debug=True)