from pydantic.dataclasses import dataclass
from pydantic import ConfigDict
from schemas import Course, Room, Lecturer, Policy
from ledgers.auction_ledger import AuctionLedger

@dataclass(config=ConfigDict(arbitrary_types_allowed=True))
class Deps:
    """
    The context carrier for winning agents.
    - Resource catalogs (courses, rooms, lecturers, policy) are read-only snapshots.
    - The Ledger reference is read/write — agents modify state through it.
    """
    courses: list[Course]
    rooms: list[Room]
    lecturers: list[Lecturer]
    policy: Policy
    ledger: AuctionLedger