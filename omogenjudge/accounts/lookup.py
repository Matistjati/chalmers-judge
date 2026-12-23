from omogenjudge.accounts.normalization import normalize_username
from omogenjudge.storage.models import Account


def username_exists(username: str) -> bool:
    return Account.objects.filter(
        username__iexact=normalize_username(username)).count() > 0


def email_exists(email: str) -> bool:
    return Account.objects.filter(email__iexact=email).count() > 0


def find_user_by_username(username: str) -> Account:
    return Account.objects.get(username__iexact=normalize_username(username))


def find_user_by_email(email: str) -> Account:
    account = Account.objects.get(email__iexact=email)
    # The database may consider different letters equal when ignoring case, such as the Turkish dotless i.
    if account.email.lower() != email.lower():
        raise Account.DoesNotExist
    return account
