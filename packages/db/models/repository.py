from packages.db.db import db

from packages.db.db import db

class Repository(db.Model):
    __tablename__ = 'repositories'

    provider = db.Column(db.String(20), primary_key=True)  # Primary key for the repositories table
    repo_id = db.Column(db.BigInteger, primary_key=True)  # Primary key for the repositories table
    repo_path = db.Column(db.Text, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)  # Foreign key to users.id
    created_at = db.Column(db.DateTime, default=db.func.now())
    updated_at = db.Column(db.DateTime, default=db.func.now(), onupdate=db.func.now())

    # Relationship to the User model
    user = db.relationship(
        'User',
        back_populates='repositories'
    )