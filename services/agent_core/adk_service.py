import requests
import os
import logging
import uuid
import json
from config import Config

import logging

logger = logging.getLogger('DocuMind_Server')

API_URL = Config.ADK_URL

def create_session(app_name: str, user_id: str):

    """
    Create a new session for the given app and user.

    Args:
        app_name (str): Name of the app.
        user_id (str): ID of the user.

    Returns:
        str: Session ID.
    """
    session_id = str(uuid.uuid4())

    url = f"{API_URL}/apps/{app_name}/users/{user_id}/sessions/{session_id}"
    try:
        response = requests.post(url)

        if response.status_code == 200:
            logger.info(f"Session created successfully for app {app_name}, user {user_id}: {session_id}")
            return session_id
        else:
            logger.error(f"Failed to create session for app {app_name}, user {user_id}: {response.status_code} - {response.text}")
            raise Exception(f"Failed to create session: {response.text}")
    except requests.exceptions.RequestException as e:
        logger.error(f"Network error while creating session for app {app_name}, user {user_id}: {e}")
        raise Exception(f"Network error while creating session: {e}")
    

def execute_agent(app_name: str, user_id: str, session_id: str, agent_name: str, input_text: json) -> list[str]:
    """
    Run an agent for the given session and user.

    Args:
        app_name (str): Name of the app.
        user_id (str): ID of the user.
        session_id (str): ID of the session.
        agent_name (str): Name of the agent.
        input_text (str): Input text for the agent.

    Returns: 
        list[str]: Output of the agent.
    """

    url = f"{API_URL}/run"

    payload = {
        "appName": app_name,
        "userId": user_id,
        "sessionId": session_id,
        "newMessage": {
            "role": "user",
            "parts": [
                {
                    "text": input_text
                }
            ]
        },
        "streaming": False
    }

    headers = {
        "Content-Type": "application/json"
    }

    try:
        response = requests.post(url, json=payload, headers=headers)
        if response.status_code == 200:
            response_json = response.json()
            logger.info(f"Output from agent {agent_name}: {response_json}")
            result = get_final_output(response_json)
            logger.info(f"Final output from agent {agent_name}: {result}")
            data = json.loads(result)
            diffs = data['diffs']  
            logger.info(f"Agent {agent_name} ran successfully for session {session_id}.")
            return diffs
        else:
            logger.error(f"Failed to run agent {agent_name} for session {session_id}: {response.status_code} - {response.text}")
            raise Exception(f"Failed to run agent: {response.text}")
    except requests.exceptions.RequestException as e:
        logger.error(f"Network error while running agent {agent_name} for session {session_id}: {e}")
        raise Exception(f"Network error while running agent: {e}")
    

def get_final_output(trace: list):
    """
    Extract the final output from the trace.

    Args:
        trace (list): Trace of the agent's execution.
    """

    last_item = trace[-1]
    if "content" in last_item:
        logger.info(f"Final output of the agent: {last_item['content']['parts'][0]['text']}")
        return last_item["content"]["parts"][0]["text"]
    
    if "errorCode" in last_item:
        logger.error(f"Agent failed to generate valid output: {last_item['finishReason']}")

    return None
