import base64
import json
from flask import Flask, request, jsonify

app = Flask(__name__)

# Pub/Sub Subscription
@app.route('/pubsub/push', methods=['POST'])
def pubsub_push_handler():
    """
    Receives and processes Pub/Sub push messages.
    
    Returns a 200 OK status to acknowledge the message, or a non-200
    status if the message should be retried.
    """
    
    envelope = request.get_json()
    if not envelope:
        # Bad request - Pub/Sub will retry
        return 'Invalid message format', 400
        
    # The message is wrapped in a 'message' object, and the data is base64 encoded
    try:
        message_data = envelope['message']
        data_encoded = message_data['data']
        
        message_payload = base64.b64decode(data_encoded).decode('utf-8')
        
        try:
            message_json = json.loads(message_payload)
            print(f"Received JSON Message: {message_json}")
        except json.JSONDecodeError:
            print(f"Received Plain Text Message: {message_payload}")

        print(f"doing work")
        
        print(f"Successfully processed message: {message_payload[:50]}...")

        # returning 200 to avoid retry      
        return 'OK', 200

    except Exception as e:
        print(f"Error processing Pub/Sub message: {e}")
        return 'Internal Server Error', 500
    
@app.route('/github/push', methods=['POST']) 
def inspect_github_event():
    payload = request.get_json()  # <-- note the parentheses
    print(payload)
    return '', 200


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080)