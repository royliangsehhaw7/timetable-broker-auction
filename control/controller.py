from typing import List, Optional
from core.logger import logger

from core.deps import Deps
from agents.base_agent import BaseAgent
from agents.policy_agent import PolicyAgent

MAX_RETRIES = 5

class Controller():
    async def run_broker_auction(self, deps: Deps, agents: List[BaseAgent], max_cycles: int = 200):
        cycle = 0

        while cycle < max_cycles:

            # -- Phase 1 : Completion Check
            if deps.ledger.is_auction_complete():
                logger.info(f"[MARKET CLOSED] Finalized in {cycle} cycles.")
                return deps.ledger.get_all_lots()

            # -- Phase 2: Call for bids
            active_bids = [
                (agent, proposal) for agent in agents if (proposal := agent.submit_bid(deps.ledger)) is not None
            ]

            # -- Phase 3: Stagnation Check
            if not active_bids:
                logger.critical("[AUCTION STALLED] No bids. Deadlock.")
                break

            # -- Phase 4: Arbiration
            # winning_agent, winning_proposal = max(
            #     active_bids, key=lambda bid: bid[0].priority
            # )
            winning_bid = max([(agent.priority, agent, proposal) for agent, proposal in active_bids])
            _, winning_agent, winning_proposal = winning_bid            
            logger.info(
                f"[Cycle {cycle:03}] BIDS: {[f'{a.name}({a.priority})' for a, _ in active_bids]} | "
                f"WINNER: {winning_agent.name} | Target: {winning_proposal.course_id}"
            )

            # -- Phase 5: Contract Execution
            result, thinking = await winning_agent.run(winning_proposal, deps)
            if thinking is not None:
                logger.info(f"THINKING :: {thinking.strip()}")

            # -- Phase 6: Ledger Write
            if isinstance(winning_agent, PolicyAgent) and not result.confirmed:
                result.retry_count += 1
                logger.warning(
                    f"[Cycle {cycle:03}] ERASER | {result.course_id} | "
                    f"Attempt {result.retry_count}/{MAX_RETRIES}"
                )
                if result.retry_count >= MAX_RETRIES:
                    deps.ledger.mark_unresolvable(result)
                    logger.critical(f"[Cycle {cycle:03}] UNRESOLVABLE | {result.course_id}")
                else:
                    deps.ledger.send_to_back(result)
            else:
                deps.ledger.update_entry(result)

            cycle += 1

        if cycle >= max_cycles:
            logger.critical(f"[TIMEOUT] Auction reached {max_cycles} cycle limit.")
