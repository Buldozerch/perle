from dataclasses import dataclass

from data.settings import Settings

settings = Settings()


@dataclass
class FromTo:
    from_: int | float
    to_: int | float
