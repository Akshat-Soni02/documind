from packages.db.db import db

class User(db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)  # Primary key for the users table
    provider = db.Column(db.String(20), nullable=False)
    provider_user_id = db.Column(db.BigInteger, nullable=False)
    username = db.Column(db.String(255), nullable=False)
    access_token = db.Column(db.Text)
    refresh_token = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=db.func.now())
    updated_at = db.Column(db.DateTime, default=db.func.now(), onupdate=db.func.now())

    # Relationship to repositories
    repositories = db.relationship(
        'Repository',
        back_populates='user',
        cascade="all, delete",
        lazy='dynamic'
    )

    __table_args__ = (db.UniqueConstraint('provider', 'provider_user_id', name='uq_provider_user'),)
