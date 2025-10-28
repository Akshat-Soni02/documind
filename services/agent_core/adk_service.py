import requests
import os
import logging
import uuid
import json
import re
from config import Config
from typing import List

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
    

def get_final_output(trace: list) -> List[str]:
    """
    Extracts and cleans diff strings from an agent's execution trace.
    Handles various possible formats (Markdown, JSON, raw text).

    Args:
        trace (list): Agent execution trace.

    Returns:
        list[str]: A flat list of extracted diff strings.
    """
    if not trace:
        logger.warning("Received empty trace.")
        return []

    last_item = trace[-1]

    if "errorCode" in last_item:
        logger.error(f"Agent failed to generate valid output: {last_item.get('finishReason', 'Unknown reason')}")
        raise ValueError(f"Agent failed to generate output: {last_item.get('finishReason', 'Unknown reason')}")

    content = last_item.get("content", {})
    parts = content.get("parts", [])

    if not parts:
        logger.warning("No content parts found in the last trace item.")
        return []

    logger.info(f"Processing {len(parts)} parts from agent output.")
    all_diffs = []

    for i, part in enumerate(parts):
        logger.debug(f"Processing part #{i + 1}")
        if "thoughtSignature" in part:
            logger.debug(f"Skipping part #{i + 1} with thought signature.")
            continue

        text = part.get("text", "")
        if not text.strip():
            logger.debug(f"Empty text in part #{i + 1}, skipping.")
            continue

        extracted = extract_diffs_from_text(text)
        if extracted:
            logger.info(f"Found {len(extracted)} diff(s) in part #{i + 1}.")
            all_diffs.extend(extracted)
        else:
            logger.debug(f"No diffs found in part #{i + 1}.")

    logger.info(f"Extracted total of {len(all_diffs)} diff(s).")
    return all_diffs


# ---------------- HELPER FUNCTIONS ----------------

def extract_diffs_from_text(text: str) -> List[str]:
    """
    Extracts diff strings from a single text block.
    Handles Markdown, JSON, and raw text formats.
    """
    diffs = []

    # 1️⃣ Case: Markdown ```diff blocks
    markdown_diffs = re.findall(r'```diff\s+(.*?)\s*```', text, re.DOTALL)
    if markdown_diffs:
        logger.debug(f"Extracted {len(markdown_diffs)} Markdown diff block(s).")
        diffs.extend(markdown_diffs)

    # 2️⃣ Case: JSON-wrapped diffs ({"diffs": [...]})
    json_diffs = try_parse_json_diffs(text)
    if json_diffs:
        logger.debug(f"Extracted {len(json_diffs)} JSON diff(s).")
        diffs.extend(json_diffs)

    # 3️⃣ Case: Raw diff text starting with '---' (fallback)
    if not diffs and text.strip().startswith("---"):
        logger.debug("Raw diff detected (fallback).")
        diffs.append(text.strip())

    return diffs


def try_parse_json_diffs(text: str) -> List[str]:
    """
    Attempts to parse JSON from a text string that may contain diffs.
    Handles escaped or nested JSON cases.
    """
    diffs = []

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        # Try to detect embedded JSON object (e.g., {"diffs": [...]})
        json_match = re.search(r'\{.*"diffs"\s*:\s*\[.*?\]\s*\}', text, re.DOTALL)
        if json_match:
            try:
                parsed = json.loads(json_match.group())
            except json.JSONDecodeError:
                logger.debug("Failed to parse embedded JSON diff block.")
                return []
        else:
            return []

    # If successfully parsed
    if isinstance(parsed, dict) and "diffs" in parsed and isinstance(parsed["diffs"], list):
        raw_diffs = parsed["diffs"]
        for d in raw_diffs:
            if isinstance(d, str):
                diffs.append(d.strip())
        logger.debug(f"Parsed {len(diffs)} diffs from JSON structure.")
    elif isinstance(parsed, list):
        diffs.extend([x for x in parsed if isinstance(x, str)])
        logger.debug(f"Parsed {len(diffs)} string list diffs from JSON array.")

    return diffs
