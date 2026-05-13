from typing import Dict, List
from schemas import Proposal

class AuctionLedger:
    def __init__(self):
        self._entries: Dict[str, Proposal] = {}

    def register_lot(self, proposal: Proposal) -> None:
        """Register a new unassigned course as a Proposal."""
        self._entries[str(proposal.proposal_id)] = proposal

    def get_all_lots(self) -> List[Proposal]:
        """Return all proposals currently on the Ledger."""
        return list(self._entries.values())

    def update_entry(self, updated: Proposal) -> None:
        """Write an agent's modifications back to the Ledger."""
        self._entries[str(updated.proposal_id)] = updated

    def is_auction_complete(self) -> bool:
        """Market is closed when every proposal is confirmed."""
        if not self._entries:
            return False
        return all(p.confirmed for p in self._entries.values())