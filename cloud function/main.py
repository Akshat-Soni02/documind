import os
import json
import logging
import hmac
import hashlib
from typing import Tuple

from google.cloud import pubsub_v1
import functions_framework

# --- Configuration ---
# Initialize clients outside of the function for better performance.
# This is a "cold start" optimization.
try:
    GCP_PROJECT_ID = os.environ['GCP_PROJECT_ID']
    PUB_SUB_TOPIC_ID = os.environ['PUB_SUB_TOPIC_ID']
    
    publisher = pubsub_v1.PublisherClient()
    topic_path = publisher.topic_path(GCP_PROJECT_ID, PUB_SUB_TOPIC_ID)
except KeyError as e:
    logging.critical(f"FATAL: Missing required environment variable: {e.name}")
    publisher = None  # Prevent further operations
    topic_path = None

# Secret keys for webhook validation. Fetch from environment variables.
# NEVER hardcode secrets in your code.
GITHUB_WEBHOOK_SECRET = os.environ.get('GITHUB_WEBHOOK_SECRET')
GITLAB_WEBHOOK_TOKEN = os.environ.get('GITLAB_WEBHOOK_TOKEN')


def _verify_github_signature(request) -> bool:
    """
    Verifies that the request is a genuine webhook from GitHub.

    Args:
        request: The Flask request object from the Cloud Function.

    Returns:
        True if the signature is valid, False otherwise.
    """
    if not GITHUB_WEBHOOK_SECRET:
        logging.error("GitHub secret is not configured; cannot validate signature.")
        return False

    signature_header = request.headers.get('X-Hub-Signature-256')
    if not signature_header:
        logging.warning("GitHub request missing X-Hub-Signature-256 header.")
        return False

    # The signature is in the format 'sha256=...'. We need the hex digest part.
    try:
        hash_algorithm, signature_hex = signature_header.split('=', 1)
        if hash_algorithm != 'sha256':
            logging.warning(f"Unsupported hash algorithm used: {hash_algorithm}")
            return False
    except ValueError:
        logging.warning("Invalid format for signature header.")
        return False

    # The signature is calculated on the raw request body (bytes).
    request_body = request.get_data()
    
    # Compute the expected signature
    mac = hmac.new(GITHUB_WEBHOOK_SECRET.encode('utf-8'), msg=request_body, digestmod=hashlib.sha256)
    expected_signature = mac.hexdigest()

    # Use hmac.compare_digest for a timing-safe comparison
    if hmac.compare_digest(expected_signature, signature_hex):
        logging.info("GitHub signature verified successfully.")
        return True
    else:
        logging.error("GitHub signature validation failed.")
        return False


def _verify_gitlab_token(request) -> bool:
    """
    Verifies that the request contains the correct GitLab secret token.

    Args:
        request: The Flask request object from the Cloud Function.

    Returns:
        True if the token is valid, False otherwise.
    """
    if not GITLAB_WEBHOOK_TOKEN:
        logging.error("GitLab token is not configured; cannot validate request.")
        return False
        
    token_header = request.headers.get('X-Gitlab-Token')
    if not token_header:
        logging.warning("GitLab request missing X-Gitlab-Token header.")
        return False
        
    # Timing-safe comparison is good practice even for simple tokens
    if hmac.compare_digest(token_header, GITLAB_WEBHOOK_TOKEN):
        logging.info("GitLab token verified successfully.")
        return True
    else:
        logging.error("GitLab token validation failed.")
        return False


@functions_framework.http
def secure_webhook_processor(request) -> Tuple[str, int]:
    """
    An HTTP Cloud Function that receives webhooks from GitHub or GitLab,
    validates their signature/token, enriches the payload, and publishes
    to a Pub/Sub topic.

    Args:
        request (flask.Request): The request object.
        <https://flask.palletsprojects.com/en/1.1.x/api/#incoming-request-data>

    Returns:
        A tuple containing a response message and an HTTP status code.
    """
    # --- Pre-flight Checks ---
    if not publisher or not topic_path:
        logging.critical("Function is not configured correctly. Check environment variables.")
        return "Internal Server Error: Configuration missing", 500

    if request.method != 'POST':
        logging.warning(f"Received non-POST request method: {request.method}")
        return "Method Not Allowed", 405

    # --- Security Validation ---
    github_event = request.headers.get('X-GitHub-Event')
    gitlab_event = request.headers.get('X-Gitlab-Event')
    
    if github_event:
        source_system = "GitHub"
        event_type = github_event
        if not _verify_github_signature(request):
            return "Unauthorized: Invalid signature", 401
    elif gitlab_event:
        source_system = "GitLab"
        event_type = gitlab_event
        if not _verify_gitlab_token(request):
            return "Unauthorized: Invalid token", 401
    else:
        logging.warning("Received a request with no identifying GitHub or GitLab headers.")
        return "Bad Request: Missing webhook headers", 400

    # --- Payload Processing ---
    try:
        payload = request.get_json()
        if not isinstance(payload, dict):
            logging.error("Payload is not a valid JSON object.")
            return "Bad Request: Expected a JSON object payload", 400

        # Enrich the payload with the event type from the header
        payload['event_source'] = source_system
        payload['event_type_header'] = event_type
        
        message_json = json.dumps(payload)
        message_bytes = message_json.encode('utf-8')

    except Exception as e:
        logging.error(f"Error processing JSON payload: {e}")
        return "Bad Request: Invalid JSON format", 400

    # --- Publish to Pub/Sub ---
    try:
        publish_future = publisher.publish(topic_path, data=message_bytes)
        # block until the message is published.
        publish_future.result(timeout=10)
        logging.info(f"Successfully published {source_system} event '{event_type}' to {topic_path}.")
        return "Webhook processed successfully", 200

    except Exception as e:
        logging.error(f"Error publishing message to Pub/Sub: {e}")
        return "Internal Server Error", 500