import requests
import os
import logging
import uuid
import json
import re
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
        list[str]: A list of diff strings from the agent's output.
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
            logger.info(f"Raw output from agent {agent_name}: {response_json}")
            
            diffs = get_final_output(response_json)
            logger.info(f"Extracted {len(diffs)} diffs from agent {agent_name}.")
            
            logger.info(f"Agent {agent_name} ran successfully for session {session_id}.")
            return diffs
        else:
            logger.error(f"Failed to run agent {agent_name} for session {session_id}: {response.status_code} - {response.text}")
            raise Exception(f"Failed to run agent: {response.text}")
    except requests.exceptions.RequestException as e:
        logger.error(f"Network error while running agent {agent_name} for session {session_id}: {e}")
        raise Exception(f"Network error while running agent: {e}")
    

def get_final_output(trace: list) -> list[str]:
    """
    Extracts and cleans diffs from the agent's execution trace.

    Args:
        trace (list): Trace of the agent's execution.

    Returns:
        list[str]: A list of diff strings.
    """
    if not trace:
        logger.warning("Received empty trace.")
        return []

    last_item = trace[-1]
    
    if "errorCode" in last_item:
        logger.error(f"Agent failed to generate valid output: {last_item.get('finishReason', 'Unknown reason')}")
        return []

    if "content" not in last_item or "parts" not in last_item.get("content", {}):
        logger.warning("No 'content' or 'parts' found in the last trace item.")
        return []

    all_diffs = []
    parts = last_item["content"]["parts"]
    logger.info(f"Processing {len(parts)} parts from agent output.")

    for i, part in enumerate(parts):
        logger.debug(f"Processing part #{i+1}")
        if "thoughtSignature" in part:
            logger.debug(f"Part #{i+1} has a thought signature. Skipping.")
            continue

        if "text" in part:
            text = part["text"]
            # Find all diff blocks in the text
            diff_blocks = re.findall(r'```diff\n(.*?)\n```', text, re.DOTALL)
            if diff_blocks:
                logger.info(f"Found {len(diff_blocks)} diff block(s) in part #{i+1}.")
                all_diffs.extend(diff_blocks)
            else:
                logger.debug(f"No diff blocks found in part #{i+1}.")
    
    logger.info(f"Extracted a total of {len(all_diffs)} diffs.")
    return all_diffs
