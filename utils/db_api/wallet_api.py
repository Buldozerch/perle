import random

from data.config import WALLETS_DB
from data.settings import Settings
from utils.db_api.db import DB
from utils.db_api.models import Base, Wallet


def get_wallets() -> list[Wallet]:
    return db.all(entities=Wallet)


def get_wallet_by_private_key(private_key: str) -> Wallet | None:
    return db.one(Wallet, Wallet.private_key == private_key)


def get_wallet_by_address(address: str) -> Wallet | None:
    return db.one(Wallet, Wallet.address == address)


def update_session_token(id: int, session_token: str) -> bool:
    wallet = db.one(Wallet, Wallet.id == id)
    if not wallet:
        return False

    wallet.session_token = session_token
    db.commit()
    return True


def update_ref_code(address: str, ref_code: str) -> bool:
    wallet = db.one(Wallet, Wallet.address == address)
    if not wallet:
        return False

    wallet.invite_code = ref_code
    db.commit()
    return True


def update_points(address: str, points: float) -> bool:
    wallet = db.one(Wallet, Wallet.address == address)
    if not wallet:
        return False

    wallet.points = points
    db.commit()
    return True


def update_rank(address: str, rank: int) -> bool:
    wallet = db.one(Wallet, Wallet.address == address)
    if not wallet:
        return False

    wallet.rank = rank
    db.commit()
    return True


def mark_discord_as_bad(id: int) -> bool:
    wallet = db.one(Wallet, Wallet.id == id)
    if not wallet:
        return False
    wallet.discord_status = "BAD"
    db.commit()
    return True


def mark_eligible(id: int, eligible: bool) -> bool:
    wallet = db.one(Wallet, Wallet.id == id)
    if not wallet:
        return False
    wallet.eligible = eligible
    db.commit()
    return True


def replace_bad_proxy(id: int, new_proxy: str) -> bool:
    wallet = db.one(Wallet, Wallet.id == id)
    if not wallet:
        return False
    wallet.proxy = new_proxy
    wallet.proxy_status = "OK"
    db.commit()
    return True


def replace_bad_twitter(id: int, new_token: str) -> bool:
    wallet = db.one(Wallet, Wallet.id == id)
    if not wallet:
        return False
    wallet.twitter_token = new_token
    wallet.twitter_status = "OK"
    db.commit()
    return True


def replace_bad_discord(id: int, new_token: str) -> bool:
    wallet = db.one(Wallet, Wallet.id == id)
    if not wallet:
        return False
    wallet.discord_token = new_token
    wallet.discord_status = "OK"
    db.commit()
    return True


def mark_proxy_as_bad(id: int) -> bool:
    wallet = db.one(Wallet, Wallet.id == id)
    if not wallet:
        return False
    wallet.proxy_status = "BAD"
    db.commit()
    return True


def mark_twitter_status(id: int, status: str) -> bool:
    wallet = db.one(Wallet, Wallet.id == id)
    if not wallet:
        return False
    wallet.twitter_status = status
    db.commit()
    return True


def get_wallets_with_bad_proxy() -> list:
    return db.all(Wallet, Wallet.proxy_status == "BAD")


def get_wallets_with_bad_twitter() -> list:
    return db.all(Wallet, Wallet.twitter_status == "BAD")


def get_wallets_with_bad_discord() -> list:
    return db.all(Wallet, Wallet.discord_status == "BAD")


def get_random_invite_code(id: int) -> str | None:
    if not Settings().only_settings_invite_codes:
        invite_codes = Settings().invite_codes
        wallets = db.all(Wallet, Wallet.invite_code.isnot(""), Wallet.id != id)

        if not wallets and not invite_codes:
            return None

        for wallet in wallets:
            invite_codes.append(wallet.invite_code)
        return random.choice(invite_codes)
    else:
        if not Settings().invite_codes:
            return None
        return random.choice(Settings().invite_codes)


db = DB(f"sqlite:///{WALLETS_DB}", echo=False, pool_recycle=3600, connect_args={"check_same_thread": False})
db.create_tables(Base)
