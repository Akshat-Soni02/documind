from flask import Blueprint, request, jsonify
from packages.db.models.user import User
from packages.db.db import db
import uuid

user_bp = Blueprint('user_bp', __name__)

@user_bp.route('/users', methods=['POST'])
def add_user():
    data = request.json
    new_user = User(
        id = uuid.uuid4(),
        provider = data.get('provider'),
        provider_user_id = data.get('username'),
        username = data.get('username'),
        access_token = data.get('access_token'),
        refresh_token = data.get('refresh_token')
    )

    db.session.add(new_user)
    db.session.commit()
    return jsonify({"message": "User added successfully"}), 201

@user_bp.route('/users', methods=['GET'])
def get_repos():
    users = User.query.all()
    return jsonify([{
        "provider": u.provider,
        "id": u.id,
        "username": u.username
    } for u in users])

@user_bp.route('/users/<int:user_id>', methods=['GET'])
def get_user(user_id):
    user = User.query.get(user_id)
    if user:
        return jsonify({
            "provider": user.provider,
            "id": user.id,
            "username": user.username
        })
    return jsonify({"message": "User not found"}), 404


