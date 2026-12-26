from flask import Blueprint, jsonify, request, current_app
from ..extensions import db
from ..models import Invoice, PushSubscription
from ..services.push_service import vapid_public_key

push_bp = Blueprint("push", __name__)


@push_bp.get("/push-config")
def push_config():
    return jsonify({"public_key": vapid_public_key()}), 200


@push_bp.post("/invoices/<public_token>/push-subscription")
def save_push_subscription(public_token):
    invoice = Invoice.query.filter_by(public_token=public_token).first()
    if not invoice:
        return jsonify({"error": "Invoice not found"}), 404
    if not vapid_public_key() or not current_app.config.get("VAPID_PRIVATE_KEY"):
        return jsonify({"error": "Payment reminders are not configured yet."}), 503
    data = request.get_json() or {}
    endpoint = data.get("endpoint")
    keys = data.get("keys") or {}
    p256dh = keys.get("p256dh")
    auth = keys.get("auth")
    if not all(isinstance(value, str) and value for value in (endpoint, p256dh, auth)):
        return jsonify({"error": "Invalid push subscription."}), 422
    subscription = PushSubscription.query.filter_by(endpoint=endpoint).first()
    if subscription:
        subscription.invoice_id = invoice.id
        subscription.p256dh = p256dh
        subscription.auth = auth
    else:
        db.session.add(PushSubscription(invoice_id=invoice.id, endpoint=endpoint, p256dh=p256dh, auth=auth))
    db.session.commit()
    return jsonify({"ok": True}), 201
