from typing import Optional, Any, override
from pydantic import BaseModel
from pydantic_ai import Agent
from datetime import datetime, timezone

from core.deps import Deps
from schemas import Proposal, TimeSlot
from .base_agent import BaseAgent

from ledgers.auction_ledger import AuctionLedger

class CourseAgent(BaseAgent):
    def __init__(self, model: Any):
        super().__init__(name="CourseAgent", priority=40, model=model)
        self.init_agent(model)

    @override
    def init_agent(self, model):
        self._agent = Agent(
            model=model,
            deps_type=Deps,
            output_type=Proposal,
            system_prompt="""
                You are the Temporal Allocation Agent in a Broker-Auction Scheduling System.

                Your ONLY responsibility is to assign a valid timeslot to the provided Proposal.

                Rules:
                - You MUST select a timeslot that falls within school operating hours.
                - You MUST NOT schedule during the lunch break.
                - You must allocate the time based on the number of hours for the course
                - You MUST check the existing confirmed proposals on the Ledger to avoid
                assigning a timeslot that is already taken by another course.
                - You MUST NOT modify the room_id or lecturer_id fields — leave them as None.
                - You MUST respect the school_days defined in the policy.

                Return the full Proposal object with only the course_id and timeslot field populated.
            """
        )

    @override
    def submit_bid(self, ledger: AuctionLedger) -> Optional[Proposal]:
        """
        BIDDING MECHANISM:
        The CourseAgent bids ...
        """        
        return next(
            (p for p in ledger.get_all_lots() if p.timeslot is None), None
        )

    @override
    async def run(self, proposal: Proposal, deps: Deps) -> Proposal:
        # -- get latest updates
        confirmed_proposals = [
            p.model_dump() for p in deps.ledger.get_all_lots()
            if p.timeslot is not None and p.proposal_id != proposal.proposal_id
        ]

        prompt = f"""
            TARGET PROPOSAL:
            {proposal.model_dump_json()}

            COURSES:
            {deps.courses}

            SCHOOL POLICY:
            {deps.policy}

            CONFIRMED PROPOSALS (avoid these timeslots):
            {confirmed_proposals}
        """

        result = await self._agent.run(user_prompt=prompt, deps=deps)
        proposal = result.output

        return proposal, result.response.thinking
