from datetime import datetime, timedelta
from flask import Blueprint, request, jsonify, g
from ..extensions import db
from ..models import Quote, Invoice
from ..middleware.auth import require_auth, attach_tenant
from ..schema.invoice import InvoiceSchema
from ..services.invoice_service import calculate_totals, build_invoice

quotes_bp = Blueprint("quotes", __name__)

def _next_quote_number(tenant_id):
    count = Quote.query.filter_by(tenant_id=tenant_id).count()
    return f"QUO-{count + 1:04d}"

@quotes_bp.get("/")
@require_auth
@attach_tenant
def list_quotes():
    quotes = Quote.query.filter_by(tenant_id=g.tenant.id).order_by(Quote.created_at.desc()).all()
    return jsonify({"data": [q.to_dict() for q in quotes]}), 200

@quotes_bp.post("/")
@require_auth
@attach_tenant
def create_quote():
    data = request.get_json() or {}
    schema = InvoiceSchema()
    errors = schema.validate(data)
    if errors:
        return jsonify(errors), 422
    loaded = schema.load(data)
    subtotal, tax_amount, total = calculate_totals(loaded["items"], loaded.get("tax_rate", 0))
    quote = Quote(
        tenant_id=g.tenant.id,
        client_id=loaded.get("client_id"),
        client_name=loaded["client_name"],
        client_email=loaded["client_email"],
        client_address=loaded.get("client_address"),
        number=_next_quote_number(g.tenant.id),
        items=loaded["items"],
        subtotal=subtotal,
        tax_rate=loaded.get("tax_rate", 0),
        tax_amount=tax_amount,
        total=total,
        currency=loaded.get("currency", "GBP"),
        valid_until=loaded.get("due_date") or (datetime.utcnow() + timedelta(days=14)),
        notes=loaded.get("notes"),
        template=loaded.get("template", "clean"),
    )
    db.session.add(quote)
    db.session.commit()
    return jsonify({"data": quote.to_dict()}), 201

@quotes_bp.get("/<quote_id>")
@require_auth
@attach_tenant
def get_quote(quote_id):
    quote = Quote.query.filter_by(id=quote_id, tenant_id=g.tenant.id).first()
    if not quote:
        return jsonify({"error": "Quote not found"}), 404
    return jsonify({"data": quote.to_dict()}), 200

@quotes_bp.post("/<quote_id>/convert")
@require_auth
@attach_tenant
def convert_quote(quote_id):
    quote = Quote.query.filter_by(id=quote_id, tenant_id=g.tenant.id).first()
    if not quote:
        return jsonify({"error": "Quote not found"}), 404
    invoice = build_invoice(g.tenant.id, {
        "client_id": quote.client_id,
        "client_name": quote.client_name,
        "client_email": quote.client_email,
        "client_address": quote.client_address,
        "items": quote.items,
        "tax_rate": float(quote.tax_rate),
        "currency": quote.currency,
        "payment_terms": 14,
        "notes": quote.notes,
        "template": quote.template,
    })
    db.session.add(invoice)
    db.session.commit()
    return jsonify({"data": invoice.to_dict()}), 201
