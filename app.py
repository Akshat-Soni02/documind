import base64
import json
from flask import Flask, request
import logging
from config import Config
from packages.logger import logger_setup
from packages.git_clients.github_client import GitHubClient
from packages.git_clients.gitlab_client import GitLabClient
from packages.git_clients.factory import get_safe_content
from services.event_handler.main import event_handler

# New workflow
# 2 things to cover - agentic interaction, auto improvements
# common - sync of vector db, consolidation, github interactions
# diff - agentic routes expose, agentic persistent state management 


app = Flask(__name__)
app.config.from_object(Config)

# health check endpoint
@app.route('/health', methods=['GET'])
def health_check():
    print("health hit")
    return 'OK', 200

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
        event = json.loads(message_payload_str)
        event_handler(event)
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


# testing endpoints

@app.route('/gitlab/push', methods=['POST']) 
def inspect_gitlab_event():
    print("gitlab hit")
    payload = request.get_json()
    print(payload)
    return '', 200

@app.route('/github/push', methods=['POST']) 
def inspect_github_event():
    print("github hit")
    payload = request.get_json()
    print(payload)
    return '', 200

@app.route('/github/apis/get-file-content', methods=['POST'])
def github_get_file():
    active_git_client = GitHubClient()
    file_data = active_git_client.get_file_content("Akshat-Soni02/events-test-repo","test.js", "feat/test-branch")
    safe_data = get_safe_content(file_data, "test.js")
    print("github apis hit")
    return safe_data, 200

@app.route('/gitlab/apis/get-file-content', methods=['POST'])
def gitlab_get_file():
    active_git_client = GitLabClient()
    file_data = active_git_client.get_file_content("akshat.soni3/test-gitlab","README.md", "main")
    safe_data = get_safe_content(file_data, "README.md")
    print("gitlab apis hit")
    return safe_data, 200

@app.route('/github/apis/get-diffs', methods=['POST'])
def github_file_diff():
    active_git_client = GitHubClient()
    data = active_git_client.get_file_diff("Akshat-Soni02/events-test-repo","27083127d1077e30c829825c1ebbbe739c9fae73", "8bae8611477c739171322d263831fd67629dbcf6")
    print("github apis hit")
    return data, 200

@app.route('/gitlab/apis/get-diffs', methods=['POST'])
def gitlab_file_diff():
    active_git_client = GitLabClient()
    data = active_git_client.get_file_diff("akshat.soni3/test-gitlab","e4151eef9633286916f7ebc7ffd8a26e96330de2", "e4151eef9633286916f7ebc7ffd8a26e96330de2")
    print("gitlab apis hit")
    return data, 200

@app.route('/github/apis/push-commit', methods=['POST'])
def github_push_commit():
    active_git_client = GitHubClient()
    changes = [
    {
"action": "update",
"file_path": "utils/math.js",
"content": """\
// Utility math functions

export function add(a, b) {
return a + b;
}

export function subtract(a, b) {
return a - b;
}

export function multiply(a, b) {
return a * b;
}

export function divide(a, b) {
if (b === 0) throw new Error("Cannot divide by zero");
return a / b;
}
"""
    }
]
    sha = active_git_client.push_commit("Akshat-Soni02/events-test-repo","main", "commiting changes via api", changes=changes)
    print("github apis hit")
    return sha, 200


@app.route('/gitlab/apis/push-commit', methods=['POST'])
def gitlab_push_commit():
    active_git_client = GitLabClient()
    changes = [
    {
"action": "create",
"file_path": "utils/math.js",
"content": """\
// Utility math functions

export function add(a, b) {
return a + b;
}

export function subtract(a, b) {
return a - b;
}

export function multiply(a, b) {
return a * b;
}

export function divide(a, b) {
if (b === 0) throw new Error("Cannot divide by zero");
return a / b;
}
"""
    }
]
    sha = active_git_client.push_commit("akshat.soni3/test-gitlab","main", "commiting changes via api", changes=changes)
    print("gitlab apis hit")
    return sha, 200

# required git operations in application
# get file's content, - checked for github, gitlab
# get a push's changed files diffs - checked for github, gitlab
# put a commit to remote  - checked for github, gitlab

if __name__ == '__main__':
    app.run(host=app.config['HOST'], port=app.config['PORT'])