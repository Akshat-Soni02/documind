from packages.db.db import db

class Repository(db.Model):
    __tablename__ = 'repositories'

    provider = db.Column(db.String(20), primary_key=True)
    repo_id = db.Column(db.BigInteger, primary_key=True)
    repo_path = db.Column(db.Text, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    created_at = db.Column(db.DateTime, default=db.func.now())
    updated_at = db.Column(db.DateTime, default=db.func.now(), onupdate=db.func.now())

    user = db.relationship('User', back_populates='repositories')
