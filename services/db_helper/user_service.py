from packages.db.models.user import User
import logging

logger = logging.getLogger('DocuMind_Server')

def get_by_username(username: str):
    """
    Fetch user details from the database using username.
    """
    try:
        user = User.query.filter_by(username=username).first()
        return user
    except Exception as e:
        logger.error(f"Error fetching user details for username {username}: {e}")
        return None