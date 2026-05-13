from abc import ABC, abstractmethod
from typing import Optional
from pydantic_ai import Agent
from schemas.proposal import Proposal
from core.deps import Deps
from ledgers.auction_ledger import AuctionLedger

class BaseAgent(ABC):
    """
    The BaseAgent Contract (V2.0)
    -----------------------------
    Defines the standardized interface for all participants in the Broker-Auction.
    Ensures that the Broker remains 'ignorant' of domain-specific logic.
    """
    def __init__(self, name: str, priority: int, agent: Optional[Agent] = None):
        self.name = name
        self.priority = priority  # The Static Reputation Score (e.g., 100, 40, 30, 20)
        self._agent = agent      # The encapsulated PydanticAI Agent (for LLM-based agents)

    @abstractmethod
    def is_competent_for(self, ledger: AuctionLedger) -> Optional[Proposal]:
        """
        THE BIDDING MECHANISM:
        Evaluates the current state of the Ledger. Returns a Proposal object
        if the agent identifies a 'Lot' it is capable of improving.
        """
        pass

    @abstractmethod
    async def run(self, proposal: Proposal, deps: Deps) -> None:
        """
        THE EXECUTION MECHANISM:
        Executes the agent's logic (LLM or Hard-coded). 
        Must update the Proposal and sync it back to the Ledger via deps.
        """
        pass