import asyncio
from typing import List, Optional
from core.deps import Deps
from agents.base_agent import BaseAgent

class Controller():
    async def run_broker_auction(deps: Deps, agents: List[BaseAgent], max_cycles: int = 50):
        """
        The Broker-Auction control loop.

        Phases per cycle:
        1. Completion check — has the market cleared?
        2. Call for bids — which agents see actionable work?
        3. Stagnation check — is the system deadlocked?
        4. Arbitration — who has the highest priority bid?
        5. Contract execution — winning agent modifies the Ledger.
        """
        cycle = 0

        while cycle < max_cycles:

            # PHASE 1: COMPLETION CHECK
            # The market closes when every Proposal on the Ledger is confirmed.
            if deps.ledger.is_auction_complete():
                print(f"[MARKET CLOSED] Schedule finalized in {cycle} cycles.")
                return deps.ledger.get_all_lots()

            # PHASE 2: CALL FOR BIDS
            # Each agent inspects the Ledger independently.
            # An agent returns a Proposal if it has domain expertise to advance it.
            # An agent returns None if it sees no actionable work.
            active_bids = []
            for agent in agents:
                target_proposal = agent.is_competent_for(deps.ledger)
                if target_proposal is not None:
                    active_bids.append((agent, target_proposal))

            # PHASE 3: STAGNATION CHECK
            # No bids means no agent sees any work to do.
            # This indicates a deadlock or an unhandled Ledger state.
            if not active_bids:
                print("[AUCTION STALLED] No agents competent for current Ledger state.")
                print("[AUDIT] Current Ledger snapshot:")
                for p in deps.ledger.get_all_lots():
                    print(f"  - {p.course_id}: timeslot={p.timeslot}, "
                        f"room={p.room_id}, lecturer={p.lecturer_id}, "
                        f"confirmed={p.confirmed}")
                break

            # PHASE 4: ARBITRATION
            # The highest-priority bidder wins unconditionally.
            # If two agents bid on different proposals, priority still decides
            # which work gets done this cycle. The other proposal waits.
            winning_agent, winning_proposal = max(
                active_bids, key=lambda bid: bid[0].priority
            )

            print(f"[Cycle {cycle:03}] BIDS: "
                f"{[f'{a.name}({a.priority})' for a, _ in active_bids]}")
            print(f"[Cycle {cycle:03}] WINNER: {winning_agent.name} | "
                f"Target: {winning_proposal.course_id}")

            # PHASE 5: CONTRACT EXECUTION
            # The winning agent is granted full read/write access to the Ledger
            # via the deps context object. It calls the LLM, processes the result,
            # and writes the updated Proposal back to the Ledger.
            await winning_agent.run(winning_proposal, deps)

            cycle += 1

        if cycle >= max_cycles:
            print(f"[CRITICAL] Auction timeout at {max_cycles} cycles. "
                f"Possible infinite rejection loop in Eraser Protocol.")
            unconfirmed = [p for p in deps.ledger.get_all_lots() if not p.confirmed]
            print(f"[CRITICAL] {len(unconfirmed)} proposals unresolved.")