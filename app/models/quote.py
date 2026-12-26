from uuid import uuid4
from sqlalchemy import JSON, Numeric, ForeignKey
from ..extensions import db

class Quote(db.Model):
    __tablename__ = "quotes"

    id = db.Column(db.String, primary_key=True, default=lambda: str(uuid4()))
    tenant_id = db.Column(db.String, ForeignKey("tenants.id"), nullable=False)
    client_id = db.Column(db.String, ForeignKey("clients.id"), nullable=True)
    client_name = db.Column(db.String, nullable=False)
    client_email = db.Column(db.String, nullable=False)
    client_address = db.Column(db.Text, nullable=True)
    number = db.Column(db.String, nullable=False)
    items = db.Column(JSON, nullable=False)
    subtotal = db.Column(Numeric(10,2), nullable=False)
    tax_rate = db.Column(Numeric(5,4), default=0.0)
    tax_amount = db.Column(Numeric(10,2), nullable=False)
    total = db.Column(Numeric(10,2), nullable=False)
    currency = db.Column(db.String(3), default="GBP")
    valid_until = db.Column(db.DateTime, nullable=True)
    notes = db.Column(db.Text, nullable=True)
    template = db.Column(db.String(32), default="clean", nullable=False)
    created_at = db.Column(db.DateTime, server_default=db.func.now())

    def to_dict(self):
        return {
            "id": self.id, "client_id": self.client_id,
            "client_name": self.client_name, "client_email": self.client_email,
            "client_address": self.client_address, "number": self.number,
            "items": self.items, "subtotal": float(self.subtotal),
            "tax_rate": float(self.tax_rate), "tax_amount": float(self.tax_amount),
            "total": float(self.total), "currency": self.currency,
            "valid_until": self.valid_until.isoformat() if self.valid_until else None,
            "notes": self.notes, "template": self.template,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
