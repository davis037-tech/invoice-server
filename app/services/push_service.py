import json
import os
from pywebpush import webpush, WebPushException
from ..models import PushSubscription


def vapid_public_key():
    return os.getenv("VAPID_PUBLIC_KEY", "")


def send_push(subscription, title, body, url):
    private_key = os.getenv("VAPID_PRIVATE_KEY")
    subject = os.getenv("VAPID_SUBJECT", "mailto:hello@ledger-invoice.app")
    if not private_key:
        raise RuntimeError("VAPID_PRIVATE_KEY is not configured")
    return webpush(
        subscription_info={"endpoint": subscription.endpoint, "keys": {"p256dh": subscription.p256dh, "auth": subscription.auth}},
        data=json.dumps({"title": title, "body": body, "url": url}),
        vapid_private_key=private_key,
        vapid_claims={"sub": subject},
    )


def send_invoice_pushes(invoice, public_url):
    from ..extensions import db
    subscriptions = PushSubscription.query.filter_by(invoice_id=invoice.id).all()
    sent = failed = 0
    for subscription in subscriptions:
        try:
            send_push(subscription, "Payment reminder", f"{invoice.number} is overdue. Open the invoice to review payment.", public_url)
            sent += 1
        except WebPushException as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            if status in (404, 410):
                db.session.delete(subscription)
            failed += 1
        except Exception:
            failed += 1
    return sent, failed
