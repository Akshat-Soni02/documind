from packages.db.models.user import User

def get_by_username(username: str):
    user = User.query.filter_by(username=username).first()
    return user