from abc import ABC, abstractmethod
from typing import Optional, Any
from pydantic_ai import Agent

from schemas import Proposal
from core.deps import Deps
from ledgers.auction_ledger import AuctionLedger

class BaseAgent(ABC):
    """
    Defines the standardized interface for all participants in the Broker-Auction.
    Ensures that the Broker remains 'ignorant' of domain-specific logic.
    """
    def __init__(self, name: str, priority: int, model: Any = None):
        self.name = name
        self.priority = priority  # The Static Reputation Score (e.g., 100, 40, 30, 20)
        self._model = model
        self._agent: Optional[Any] = None


    @abstractmethod
    def init_agent(self) -> Any:
        """
        Initialize a new Pydantic Agent using the model passed in
        """
        ...

    @abstractmethod
    def submit_bid(self, ledger: AuctionLedger) -> Optional[Proposal]:
        """
        THE BIDDING MECHANISM:
        Evaluates the current state of the Ledger. Returns a Proposal object
        if the agent identifies a 'Lot' it is capable of improving.
        """
        ...

    @abstractmethod
    async def run(self, proposal: Proposal, deps: Deps) -> None:
        """
        THE EXECUTION MECHANISM:
        Executes the agent's logic (LLM or Hard-coded). 
        Must update the Proposal and sync it back to the Ledger via deps.
        """
        ...