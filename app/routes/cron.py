from datetime import datetime
from flask import Blueprint, request, jsonify, current_app
from ..extensions import db
from ..models import Invoice
from ..services.invoice_service import refresh_overdue_status
from ..services.email_service import overdue_reminder_email, EmailError
from ..services.push_service import send_invoice_pushes

cron_bp = Blueprint("cron", __name__)

REMINDER_STAGES = ((3, 1), (7, 2), (14, 3))


def _check_secret():
    expected = current_app.config.get("CRON_SECRET")
    received = request.headers.get("X-Cron-Secret")
    return bool(expected) and received == expected


@cron_bp.post("/send-overdue-reminders")
def send_overdue_reminders():
    if not _check_secret():
        return jsonify({"error": "Unauthorized"}), 401

    if not current_app.config.get("RESEND_API_KEY") and not current_app.config.get("VAPID_PRIVATE_KEY"):
        return jsonify({"error": "No reminder delivery method is configured."}), 503

    sent_invoices = Invoice.query.filter(Invoice.status == "SENT").all()
    refresh_overdue_status(sent_invoices)

    now = datetime.utcnow()
    candidates = Invoice.query.filter(Invoice.status == "OVERDUE").all()
    sent, failed, push_sent = [], [], 0

    for invoice in candidates:
        days_late = max(0, (now.date() - invoice.due_date.date()).days) if invoice.due_date else 0
        target_stage = max((stage for days, stage in REMINDER_STAGES if days_late >= days), default=0)
        if target_stage <= (invoice.reminder_stage or 0):
            continue

        frontend_url = current_app.config.get("FRONTEND_URL", "").rstrip("/")
        public_url = f"{frontend_url}/i.html?token={invoice.public_token}"
        delivered = False

        if current_app.config.get("RESEND_API_KEY"):
            try:
                overdue_reminder_email(invoice, public_url)
                delivered = True
            except EmailError as e:
                current_app.logger.error(f"Email reminder failed for invoice {invoice.id}: {e}")

        if current_app.config.get("VAPID_PRIVATE_KEY"):
            pushed, push_failed = send_invoice_pushes(invoice, public_url)
            if pushed:
                delivered = True
                push_sent += pushed
            if push_failed:
                current_app.logger.warning(f"Push reminder failed for invoice {invoice.id}: {push_failed} subscriptions")

        if delivered:
            invoice.last_reminder_sent_at = now
            invoice.reminder_stage = target_stage
            sent.append(invoice.id)
        else:
            failed.append(invoice.id)

    db.session.commit()
    return jsonify({
        "checked": len(candidates),
        "sent": len(sent),
        "push_sent": push_sent,
        "failed": len(failed),
    }), 200
