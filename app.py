import base64
import json
from flask import Flask, request, jsonify

# The Flask application instance
app = Flask(__name__)

# The endpoint configured in your Pub/Sub Subscription
# For example, if your service URL is 'https://my-service.run.app', 
# your full push endpoint would be 'https://my-service.run.app/pubsub/push'
@app.route('/pubsub/push', methods=['POST'])
def pubsub_push_handler():
    """
    Receives and processes Pub/Sub push messages.
    
    Returns a 200 OK status to acknowledge the message, or a non-200 
    status if the message should be retried.
    """
    
    # 1. Get the message envelope from the POST request
    envelope = request.get_json()
    if not envelope:
        # Bad request - Pub/Sub will retry
        return 'Invalid message format', 400
        
    # The message is wrapped in a 'message' object, and the data is base64 encoded
    # See Pub/Sub Push documentation for the exact payload structure
    try:
        message_data = envelope['message']
        data_encoded = message_data['data']
        
        # 2. Decode the message data (Pub/Sub sends data as base64-encoded bytes)
        message_payload = base64.b64decode(data_encoded).decode('utf-8')
        
        # Assuming the payload is JSON, otherwise treat it as a plain string
        try:
            message_json = json.loads(message_payload)
            print(f"Received JSON Message: {message_json}")
        except json.JSONDecodeError:
            print(f"Received Plain Text Message: {message_payload}")
            
        # Optional: Log or process message attributes
        # attributes = message_data.get('attributes', {})
        # print(f"Message Attributes: {attributes}")

        # --- 3. YOUR BUSINESS LOGIC GOES HERE ---
        # e.g., save to a database, call another service, update a cache.
        
        print(f"Successfully processed message: {message_payload[:50]}...")
        # ----------------------------------------
        
        # 4. Acknowledge the message (Success = Do not retry)
        # Returning an HTTP status of 200, 201, 202, 204, or 102 acknowledges the message.
        return 'OK', 200

    except Exception as e:
        # Log the error and return a non-200 status.
        # Pub/Sub will retry the message delivery based on the subscription's retry policy.
        print(f"Error processing Pub/Sub message: {e}")
        return 'Internal Server Error', 500

if __name__ == '__main__':
    # This runs the app in a simple local development server.
    # IMPORTANT: For deployment (e.g., Cloud Run), use a production web server like Gunicorn.
    # Also, push endpoints MUST be HTTPS in production.
    app.run(host='0.0.0.0', port=8080)