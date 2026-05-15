from typing import Optional, Any, override
from datetime import datetime
from pydantic import BaseModel
from pydantic_ai import Agent

from .base_agent import BaseAgent
from schemas.proposal import Proposal
from core.deps import Deps 
from ledgers.auction_ledger import AuctionLedger


class RoomAgent(BaseAgent):
    def __init__(self, model: Any):
        super().__init__(name="RoomAgent", priority=30)
        self.init_agent(model)

    @override
    def init_agent(self, model):
        self._agent = Agent(
            model=model,
            output_type=Proposal,
            system_prompt=f"""
                You are the Spatial Allocation Agent.
                Your ONLY job is to assign a valid room_id.
                
                Rules:
                - Select room_id to the provided Proposal. 
                - You MUST select a room from the provided catalog and verify capacity."
                - DO NOT alter the timeslot or lecturer. "

                Return the full Proposal object with only the room_id populated.
            """
        )

    @override
    def submit_bid(self, ledger: AuctionLedger) -> Optional[Proposal]:
        """
        BIDDING MECHANISM:
        The RoomAgent bids if a proposal has a timeslot but lacks a room.
        """
        # Check all conditions explicitly
        for p in ledger.get_all_lots():
            if p.timeslot and not p.room_id and not p.confirmed:
                return p  # Exit early and return the first match
            
        return None  # Explicitly return None if no match is found

    @override
    async def run(self, proposal: Proposal, deps: Deps) -> None:
        """
        EXECUTION MECHANISM:
        Uses the internal room_ai's instructions + dynamic market data prompt.
        """

        # -- get latest updates
        confirmed_proposals = [
            p.model_dump() for p in deps.ledger.get_all_lots() if p.confirmed
        ]
        # A room is blocked only when BOTH conditions are true:
        #   1. The confirmed proposal occupies the same timeslot as our target
        #   2. The confirmed proposal holds the same room_id
        # This is a two-key check — a room used at Mon 09:00 is free at Tue 10:00.        
        blocked_rooms = [
            {
                "room_id": p.room_id,
                "blocked_by_course": p.course_id
            }
            for p in confirmed_proposals
            if p.timeslot == proposal.timeslot and p.room_id is not None
        ]        
        
        # 2. Data as the Agent Prompt
        prompt = f"""
            TARGET PROPOSAL:
            {proposal.model_dump_json()}

            COURSE DETAILS (use lab_required to match room type):
            {deps.courses.model_dump() if course else "Unknown"}

            AVAILABLE ROOMS:
            {[r.model_dump() for r in rooms]}

            ROOMS BLOCKED AT THIS TIMESLOT ({proposal.timeslot}):
            {blocked_rooms}

            You MUST NOT assign any room_id that appears in the BLOCKED list above.
            You MUST match room type to the course requirement (lab_required field).
            All rooms not in the BLOCKED list are available for this timeslot.
        """

        # 3. Execute Agent Call
        result = await self._agent.run(prompt=prompt,deps=deps)
        proposal = result.output

        return proposal, result.response.thinking | None
