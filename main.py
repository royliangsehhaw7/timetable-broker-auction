import asyncio
from datetime import time
from pydantic import BaseModel
from pydantic_ai import Agent

from schemas import Proposal
from core.deps import Deps
from core.llm_factory import LLMFactory
from core.data_loader import load_data
from ledgers.auction_ledger import AuctionLedger

from agents import RoomAgent, CourseAgent, PolicyAgent
from control.controller import Controller


async def main():
    ledger = AuctionLedger()

    # 
    courses, rooms, lecturers, policy = load_data()

    # Register 'Lots' on the Auction Floor
    for c in courses:
        ledger.register_lot(Proposal(course_id=c.id))

    # Market Context (Shared Dependencies)
    deps = Deps(
        courses=courses,
        rooms=rooms,
        lecturers=lecturers,
        policy=policy,
        ledger=ledger
    )

    # Agent Registry (Broker's Bidder List)
    # Wrapped in our Domain Class to handle Auction Logic (is_competent_for)
    factory = LLMFactory('openrouter')
    auction_agents = [
        CourseAgent(factory.get_model('nvidia/nemotron-3-super-120b-a12b:free')),
        RoomAgent(factory.get_model('nvidia/nemotron-3-super-120b-a12b:free')),
        PolicyAgent(factory.get_model('nvidia/nemotron-3-super-120b-a12b:free'))
    ]

    print("--- STARTING BROKER-AUCTION ENGINE ---")
    
    # Execute the Imperative Broker Loop
    controller = Controller()
    final_schedule = await controller.run_broker_auction(
        deps=deps, 
        agents=auction_agents, 
        max_cycles=50
    )

    print("\n--- FINAL SCHEDULE ---")
    for p in final_schedule:
        print(f"Course: {p.course_id} | Time: {p.timeslot} | Room: {p.room_id} | Confirmed: {p.confirmed}")


if __name__ == "__main__":
    asyncio.run(main())