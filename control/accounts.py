"""The central student account: signing in, its token, and what it may see."""
import hashlib
import secrets
from datetime import timedelta

from django.utils import timezone

from control.models import CentralToken, StudentAccount

TOKEN_DAYS = 30


def _hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def issue_token(account, device=""):
    token = secrets.token_hex(32)
    CentralToken.objects.create(
        account=account,
        key_hash=_hash(token),
        expires_at=timezone.now() + timedelta(days=TOKEN_DAYS),
    )
    return token


def account_for(token):
    """The account behind a token, or None when it is unknown or expired."""
    token = str(token or "").strip()
    if not token:
        return None
    row = CentralToken.objects.select_related("account").filter(key_hash=_hash(token)).first()
    if row is None or row.expired() or not row.account.active:
        return None
    CentralToken.objects.filter(pk=row.pk).update(last_used_at=timezone.now())
    return row.account


def sign_in(phone, password):
    """The account for these details, or (None, a message for the phone)."""
    account = StudentAccount.objects.filter(phone=str(phone or "").strip()).first()
    if account is None or not account.check_password(password or ""):
        return None, "الرقم أو كلمة السر غلط."
    if not account.active:
        return None, "الحساب موقوف. كلّم إدارة المنصة."
    account.last_login_at = timezone.now()
    account.save(update_fields=["last_login_at"])
    return account, ""


def set_password(account, raw):
    from django.contrib.auth.password_validation import validate_password
    from django.core.exceptions import ValidationError

    try:
        validate_password(raw, user=None)
    except ValidationError as exc:
        return " ".join(exc.messages)
    account.set_password(raw)
    account.must_change = False
    account.save(update_fields=["password", "must_change"])
    return ""
