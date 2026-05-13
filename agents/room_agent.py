from typing import Optional, Any
from datetime import datetime
from pydantic import BaseModel
from pydantic_ai import Agent

from .base_agent import BaseAgent
from schemas.proposal import Proposal
from core.deps import Deps 
from ledgers.auction_ledger import AuctionLedger

# 1. ENCAPSULATED OUTPUT SCHEMA
# Only the RoomAgent needs to know about this structure.
class RoomResult(BaseModel):
    room_id: str


class RoomAgent(BaseAgent):
    def __init__(self, model: Any):
        # We pass the internal room_ai instance to the base class.
        # 2. ENCAPSULATED AGENT INITIALIZATION
        # Instructions (System Prompt) and Output Type stay here.
        self._agent = Agent(
            model=model,
            output_type=RoomResult,
            system_prompt=f"""
                "You are the Spatial Allocation Agent. Your ONLY job is to assign a valid "
                "room_id to the provided Proposal. DO NOT alter the timeslot or lecturer. "
                "You MUST select a room from the provided catalog and verify capacity."
            """
        )

        # Priority 30: Spatial Specialist as per V2.0 Specs.
        super().__init__(name="RoomAgent", priority=30)


    def is_competent_for(self, ledger: AuctionLedger) -> Optional[Proposal]:
        """
        BIDDING MECHANISM:
        The RoomAgent bids if a proposal has a timeslot but lacks a room.
        """
        # Priority Bid: Repairing lots that failed Policy validation
        failed = next((p for p in ledger.get_all_lots() 
                      if p.timeslot and not p.room_id and p.failure_context), None)
        if failed: 
            return failed

        # Standard Bid: Fresh lots ready for room allocation
        # return next((p for p in ledger.get_all_lots() 
        #             if p.timeslot and not p.room_id and not p.confirmed), None)
        for p in ledger.get_all_lots():
            # Check all conditions explicitly
            if p.timeslot and not p.room_id and not p.confirmed:
                return p  # Exit early and return the first match
            
        return None  # Explicitly return None if no match is found

    async def run(self, proposal: Proposal, deps: Deps) -> None:
        """
        EXECUTION MECHANISM:
        Uses the internal room_ai's instructions + dynamic market data prompt.
        """
        rooms_catalog = [r.model_dump() for r in deps.rooms]
        # Only check confirmed lots to avoid collisions with finalized state
        current_locks = [
            p.model_dump() for p in deps.ledger.get_all_lots() 
            if p.room_id and p.confirmed
        ]
        
        # 2. Data as the Agent Prompt
        agent_prompt = self._build_agent_prompt(proposal, rooms_catalog, current_locks)

        # 3. Execute Agent Call
        result = await self._agent.run(agent_prompt)
        
        # 4. Update the Ledger (The Blackboard)
        proposal.room_id = result.data.room_id
        proposal.last_updated = datetime.utcnow()
        deps.ledger.update_entry(proposal)

    def _build_agent_prompt(self, proposal, rooms, locks) -> str:
        """
        Formats the current Blackboard state into a string for the Agent Prompt.
        """
        penalty_context = ""
        if proposal.failure_context:
            penalty_context = f"\nCRITICAL: PREVIOUS ATTEMPT REJECTED: {proposal.failure_context}\n"

        return f"""
        {penalty_context}
        TARGET LOT:
        {proposal.model_dump_json()}

        AVAILABLE ROOMS:
        {rooms}

        CONFIRMED ALLOCATIONS (COLLISION LIST):
        {locks}
        """