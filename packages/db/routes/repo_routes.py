from flask import Blueprint, request, jsonify
from packages.db.models.repository import Repository
from packages.db.db import db

repo_bp = Blueprint('repo_bp', __name__)

@repo_bp.route('/repos', methods=['POST'])
def add_repo():
    data = request.json
    new_repo = Repository(
        provider=data['provider'],
        repo_id=data['repo_id'],
        repo_path=data['repo_path'],
        access_token=data.get('access_token'),
        refresh_token=data.get('refresh_token')
    )
    db.session.add(new_repo)
    db.session.commit()
    return jsonify({"message": "Repository added successfully"}), 201

@repo_bp.route('/repos', methods=['GET'])
def get_repos():
    repos = Repository.query.all()
    return jsonify([{
        "provider": r.provider,
        "repo_id": r.repo_id,
        "repo_path": r.repo_path
    } for r in repos])

@repo_bp.route('/repos/<int:repo_id>', methods=['GET'])
def get_repo(repo_id):
    repo = Repository.query.get(repo_id)
    if repo:
        return jsonify({
            "provider": repo.provider,
            "repo_id": repo.repo_id,
            "repo_path": repo.repo_path
        })
    return jsonify({"message": "Repository not found"}), 404


