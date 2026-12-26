from uuid import uuid4
from datetime import datetime
from sqlalchemy import ForeignKey, Text
from ..extensions import db


class PushSubscription(db.Model):
    __tablename__ = "push_subscriptions"

    id = db.Column(db.String, primary_key=True, default=lambda: str(uuid4()))
    invoice_id = db.Column(db.String, ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False, index=True)
    endpoint = db.Column(Text, nullable=False, unique=True)
    p256dh = db.Column(db.Text, nullable=False)
    auth = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    invoice = db.relationship("Invoice", backref=db.backref("push_subscriptions", lazy=True, cascade="all, delete-orphan"))
