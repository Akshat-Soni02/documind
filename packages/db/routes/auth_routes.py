from flask import Blueprint, request, jsonify
import requests
import logging
from config import Config

logger = logging.getLogger('DocuMind_Server')
auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/auth', methods=['GET'])
def github_callback():
    """GitHub OAuth callback handler."""
    code = request.args.get('code')
    if not code:
        return jsonify({"error": "Authorization code not provided"}), 400

    token_url = "https://github.com/login/oauth/access_token"
    headers = {"Accept": "application/json"}
    data = {
        "client_id": Config.GITHUB_CLIENT_ID,
        "client_secret": Config.GITHUB_CLIENT_SECRET,
        "code": code
    }
    
    try:
        response = requests.post(token_url, headers=headers, data=data)
        response.raise_for_status()
        token_info = response.json()
        
        access_token = token_info.get("access_token")
        if not access_token:
            return jsonify({"error": "Failed to get access token from GitHub"}), 500

        logger.info("GitHub authentication successful")
        return jsonify({"message": "GitHub authentication successful", "access_token": access_token}), 200

    except Exception as e:
        logger.error(f"Error during GitHub OAuth: {e}")
        return jsonify({"error": str(e)}), 500
