from typing import Optional, List
from .base_agent import BaseAgent
from schemas import Proposal, Deps
from ledgers.auction_ledger import AuctionLedger

class CourseAgent(BaseAgent):
    def __init__(self, name: str, model: any):
        # Priority 40 as per Section 2.2 of the Spec
        super().__init__(name=name, priority=40, agent=model)

    def is_competent_for(self, ledger: AuctionLedger) -> Optional[Proposal]:
        """
        THE BIDDING MECHANISM:
        The CourseAgent bids if it finds a lot that needs a timeslot.
        It prioritizes 'failed' lots (Eraser Protocol) to repair them first.
        """
        all_lots = ledger.get_all_lots()

        # 1. Priority Bid: Lots that were wiped by PolicyAgent (Eraser Protocol)
        # These have a failure_context and no timeslot
        failed_lot = next((p for p in all_lots 
                          if p.timeslot is None and p.failure_context), None)
        if failed_lot:
            return failed_lot

        # 2. Standard Bid: Fresh lots that haven't started the process yet
        # return next((p for p in all_lots if p.timeslot is None), None)
        for p in ledger.get_all_lots():
            if p.timeslot is None:
                return p

    async def run(self, proposal: Proposal, deps: Deps) -> None:
        """
        THE EXECUTION MECHANISM:
        Calculates remaining hours and uses the LLM to pick a valid slot.
        """
        # Find the specific course data in deps to check total required hours
        course_data = next(c for c in deps.courses if c.id == proposal.course_id)
        
        # Calculate how many hours are already confirmed/filled in the ledger
        # This respects your 'hours' requirement instead of 'capacity'
        current_hours = sum(
            # Logic assumes each 'lot' or timeslot block has a duration
            1 for p in deps.ledger.get_all_lots() 
            if p.course_id == proposal.course_id and p.timeslot is not None
        )

        if current_hours >= course_data.hours:
            # If hours are met, we shouldn't have bid, but we safety check here
            return

        # Prepare context for the LLM (The "Auction Snapshot")
        system_prompt = f"""
            You are the CourseAgent for {course_data.name}.
            Your job is to assign a start_time and end_time.
            Target: {course_data.hours} total hours. Current: {current_hours}.
        """
        
        # If there's a failure_context, we force the LLM to see it
        if proposal.failure_context:
            system_prompt += f"\nWARNING: Previous bid failed: {proposal.failure_context}"

        # LLM Call (Simplified)
        # response = await self._agent.run(system_prompt, user_prompt=str(proposal))
        
        # Update the Ledger via the Broker's provided 'deps'
        # proposal.timeslot = response.timeslot 
        deps.ledger.update_entry(proposal)
