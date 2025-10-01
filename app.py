import base64
import json
from flask import Flask, request
import logging
from packages.logger import logger_setup

app = Flask(__name__)

# --- Main Pub/Sub Push Endpoint ---

@app.route('/workflow-call', methods=['POST'])
def workflow_call():
    """
    Receives and processes Pub/Sub push messages, routing them to the
    correct handler based on the embedded event type.
    
    Returns a 200 OK status to acknowledge the message, or a non-200
    status if the message processing fails and should be retried.
    """

    logger = logger_setup('DocuMind_Server', log_level=logging.DEBUG, log_file='logs/local.log')

    envelope = request.get_json()
    if not envelope or 'message' not in envelope:
        logger.error("Received an invalid Pub/Sub message format.")
        return 'Invalid Pub/Sub message format', 400
        
    try:
        message_data = envelope['message']['data']
        message_payload_str = base64.b64decode(message_data).decode('utf-8')
        payload_json = json.loads(message_payload_str)

        

        # Acknowledge the message by returning a 200 status code.
        # This tells Pub/Sub that the message has been successfully processed.
        return 'OK', 200

    except json.JSONDecodeError as e:
        logger.error(f"Could not decode JSON from message payload: {e}")
        return "Invalid JSON payload", 400
    except Exception as e:
        logger.error(f"An unexpected error occurred while processing message: {e}")
        # Pub/Sub will attempt to redeliver the message.
        return 'Internal Server Error', 500


@app.route('/gitlab/push', methods=['POST']) 
def inspect_gitlab_event():
    print("gitlab hit")
    payload = request.get_json()  # <-- note the parentheses
    print(payload)
    return '', 200

@app.route('/github/push', methods=['POST']) 
def inspect_github_event():
    print("github hit")
    payload = request.get_json()  # <-- note the parentheses
    print(payload)
    return '', 200

@app.route('/health', methods=['GET'])
def health_check():
    print("health hit")
    return 'OK', 200

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080)