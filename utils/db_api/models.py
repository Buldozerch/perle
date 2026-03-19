from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from data.constants import PROJECT_SHORT_NAME
from data.settings import Settings


class Base(DeclarativeBase):
    pass


class Wallet(Base):
    __tablename__ = "wallets"

    id: Mapped[int] = mapped_column(primary_key=True)
    private_key: Mapped[str] = mapped_column(unique=True, index=True)
    deposit_private_key: Mapped[str] = mapped_column(default=None, nullable=True)
    address: Mapped[str] = mapped_column(unique=True)
    withdraw_address: Mapped[str] = mapped_column(default=None, nullable=True)
    proxy: Mapped[str] = mapped_column(default=None, nullable=True)
    proxy_status: Mapped[str] = mapped_column(default="OK", nullable=True)
    twitter_token: Mapped[str] = mapped_column(default=None, nullable=True)
    twitter_status: Mapped[str] = mapped_column(default="OK", nullable=True)
    discord_token: Mapped[str] = mapped_column(default=None, nullable=True)
    discord_status: Mapped[str] = mapped_column(default="OK", nullable=True)
    session_token: Mapped[str] = mapped_column(default=None, nullable=True)
    points: Mapped[int] = mapped_column(default=0)
    rank: Mapped[str] = mapped_column(default="")
    invite_code: Mapped[str] = mapped_column(default="")
    completed: Mapped[bool] = mapped_column(default=False)
    random_voice: Mapped[str] = mapped_column(default=None, nullable=True)
    eligible: Mapped[bool] = mapped_column(default=None, nullable=True)

    def __repr__(self):
        if Settings().show_wallet_address_logs:
            return f"[{PROJECT_SHORT_NAME} | {self.id} | {self.address}]"
        return f"[{PROJECT_SHORT_NAME} | {self.id}]"
