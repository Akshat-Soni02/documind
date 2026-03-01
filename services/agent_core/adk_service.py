"""
ADK Service: Interfaces with the Agent Development Kit (ADK) backend.
Handles session management, agent execution, and parsing of AI-generated diffs.
"""

import requests
import uuid
import json
import re
import logging
from typing import List, Dict, Any, Optional
from config import Config

logger = logging.getLogger('DocuMind_Server')

# Base URL for the ADK API
API_URL = Config.ADK_URL


def create_session(app_name: str, user_id: str) -> str:
    """
    Initializes a new interaction session with an ADK application.

    Args:
        app_name: The name of the ADK application (agent).
        user_id: A unique identifier for the user or repository context.

    Returns:
        str: A unique session ID.

    Raises:
        Exception: If the session creation API call fails.
    """
    session_id = str(uuid.uuid4())
    url = f"{API_URL}/apps/{app_name}/users/{user_id}/sessions/{session_id}"
    
    try:
        response = requests.post(url)
        if response.status_code == 200:
            logger.info(f"Session {session_id} created for {app_name}")
            return session_id
        
        logger.error(f"Failed to create session: {response.status_code} - {response.text}")
        raise Exception(f"ADK Session Creation Failed: {response.text}")
        
    except requests.exceptions.RequestException as e:
        logger.error(f"Network error in create_session: {e}")
        raise Exception(f"ADK connectivity issue: {e}")


def execute_agent(app_name: str, user_id: str, session_id: str, agent_name: str, input_text: str) -> List[str]:
    """
    Triggers an agent run and processes its output into a list of usable diffs.

    Args:
        app_name: ADK app name.
        user_id: User identifier.
        session_id: Active session ID.
        agent_name: Logical name of the agent.
        input_text: JSON string containing file content and repo context.

    Returns:
        List[str]: A collection of extracted unified diff strings.
    """
    url = f"{API_URL}/run"
    
    payload = {
        "appName": app_name,
        "userId": user_id,
        "sessionId": session_id,
        "newMessage": {
            "role": "user",
            "parts": [{"text": input_text}]
        },
        "streaming": False
    }

    try:
        response = requests.post(url, json=payload, headers={"Content-Type": "application/json"})
        response.raise_for_status()
        
        response_json = response.json()
        logger.info(f"Agent {agent_name} run successful.")
        
        diffs = _parse_agent_trace(response_json)
        return diffs

    except requests.exceptions.RequestException as e:
        logger.error(f"Error executing agent {agent_name}: {e}")
        raise Exception(f"Agent execution failed: {e}")


# --- Internal Output Parsing Utilities ---

def _parse_agent_trace(trace: List[Dict[str, Any]]) -> List[str]:
    """
    Parses a flat list of diffs from the ADK execution trace.
    Iterates through response parts, ignoring internal thought process signatures.
    """
    if not trace:
        logger.warning("Agent trace is empty.")
        return []

    last_step = trace[-1]
    if "errorCode" in last_step:
        reason = last_step.get('finishReason', 'Unknown failure')
        raise ValueError(f"Agent execution terminated with error: {reason}")

    parts = last_step.get("content", {}).get("parts", [])
    all_diffs = []

    for part in parts:
        # Filter out "thoughts" and metadata parts
        if "thoughtSignature" in part:
            continue
            
        text = part.get("text", "")
        if text.strip():
            extracted = _extract_diffs_from_text(text)
            all_diffs.extend(extracted)

    return all_diffs


def _extract_diffs_from_text(text: str) -> List[str]:
    """
    Heuristically extracts diffs from text blocks (Markdown, JSON, or Fallback).
    """
    diffs = []

    # 1. Look for Markdown ```diff code blocks
    markdown_blocks = re.findall(r'```diff\s+(.*?)\s*```', text, re.DOTALL)
    if markdown_blocks:
        diffs.extend([b.strip() for b in markdown_blocks])

    # 2. Look for expected JSON wrapper {"diffs": [...]}
    json_diffs = _try_parse_json_diffs(text)
    if json_diffs:
        diffs.extend(json_diffs)

    # 3. Fallback: If text starts with '---', treat the whole block as a diff
    if not diffs and text.strip().startswith("---"):
        diffs.append(text.strip())

    return diffs


def _try_parse_json_diffs(text: str) -> List[str]:
    """
    Attempts to find and parse embedded JSON containing a 'diffs' array.
    """
    try:
        # Direct parse
        parsed = json.loads(text)
    except json.JSONDecodeError:
        # Search for embedded JSON object in conversational text
        match = re.search(r'\{.*"diffs"\s*:\s*\[.*?\]\s*\}', text, re.DOTALL)
        if not match:
            return []
        try:
            parsed = json.loads(match.group())
        except json.JSONDecodeError:
            return []

    # Handle both {"diffs": ["...", "..."]} and ["...", "..."] formats
    if isinstance(parsed, dict) and isinstance(parsed.get("diffs"), list):
        return [str(d).strip() for d in parsed["diffs"] if isinstance(d, str)]
    
    if isinstance(parsed, list):
        return [str(d).strip() for d in parsed if isinstance(d, str)]

    return []
