import secrets
from uuid import uuid4
from datetime import datetime, timedelta

from ..extensions import db
from ..models import Invoice, Client


def _next_invoice_number(tenant_id):
    """Generate the next sequential invoice number for a tenant, e.g. INV-0001."""
    count = Invoice.query.filter_by(tenant_id=tenant_id).count()
    return f"INV-{count + 1:04d}"


def calculate_totals(items, tax_rate):
    """items: list of dicts with quantity + unit_price. Returns (subtotal, tax_amount, total)."""
    subtotal = sum(item["quantity"] * item["unit_price"] for item in items)
    tax_amount = subtotal * tax_rate
    total = subtotal + tax_amount
    return round(subtotal, 2), round(tax_amount, 2), round(total, 2)


def build_invoice(tenant_id, data):
    """Build (but do not commit) an Invoice from validated schema data."""
    items = data["items"]
    tax_rate = data.get("tax_rate", 0.0)
    subtotal, tax_amount, total = calculate_totals(items, tax_rate)

    client_name = data.get("client_name")
    client_email = data.get("client_email")
    client_address = data.get("client_address")

    # If a client_id was given, snapshot its details onto the invoice
    # so the invoice stays accurate even if the client record changes later.
    client_id = data.get("client_id")
    if client_id:
        client = Client.query.filter_by(id=client_id, tenant_id=tenant_id).first()
        if client:
            client_name = client_name or client.name
            client_email = client_email or client.email
            client_address = client_address or client.address

    issue_date = datetime.utcnow()
    due_date = data.get("due_date")
    payment_terms = data.get("payment_terms", 30)
    if not due_date:
        due_date = issue_date + timedelta(days=payment_terms)

    # Generate the id up front (rather than relying on the model's default)
    # so it's available before the row is committed.
    invoice_id = str(uuid4())

    invoice = Invoice(
        id=invoice_id,
        tenant_id=tenant_id,
        client_id=client_id,
        business_profile_id=data.get("business_profile_id"),
        template=data.get("template", "clean"),
        payment_url=data.get("payment_url"),
        vat_number=data.get("vat_number"),
        client_name=client_name,
        client_email=client_email,
        client_address=client_address,
        number=_next_invoice_number(tenant_id),
        items=items,
        subtotal=subtotal,
        tax_rate=tax_rate,
        tax_amount=tax_amount,
        total=total,
        currency=data.get("currency", "USD"),
        issue_date=issue_date,
        due_date=due_date,
        payment_terms=payment_terms,
        notes=data.get("notes"),
        # 9 random bytes ~ 12 url-safe characters — short enough to share
        # comfortably, still far too many combinations to brute-force guess.
        public_token=secrets.token_urlsafe(9),
    )
    return invoice


def refresh_overdue_status(invoices):
    """
    Flips any SENT invoice whose due_date has passed to OVERDUE. Runs
    lazily whenever invoices are read (list/detail/public view) rather
    than on a schedule — there's no background worker running, so this
    is what keeps status accurate without needing one. Accepts either a
    single Invoice or a list; always returns a list. Caller must still
    commit (all read routes already do, or the change is harmless to
    leave uncommitted until the next write).
    """
    single = not isinstance(invoices, (list, tuple))
    items = [invoices] if single else invoices
    now = datetime.utcnow()
    changed = False
    for inv in items:
        if inv and inv.status.value == "SENT" and inv.due_date and inv.due_date < now:
            inv.status = "OVERDUE"
            changed = True
    if changed:
        db.session.commit()
    return items[0] if single else items


def get_supplier_info(invoice):
    """
    Returns {business_name, business_address, business_logo} for display
    on an invoice — from the invoice's linked BusinessProfile if it has
    one, otherwise the tenant's default Settings/name. Mirrors the
    profile-first, tenant-fallback pattern used by get_bank_transfer_details.
    """
    from ..models import BusinessProfile

    if invoice.business_profile_id:
        profile = BusinessProfile.query.get(invoice.business_profile_id)
        if profile:
            return {
                "business_name": profile.business_name or invoice.tenant.name,
                "business_address": profile.business_address,
                "business_logo": profile.business_logo,
            }

    tenant = invoice.tenant
    settings = tenant.settings if tenant else None
    return {
        "business_name": (settings.business_name if settings else None) or (tenant.name if tenant else None),
        "business_address": settings.business_address if settings else None,
        "business_logo": settings.business_logo if settings else None,
    }


def get_bank_transfer_details(invoice_or_tenant):
    """
    Returns bank transfer details formatted for display on an invoice.
    Payment method is manual bank transfer, so there's no external API
    call and no payment link to generate — the customer pays directly
    using these details, and the tenant marks the invoice paid themselves
    once they confirm receipt (or after reviewing submitted proof).

    Accepts either an Invoice (preferred — checks its linked
    BusinessProfile first, for tenants invoicing under multiple brands)
    or a Tenant directly (uses the tenant's default Settings). Falls back
    to the tenant's Settings if the invoice has no profile attached, and
    falls back further to the legacy free-text payment_info field for
    any tenant who saved details before the structured fields existed.
    """
    from ..models import Invoice as InvoiceModel, BusinessProfile

    if isinstance(invoice_or_tenant, InvoiceModel):
        invoice = invoice_or_tenant
        if invoice.business_profile_id:
            profile = BusinessProfile.query.get(invoice.business_profile_id)
            if profile:
                formatted = profile.formatted_bank_details()
                if formatted:
                    return formatted
        tenant = invoice.tenant
    else:
        tenant = invoice_or_tenant

    settings = tenant.settings if tenant else None
    if not settings:
        return None

    lines = []
    if settings.bank_name:
        lines.append(f"Bank: {settings.bank_name}")
    if settings.account_name:
        lines.append(f"Account name: {settings.account_name}")
    if settings.account_number:
        lines.append(f"Account number: {settings.account_number}")
    if settings.routing_number:
        lines.append(f"Routing/IBAN: {settings.routing_number}")
    if settings.swift_code:
        lines.append(f"SWIFT/BIC: {settings.swift_code}")
    if settings.payment_notes:
        lines.append(settings.payment_notes)

    if lines:
        return "\n".join(lines)

    return settings.payment_info or None
