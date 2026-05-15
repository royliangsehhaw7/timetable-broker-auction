# PROJECT SPECIFICATION: BROKER-AUCTION BLACKBOARD SCHEDULING ENGINE (V2.0)

---

## TABLE OF CONTENTS

1. [Strategic Vision & Architectural Paradigm](#1-strategic-vision--architectural-paradigm)
2. [The Hybrid Pattern Explained](#2-the-hybrid-pattern-explained)
3. [The Broker-Auction Mechanics](#3-the-broker-auction-mechanics)
4. [The Priority System & Arbitration Logic](#4-the-priority-system--arbitration-logic)
5. [The Eraser Protocol & The Reset Loop](#5-the-eraser-protocol--the-reset-loop)
6. [Data Architecture: The Auction Ledger](#6-data-architecture-the-auction-ledger)
7. [The Imperative Broker: Orchestration Loop](#7-the-imperative-broker-orchestration-loop)
8. [Agent Interface & Implementation](#8-agent-interface--implementation)
9. [Prompt Engineering & LLM Integration](#9-prompt-engineering--llm-integration)
10. [Traceability & Audit Log](#10-traceability--audit-log)
11. [Architectural Summary](#11-architectural-summary)

---

## 1. Strategic Vision & Architectural Paradigm

### 1.1 The Problem With Legacy Scheduling

Traditional timetable schedulers are built as rigid, sequential pipelines. A central controller dictates the order of operations explicitly:

```
if room_needed:
    call_room_agent()
elif lecturer_needed:
    call_lecturer_agent()
```

This approach breaks down under the weight of real-world constraints. Every new rule — a lecturer's unavailability, a room's capacity limit, a lab requirement — forces new branching logic into the controller. The result is a fragile, monolithic codebase where the controller must understand every domain rule just to route tasks correctly. This is the "spaghetti code" problem.

### 1.2 The Solution: A Competitive Marketplace

Version 2.0 solves this by replacing the rigid pipeline with a **dynamic Multi-Agent System (MAS)**. Instead of a controller that knows everything, the system operates as a **competitive marketplace of domain experts**.

The scheduler no longer asks: *"What should happen next?"*

Instead, it asks: *"Who among the experts sees something they can fix right now?"*

Agents bid for the right to act. The broker runs the auction. Domain knowledge lives entirely within the agents, not the controller. This separation is the foundation of the entire architecture.

### 1.3 The Tripartite Architecture

The system is composed of three strictly separated components:

| Component | Role | Nature |
|-----------|------|--------|
| **The Auction Ledger** | The single source of truth. A centralized data store that all agents read from and write to. Agents never communicate directly with each other — the Ledger is the only shared space. | Passive, Stateful |
| **The Broker** | The orchestrator of the auction. It runs the control loop, calls for bids, resolves conflicts via priority, and grants execution rights. It contains zero scheduling logic. | Active, Stateless |
| **The Agents** | The domain experts. Each agent knows one job deeply. They evaluate the Ledger, bid if they see work they can do, and modify the Ledger when they win. They contain zero orchestration logic. | Active, Domain-Aware |

---

## 2. The Hybrid Pattern Explained

This architecture is a deliberate hybrid of two classical Multi-Agent System patterns: the **Blackboard Pattern** and the **Broker-Auction Pattern**. Understanding both is essential to understanding the design.

### 2.1 The Blackboard Pattern

The Blackboard pattern originates from AI research. The core idea is simple: all agents share a single, central data structure called the **Blackboard**. No agent talks to another agent directly. All communication happens by reading from and writing to the Blackboard.

In this system, the **Auction Ledger** is the Blackboard. It holds every `Proposal` — the unit of work representing a course that needs to be scheduled. Agents inspect the Ledger to decide if there is work they can do, and they write their results back to it when they complete a task.

This decouples agents entirely. The `RoomAgent` does not know the `CourseAgent` exists. It only knows that some `Proposal` objects on the Ledger are missing a `room_id`, and that is its signal to act.

### 2.2 The Broker-Auction Pattern

The Broker-Auction pattern governs *who acts and when*. In a pure Blackboard system, multiple agents might attempt to modify the same entry simultaneously, causing conflicts. The Broker-Auction prevents this by introducing a **competitive bidding round** before any agent is allowed to act.

Each cycle, the Broker:
1. Broadcasts the current state of the Ledger to all agents
2. Collects bids from agents that see actionable work
3. Resolves conflicts using a priority-based arbitration system
4. Grants exactly one agent the right to execute

This ensures that at any given moment, only one agent modifies the Ledger. Execution is strictly sequential and deterministic, even though the system behaves dynamically.

### 2.3 Why The Hybrid Works

The Blackboard provides the **shared state model** — a clean, decoupled way for agents to communicate indirectly. The Broker-Auction provides the **control model** — a fair, priority-driven mechanism for deciding who acts next.

Together, they eliminate the two core problems of legacy scheduling:

- **The spaghetti controller** — replaced by the domain-ignorant Broker
- **Race conditions and conflicts** — prevented by the single-winner auction model

---

## 3. The Broker-Auction Mechanics

### 3.1 The Auction Cycle

The Broker runs a continuous `while` loop. Each iteration is one **auction cycle**. A cycle has four distinct phases:

```
┌─────────────────────────────────────────────────────┐
│                   AUCTION CYCLE                     │
│                                                     │
│  PHASE 1: BROADCAST                                 │
│  Broker reads current Ledger state                  │
│            │                                        │
│            ▼                                        │
│  PHASE 2: CALL FOR BIDS                             │
│  Every agent evaluates Ledger via is_competent_for()│
│  Agents that see work return a Proposal (their bid) │
│            │                                        │
│            ▼                                        │
│  PHASE 3: ARBITRATION                               │
│  Broker selects the highest-priority bidder         │
│  All other bids are discarded for this cycle        │
│            │                                        │
│            ▼                                        │
│  PHASE 4: CONTRACT EXECUTION                        │
│  Winning agent's run() is called                    │
│  Agent modifies the Ledger                          │
│  Next cycle begins                                  │
└─────────────────────────────────────────────────────┘
```

### 3.2 The Bid

A **bid** is not a price. It is a declaration of competency. When an agent's `is_competent_for(ledger)` method returns a `Proposal` object, it is saying: *"I have the domain expertise to advance this specific proposal to its next state."*

If an agent has nothing to contribute given the current Ledger state, it returns `None` — it does not bid.

### 3.3 The Proposal: The Unit of Auction

The `Proposal` is the item being auctioned. It represents one course that needs a complete schedule entry. A fully resolved `Proposal` has three components assigned:

| Field | Assigned By | Meaning |
|-------|-------------|---------|
| `timeslot` | `CourseAgent` | When the course is taught |
| `room_id` | `RoomAgent` | Where the course is taught |
| `lecturer_id` | `LecturerAgent` | Who teaches the course |
| `confirmed` | `PolicyAgent` | Whether all constraints are satisfied |

A `Proposal` begins with all three fields as `None`. The auction progresses it toward a fully confirmed state, one field at a time.

### 3.4 Stagnation Detection

If no agent submits a bid in a cycle, the Broker detects a **stagnation** — a state where no agent sees any actionable work, but the schedule is not yet complete. This indicates either a deadlock or a logic gap in the agent implementations. The Broker halts and logs the event for debugging.

---

## 4. The Priority System & Arbitration Logic

### 4.1 Why Priority Is Necessary

In any given cycle, more than one agent may see work it can do. Without a resolution mechanism, the Broker would have no principled way to choose a winner. Random selection would produce non-deterministic behavior. Round-robin selection could violate data dependency rules (e.g., the `RoomAgent` acting before the `CourseAgent` has assigned a timeslot).

The **Priority System** solves this by assigning every agent a fixed integer **reputation score**. When multiple agents bid simultaneously, the highest-priority agent always wins. This is deterministic, predictable, and requires no domain knowledge from the Broker.

### 4.2 The Priority Registry

| Agent | Priority Score | Role |
|-------|---------------|------|
| `PolicyAgent` | 100 (Highest) | The Market Regulator. Validates completed drafts and enforces all scheduling constraints. Always intercepts a fully-populated Proposal before any lower agent can touch it. |
| `CourseAgent` | 40 | The Temporal Initiator. Assigns the timeslot to a Proposal. No other agent can meaningfully act until a timeslot exists. |
| `RoomAgent` | 30 | The Spatial Specialist. Assigns a physical room. Requires a timeslot to exist before it can check for conflicts. |
| `LecturerAgent` | 20 (Lowest) | The Personnel Specialist. Assigns a lecturer. Acts last because its constraints depend on both timeslot and room being confirmed. |

### 4.3 How Priority Creates Emergent Order

This is a critical architectural insight: **the agents do not know about sequencing**. There is no `step 1`, `step 2`, `step 3` hardcoded anywhere. The sequential order — `CourseAgent` → `RoomAgent` → `LecturerAgent` → `PolicyAgent` — emerges naturally from two forces:

**Force 1: Data Dependencies (Bidding Guards)**

Each agent's `is_competent_for()` method contains guards that check what fields already exist on a Proposal before it will bid:

- `CourseAgent` bids when `timeslot is None` — it can always start fresh
- `RoomAgent` bids when `timeslot exists` AND `room_id is None` — it needs a timeslot first
- `LecturerAgent` bids when `timeslot exists` AND `room_id exists` AND `lecturer_id is None` — it needs both to check conflicts
- `PolicyAgent` bids when all three fields exist AND `confirmed is False` — it only validates complete drafts

Because of these guards, early in the auction only `CourseAgent` will have anything to bid on. As it populates `timeslot` fields across proposals, `RoomAgent` gains proposals to bid on. The sequence flows from the data, not from any explicit ordering logic.

**Force 2: Priority Arbitration (Conflict Resolution)**

The priority score only comes into play when two agents *both* have valid bids in the same cycle. For example, if `CourseAgent` has just assigned a timeslot to `CS101`, and `CS202` still has an empty timeslot, both `CourseAgent` (for `CS202`) and `RoomAgent` (for `CS101`) will bid simultaneously. The priority score breaks the tie: `CourseAgent` (40) beats `RoomAgent` (30), ensuring temporal assignments are prioritized before spatial ones. This prevents fragmented partial states from accumulating.

The `PolicyAgent`'s score of 100 guarantees it always intercepts a complete draft before any lower agent can re-process it. Without this, a `CourseAgent` could theoretically re-bid on a completed but unconfirmed Proposal and overwrite a valid timeslot.

### 4.4 Priority Is Static, Not Dynamic

Agent priority scores are fixed at initialization. They do not change based on performance, retry count, or system state. This is deliberate — static priority ensures the arbitration logic remains deterministic and auditable at all times.

---

## 5. The Eraser Protocol & The Reset Loop

### 5.1 The Problem: LLM Hallucinations as Scheduling Errors

Because agents are powered by LLMs, they can produce invalid outputs. A `RoomAgent` might assign a room that is already booked. A `LecturerAgent` might assign a lecturer whose schedule conflicts with the timeslot. These are not crashes — they are semantically invalid states that pass type validation but violate domain rules.

Traditional architectures handle this with `try/except` chains, rollback logic, or manual state repair. The Broker-Auction architecture handles it differently: **through state destruction and re-auction**.

### 5.2 The Eraser Protocol Defined

The Eraser Protocol is the system's self-correction mechanism. It is executed exclusively by the `PolicyAgent` when it detects a constraint violation in a completed draft. The protocol has four steps:

**Step 1 — Detection**

The `PolicyAgent` wins the auction (priority 100 guarantees this whenever a full draft exists). It calls `policy.validate_proposal()`, which checks the proposal against all domain rules: room conflicts, lecturer unavailability, time constraint violations, capacity mismatches, and any other active policies.

**Step 2 — Destruction**

If violations are found, the `PolicyAgent` does not attempt to fix them. It is not a repair agent — it is an auditor. It wipes the offending fields back to `None`:

```python
proposal.timeslot = None
proposal.room_id = None
proposal.lecturer_id = None
proposal.confirmed = False
```

The degree of destruction can be targeted. A timeslot conflict requires wiping `timeslot`, `room_id`, and `lecturer_id` (since all downstream fields depend on the timeslot). A room capacity issue only requires wiping `room_id` and `lecturer_id`. The `PolicyAgent`'s validation logic determines the appropriate scope of erasure.

**Step 3 — The Negative Review (Penalty Box)**

Before releasing the proposal back to the market, the `PolicyAgent` writes the reason for rejection into the `failure_context` field:

```python
proposal.failure_context = "REJECTED: Room R101 already booked for PHY200 at Mon 09:00"
```

This is the **Negative Review** — a machine-readable audit note that will be injected into the retrying agent's LLM prompt in the next cycle.

**Step 4 — Ledger Update**

The destroyed, annotated proposal is written back to the Ledger. The `PolicyAgent`'s work is done.

### 5.3 The Reset Loop: Why Re-Auction Is Automatic

This is where the elegance of the Broker-Auction pattern becomes clear. After the Eraser Protocol fires, **no special recovery logic is needed**. The system does not need a "retry" command, a "rewind" function, or a state machine transition.

Because the proposal's fields are now `None` again, it looks identical to a fresh, unprocessed proposal from the Broker's perspective. On the very next cycle, the normal auction logic re-applies:

1. The Broker broadcasts the Ledger
2. `CourseAgent` (or `RoomAgent`, depending on which fields were wiped) sees a proposal with `None` fields that match its bidding guard
3. It bids, wins (since lower-priority agents can't bid on incomplete proposals), and executes
4. The LLM prompt for the retrying agent now includes the `failure_context` warning, forcing it to reason a different path

The re-auction is not a special mode. It is the normal auction, applied to a proposal that has been reset to an earlier state. The auction loop itself is the retry mechanism.

### 5.4 The Feedback Loop Visualized

```
┌──────────────────────────────────────────────────────────────────┐
│                      THE RESET LOOP                              │
│                                                                  │
│  CourseAgent assigns timeslot ──────────────────────────────┐   │
│       ▲                                                      │   │
│       │                                                      ▼   │
│       │                                           RoomAgent assigns room_id
│       │                                                      │   │
│       │                                                      ▼   │
│  [failure_context                              LecturerAgent assigns lecturer_id
│   injected into                                              │   │
│   next LLM prompt]                                           ▼   │
│       │                                           PolicyAgent validates
│       │                                                      │   │
│       │                                         ┌────────────┴──┐│
│       │                                         │               ││
│       │                                    [VALID]         [INVALID]│
│       │                                         │               ││
│       │                                         ▼               ▼│
│       │                                  confirmed=True   ERASER │
│       │                                                  PROTOCOL│
│       │                                                      │   │
│       └──────────────────── fields reset to None ───────────┘   │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

### 5.5 Infinite Loop Protection

The `max_cycles` parameter in the Broker loop acts as an absolute circuit breaker. If the same proposal is rejected repeatedly — for example, if the LLM consistently ignores the `failure_context` — the system will eventually hit the cycle limit and halt with a `CRITICAL` log entry.

For more granular protection, a retry counter can be tracked per proposal. If a single proposal exceeds a defined rejection threshold (e.g., 5 Eraser events), it can be flagged as `unresolvable` and skipped, allowing the rest of the schedule to complete.

---

## 6. Data Architecture: The Auction Ledger

### 6.1 Overview

The Auction Ledger (`core/ledger.py`) is the Blackboard implementation. It is the only stateful component in the application. All agents interact with the schedule exclusively through the Ledger — never through direct method calls to each other, and never through shared global variables.

### 6.2 Pydantic Model Specifications

All data objects use strict Pydantic v2 schemas. This ensures runtime type safety, clean validation error messages, and seamless JSON serialization for LLM prompt injection.

#### 6.2.1 The Timeslot Schema

```python
from pydantic import BaseModel
from typing import Literal
from datetime import time

class Timeslot(BaseModel):
    day_of_week: Literal["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
    start_time: time
    end_time: time
```

#### 6.2.2 The Proposal Schema (The Auction Lot)

The `Proposal` is the core unit of work. It begins empty and is progressively populated by auction winners.

```python
from pydantic import BaseModel, Field
from typing import Optional
from uuid import UUID, uuid4
from datetime import datetime, timezone

class Proposal(BaseModel):
    proposal_id: UUID = Field(default_factory=uuid4)
    course_id: str  # Foreign key to deps.courses

    # Mutable State Fields — populated by auction winners
    timeslot: Optional[Timeslot] = None
    room_id: Optional[str] = None
    lecturer_id: Optional[str] = None

    # State Machine Metadata
    confirmed: bool = False
    failure_context: Optional[str] = None  # Negative review from PolicyAgent
    last_updated: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
```

**Key design notes:**

- `proposal_id` uses `uuid4` to guarantee uniqueness even across multi-session courses
- `failure_context` is `None` on a clean proposal and populated only after an Eraser event — its presence is the signal to retrying agents that a previous attempt failed
- `last_updated` uses timezone-aware UTC to prevent deprecation warnings in Python 3.12+

#### 6.2.3 Resource Entity Schemas

```python
class Room(BaseModel):
    id: str
    name: str
    capacity: int
    room_type: str  # e.g. "lecture_hall", "lab", "seminar_room"

class Lecturer(BaseModel):
    id: str
    name: str
    expertise: list[str]
    unavailable_slots: list[Timeslot] = []

class Course(BaseModel):
    id: str
    name: str
    lab_required: bool
    hours: int
```

#### 6.2.4 The Policy Schema

```python
class Policy(BaseModel):
    school_days: list[Literal["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]]
    school_start_time: time = time(8, 0)
    school_end_time: time = time(16, 0)
    lunch_break_start: time = time(12, 0)
    lunch_break_end: time = time(13, 0)
```

Note: `school_days` is a `list` — a school operates on multiple days, not one. A scalar `Literal` here would be a type error.

### 6.3 The AuctionLedger Class

```python
from typing import Dict, List
from .models import Proposal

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
```

**Key design note:** The Ledger is keyed by `proposal_id` (UUID), not `course_id`. This supports multi-session courses — a course requiring 3 hours per week generates 3 separate `Proposal` entries, each with a unique `proposal_id` but the same `course_id`. Keying by `course_id` would cause silent overwrites.

### 6.4 The Deps Context Object

`deps.py` is the **contract package** — the complete context payload delivered to a winning agent when it is granted execution rights. It bundles immutable resource catalogs with a reference to the mutable Ledger.

```python
from pydantic.dataclasses import dataclass
from pydantic import ConfigDict
from .models import Course, Room, Lecturer, Policy
from .ledger import AuctionLedger

@dataclass(config=ConfigDict(arbitrary_types_allowed=True))
class Deps:
    """
    The context carrier for winning agents.
    - Resource catalogs (courses, rooms, lecturers, policy) are read-only snapshots.
    - The Ledger reference is read/write — agents modify state through it.
    """
    courses: list[Course]
    rooms: list[Room]
    lecturers: list[Lecturer]
    policy: Policy
    ledger: AuctionLedger
```

The `@dataclass` decorator is used over a plain class for two reasons: it enforces field declaration discipline and integrates cleanly with PydanticAI's dependency injection interface when passing context to LLM tool calls.

---

## 7. The Imperative Broker: Orchestration Loop

### 7.1 Design Philosophy

The Broker is deliberately ignorant. It does not know what a `Course` is, what a `Timeslot` means, or what makes a valid schedule. It only knows how to run an auction. This strict ignorance is what makes the architecture extensible — adding a new agent type requires zero changes to the Broker.

### 7.2 Implementation

```python
import asyncio
from typing import List
from .models import Deps
from agents.base_agent import BaseAgent

async def run_broker_auction(
    deps: Deps,
    agents: List[BaseAgent],
    max_cycles: int = 200
):
    """
    The Broker-Auction control loop.

    Phases per cycle:
    1. Completion check — has the market cleared?
    2. Call for bids — which agents see actionable work?
    3. Stagnation check — is the system deadlocked?
    4. Arbitration — who has the highest priority bid?
    5. Contract execution — winning agent returns updated Proposal.
    6. Ledger write — Broker commits the result to the Ledger.
    """
    cycle = 0

    while cycle < max_cycles:

        # PHASE 1: COMPLETION CHECK
        if deps.ledger.is_auction_complete():
            print(f"[MARKET CLOSED] Schedule finalized in {cycle} cycles.")
            return deps.ledger.get_all_lots()

        # PHASE 2: CALL FOR BIDS
        active_bids = []
        for agent in agents:
            target_proposal = agent.is_competent_for(deps.ledger)
            if target_proposal is not None:
                active_bids.append((agent, target_proposal))

        # PHASE 3: STAGNATION CHECK
        if not active_bids:
            print("[AUCTION STALLED] No agents competent for current Ledger state.")
            print("[AUDIT] Current Ledger snapshot:")
            for p in deps.ledger.get_all_lots():
                print(f"  - {p.course_id}: timeslot={p.timeslot}, "
                      f"room={p.room_id}, lecturer={p.lecturer_id}, "
                      f"confirmed={p.confirmed}")
            break

        # PHASE 4: ARBITRATION
        winning_agent, winning_proposal = max(
            active_bids, key=lambda bid: bid[0].priority
        )

        print(f"[Cycle {cycle:03}] BIDS: "
              f"{[f'{a.name}({a.priority})' for a, _ in active_bids]}")
        print(f"[Cycle {cycle:03}] WINNER: {winning_agent.name} | "
              f"Target: {winning_proposal.course_id}")

        # PHASE 5: CONTRACT EXECUTION
        # The winning agent returns the updated Proposal.
        # The agent must NOT write to the Ledger directly.
        updated_proposal = await winning_agent.run(winning_proposal, deps)

        # PHASE 6: LEDGER WRITE
        # The Broker is the sole writer to the Ledger after agent execution.
        deps.ledger.update_entry(updated_proposal)

        cycle += 1

    if cycle >= max_cycles:
        print(f"[CRITICAL] Auction timeout at {max_cycles} cycles.")
        unconfirmed = [p for p in deps.ledger.get_all_lots() if not p.confirmed]
        print(f"[CRITICAL] {len(unconfirmed)} proposals unresolved.")
```

---

## 8. Agent Interface & Implementation

### 8.1 The BaseAgent Contract

All agents must inherit from `BaseAgent`. This guarantees the Broker can interact with any agent through a uniform interface, regardless of what domain it handles.

```python
from abc import ABC, abstractmethod
from typing import Optional
from blackboard.blackboard import AuctionLedger
from schemas.timetable import Proposal
from core.deps import Deps
from pydantic_ai import Agent

class BaseAgent(ABC):
    def __init__(self, name: str, priority: int, agent: Agent):
        self.name = name
        self.priority = priority  # Static reputation score — never changes at runtime
        self._agent = agent       # The PydanticAI agent instance wrapping the LLM

    @abstractmethod
    def is_competent_for(self, ledger: AuctionLedger) -> Optional[Proposal]:
        """
        THE BIDDING MECHANISM.

        Evaluates the current Ledger state and returns a Proposal if this
        agent has domain expertise to advance it. Returns None to abstain.

        This method must be fast and side-effect-free. It must not modify
        the Ledger. It is called every cycle for every agent.
        """
        pass

    @abstractmethod
    async def run(self, proposal: Proposal, deps: Deps) -> Proposal:
        """
        THE EXECUTION MECHANISM.

        Called only when this agent wins the auction cycle. Interacts with
        the LLM, processes the structured Proposal output, and returns the
        updated Proposal to the Broker.

        The agent must ONLY populate its own responsible field.
        The Broker owns the Ledger write after this method returns.
        """
        pass
```

### 8.2 CourseAgent (Priority: 40) — The Temporal Initiator

The `CourseAgent` is responsible for assigning a `Timeslot` to each proposal. It is the first meaningful actor in the emergent sequence because no other scheduling agent can bid until a timeslot exists.

**Bidding Logic:**

```python
from pydantic_ai import Agent
from .base_agent import BaseAgent
from schemas.timetable import Proposal
from core.deps import Deps
from blackboard.blackboard import AuctionLedger
from typing import Optional

SYSTEM_PROMPT = """
You are the Temporal Allocation Agent in a Broker-Auction Scheduling System.

Your ONLY responsibility is to assign a valid timeslot to the provided Proposal.

Rules:
- You MUST select a timeslot that falls within school operating hours.
- You MUST NOT schedule during the lunch break.
- You MUST check the existing confirmed proposals on the Ledger to avoid
  assigning a timeslot that is already taken by another course.
- You MUST NOT modify the room_id or lecturer_id fields — leave them as None.
- You MUST respect the school_days defined in the policy.

Return the full Proposal object with only the timeslot field populated.
"""

# course_agent = Agent(
#     model="gemini-...",
#     output_type=Proposal,
#     deps_type=Deps,
#     system_prompt=SYSTEM_PROMPT,
# )

class CourseAgent(BaseAgent):
    def __init__(self, model):
        super().__init__(name="CourseAgent", priority=40, model)

        self_agent = Agent(
            model=model,
            deps_type=Deps,
            output_type=Proposal
            system_prompt = SYSTEM_PROMPT
        )

    def is_competent_for(self, ledger: AuctionLedger) -> Optional[Proposal]:
        # Priority bid: previously rejected proposals first.
        # The failure_context carries the negative review from PolicyAgent,
        # which will be injected into the LLM prompt to guide a conflict-aware retry.
        failed = next(
            (p for p in ledger.get_all_lots()
             if p.timeslot is None and p.failure_context is not None),
            None
        )
        if failed:
            return failed

        # Standard bid: any fresh proposal with no timeslot assigned.
        return next(
            (p for p in ledger.get_all_lots() if p.timeslot is None),
            None
        )

    async def run(self, proposal: Proposal, deps: Deps) -> Proposal:
        confirmed_proposals = [
            p.model_dump() for p in deps.ledger.get_all_lots() if p.confirmed
        ]

        prompt_parts = [
            f"Assign a timeslot to the following proposal:\n{proposal.model_dump_json(indent=2)}",
            f"\nSchool Policy:\n{deps.policy.model_dump_json(indent=2)}",
            f"\nAlready confirmed proposals (avoid these timeslots):\n{confirmed_proposals}",
        ]

        if proposal.failure_context:
            prompt_parts.insert(0,
                f"⚠️ WARNING: PREVIOUS ATTEMPT REJECTED\n"
                f"REASON: {proposal.failure_context}\n"
                f"INSTRUCTION: You must reason a different timeslot that avoids "
                f"this exact conflict. Do not repeat the rejected choice.\n"
            )

        prompt = "\n".join(prompt_parts)

        try:
            result = await self._agent.run(prompt, deps=deps)
            proposal.timeslot = result.output.timeslot
            proposal.failure_context = None
            return proposal

        except Exception as e:
            proposal.failure_context = f"AGENT ERROR: {str(e)}"
            return proposal
```

**Execution Strategy:**

- Receives the full Ledger snapshot to check for timeslot conflicts with already-confirmed proposals
- If `failure_context` is present, the LLM prompt is prepended with the rejection reason and instructed to avoid the previously attempted slot
- Returns a `Timeslot` object via structured output; Broker writes it back to the Ledger

### 8.3 RoomAgent (Priority: 30) — The Spatial Specialist

The `RoomAgent` assigns a physical room to a proposal that already has a timeslot. It cannot act before `CourseAgent` because it needs the timeslot to check for room booking conflicts.

**Bidding Logic:**

```python
from pydantic_ai import Agent
from .base_agent import BaseAgent
from schemas.timetable import Proposal
from core.deps import Deps
from blackboard.blackboard import AuctionLedger
from typing import Optional

SYSTEM_PROMPT = """
You are the Spatial Allocation Agent in a Broker-Auction Scheduling System.

Your ONLY responsibility is to assign a valid room_id to the provided Proposal.

Rules:
- You MUST select a room from the provided rooms list in the context.
- You MUST NOT modify the timeslot or lecturer_id fields.
- You MUST verify the room capacity is sufficient for the course student count.
- You MUST verify the room type matches the course requirement (lab vs lecture).
- You MUST check the existing confirmed proposals to avoid double-booking the
  room at the same timeslot.

Return the full Proposal object with only the room_id field populated.
"""

room_agent = Agent(
    model="gemini-...",
    output_type=Proposal,
    deps_type=Deps,
    system_prompt=SYSTEM_PROMPT,
)

class RoomAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            name="RoomAgent",
            priority=30,
            agent=room_agent,
        )

    def is_competent_for(self, ledger: AuctionLedger) -> Optional[Proposal]:
        # Bids only when a timeslot exists but no room has been assigned.
        # A proposal with no timeslot is invisible to this agent.
        return next(
            (p for p in ledger.get_all_lots()
             if p.timeslot is not None and p.room_id is None),
            None
        )

    async def run(self, proposal: Proposal, deps: Deps) -> Proposal:
        confirmed_proposals = [
            p.model_dump() for p in deps.ledger.get_all_lots() if p.confirmed
        ]

        prompt_parts = [
            f"Assign a room to the following proposal:\n{proposal.model_dump_json(indent=2)}",
            f"\nAvailable Rooms:\n{[r.model_dump() for r in deps.rooms]}",
            f"\nAlready confirmed proposals (avoid room conflicts):\n{confirmed_proposals}",
        ]

        if proposal.failure_context:
            prompt_parts.insert(0,
                f"⚠️ WARNING: PREVIOUS ATTEMPT REJECTED\n"
                f"REASON: {proposal.failure_context}\n"
                f"INSTRUCTION: You must reason a different room that avoids "
                f"this exact conflict. Do not repeat the rejected choice.\n"
            )

        prompt = "\n".join(prompt_parts)

        try:
            result = await self._agent.run(prompt, deps=deps)
            proposal.room_id = result.output.room_id
            proposal.failure_context = None
            return proposal

        except Exception as e:
            proposal.failure_context = f"AGENT ERROR: {str(e)}"
            return proposal
```

**Execution Strategy:**

- Cross-references `Course.lab_required` against `Room.room_type` to ensure lab courses get lab rooms
- Scans all confirmed proposals on the Ledger to detect room conflicts at the assigned timeslot
- Returns a `room_id` string via structured output

### 8.4 LecturerAgent (Priority: 20) — The Personnel Specialist

The `LecturerAgent` assigns a lecturer to a proposal that has both a timeslot and a room. It acts last in the emergent sequence because its conflict checks depend on both prior assignments.

**Bidding Logic:**

```python
from pydantic_ai import Agent
from .base_agent import BaseAgent
from schemas.timetable import Proposal
from core.deps import Deps
from blackboard.blackboard import AuctionLedger
from typing import Optional

SYSTEM_PROMPT = """
You are the Personnel Allocation Agent in a Broker-Auction Scheduling System.

Your ONLY responsibility is to assign a valid lecturer_id to the provided Proposal.

Rules:
- You MUST select a lecturer from the provided lecturers list in the context.
- You MUST NOT modify the timeslot or room_id fields.
- You MUST verify the lecturer's expertise matches the course requirements.
- You MUST check the lecturer's unavailable_slots against the proposal timeslot.
- You MUST ensure the lecturer does not exceed their max_hours_per_week across
  all confirmed proposals on the Ledger.

Return the full Proposal object with only the lecturer_id field populated.
"""

lecturer_agent = Agent(
    model="gemini-...",
    output_type=Proposal,
    deps_type=Deps,
    system_prompt=SYSTEM_PROMPT,
)

class LecturerAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            name="LecturerAgent",
            priority=20,
            agent=lecturer_agent,
        )

    def is_competent_for(self, ledger: AuctionLedger) -> Optional[Proposal]:
        # Bids only when both timeslot AND room exist but lecturer is missing.
        # The timeslot guard is critical — a proposal could have a room_id
        # without a timeslot after a partial Eraser wipe, which would be
        # an invalid state for lecturer assignment.
        return next(
            (p for p in ledger.get_all_lots()
             if p.timeslot is not None
             and p.room_id is not None
             and p.lecturer_id is None),
            None
        )

    async def run(self, proposal: Proposal, deps: Deps) -> Proposal:
        confirmed_proposals = [
            p.model_dump() for p in deps.ledger.get_all_lots() if p.confirmed
        ]

        prompt_parts = [
            f"Assign a lecturer to the following proposal:\n{proposal.model_dump_json(indent=2)}",
            f"\nAvailable Lecturers:\n{[l.model_dump() for l in deps.lecturers]}",
            f"\nAlready confirmed proposals (check hours and availability):\n{confirmed_proposals}",
        ]

        if proposal.failure_context:
            prompt_parts.insert(0,
                f"⚠️ WARNING: PREVIOUS ATTEMPT REJECTED\n"
                f"REASON: {proposal.failure_context}\n"
                f"INSTRUCTION: You must reason a different lecturer that avoids "
                f"this exact conflict. Do not repeat the rejected choice.\n"
            )

        prompt = "\n".join(prompt_parts)

        try:
            result = await self._agent.run(prompt, deps=deps)
            proposal.lecturer_id = result.output.lecturer_id
            proposal.failure_context = None
            return proposal

        except Exception as e:
            proposal.failure_context = f"AGENT ERROR: {str(e)}"
            return proposal
```

**Execution Strategy:**

- Cross-references `Lecturer.expertise` against `Course` requirements
- Checks `Lecturer.unavailable_slots` against the proposal's assigned timeslot
- Returns a `lecturer_id` string via structured output

### 8.5 PolicyAgent (Priority: 100) — The Market Regulator

The `PolicyAgent` is the critic. Its priority of 100 guarantees it always intercepts a complete draft — one with all three fields populated — before any lower-priority agent can touch it. It does not use an LLM. All validation is deterministic rule-checking.

```python
from .base_agent import BaseAgent
from schemas.timetable import Proposal
from core.deps import Deps
from blackboard.blackboard import AuctionLedger
from typing import Optional

class PolicyAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            name="PolicyAgent",
            priority=100,
            agent=None,  # No LLM — validation is deterministic
        )

    def is_competent_for(self, ledger: AuctionLedger) -> Optional[Proposal]:
        # Bids only on complete, unconfirmed drafts.
        # A proposal missing any field is not ready for validation.
        return next(
            (p for p in ledger.get_all_lots()
             if p.timeslot is not None
             and p.room_id is not None
             and p.lecturer_id is not None
             and not p.confirmed),
            None
        )

    async def run(self, proposal: Proposal, deps: Deps) -> Proposal:
        errors = deps.policy.validate_proposal(
            proposal, deps.ledger.get_all_lots()
        )

        if not errors:
            # Proposal passes all constraints. Confirm it.
            proposal.confirmed = True
            proposal.failure_context = None
        else:
            # ERASER PROTOCOL: Write the rejection reason first,
            # then wipe all assigned fields. The proposal re-enters
            # the auction as if fresh, but carries the negative review
            # for the retrying agent's LLM prompt.
            proposal.failure_context = f"REJECTED: {', '.join(errors)}"
            proposal.timeslot = None
            proposal.room_id = None
            proposal.lecturer_id = None
            proposal.confirmed = False

        return proposal
```

---

## 9. Prompt Engineering & LLM Integration

### 9.1 System Instructions — Strict Role Boundaries

Every LLM-powered agent receives a system prompt that rigidly defines its scope. This prevents the LLM from "helping" by performing work outside its lane — which would violate the SRP and potentially corrupt proposals mid-auction.

**Example — RoomAgent System Prompt:**
```
You are the Spatial Allocation Agent in a Broker-Auction Scheduling System.

Your ONLY responsibility is to assign a valid room_id to the provided Proposal.

Rules:
- You MUST select a room from the provided rooms list in the context.
- You MUST NOT modify the timeslot or the lecturer_id fields.
- You MUST verify the room type matches the course requirement (lab vs lecture).
- You MUST check the existing confirmed proposals to avoid double-booking the room
  at the same timeslot.

Return ONLY a structured JSON object matching the RoomAssignment schema.
Do not explain your reasoning in the response body.
```

### 9.2 Dynamic Context Injection

When an agent wins the auction, its `run()` method constructs a context-rich prompt dynamically from the current Ledger state. The prompt includes:

- **The Target Proposal**: The specific proposal the agent is working on, serialized as JSON
- **The Resource Catalogs**: The full list of available rooms, lecturers, or timeslots (depending on the agent)
- **The Confirmed Ledger**: All already-confirmed proposals, so the agent can check for conflicts
- **The Policy**: School hours, lunch breaks, and any active constraints
- **The Penalty Warning** (if applicable): Injected only when `failure_context` is not `None`

**Penalty Warning Template:**
```
⚠️ WARNING: PREVIOUS ATTEMPT REJECTED

Your previous assignment for this proposal was invalidated by the Policy Auditor.

REASON: {proposal.failure_context}

INSTRUCTION: You must explicitly reason about a different assignment that avoids
this exact conflict. Do not repeat the rejected choice.
```

### 9.3 Structured Output Enforcement

All LLM-powered agents use `Proposal` as their `output_type`. The agent receives the current `Proposal`, the LLM populates only its responsible fields, and returns the full `Proposal` object back to the Broker. This keeps the interface uniform across all agents and eliminates unnecessary intermediate schemas.

The PydanticAI agent is declared with `Proposal` as the output type:

```python
from pydantic_ai import Agent
from .models import Proposal, Deps

agent = Agent(
    model="gemini-...",
    output_type=Proposal,
    deps_type=Deps,
)
```

---

## 10. Traceability & Audit Log

### 10.1 The Black Box Problem in MAS

A known risk of Multi-Agent Systems is the **black box effect** — the system produces a result, but it is difficult to reconstruct how it got there. With LLMs involved, this risk is amplified. The audit log is the primary defense against it.

### 10.2 Log Specification

The Broker must emit a structured log entry at every phase of every cycle. This provides a complete, human-readable trace of every bid, every winner, and every Eraser event.

### 10.3 Example Trace — Including an Eraser Event

```
[Cycle 001] BROKER: Call for bids issued.
[Cycle 001] BIDS: CourseAgent(40)
[Cycle 001] WINNER: CourseAgent | Target: CS101 | Action: Assigned Timeslot Mon 09:00-10:00

[Cycle 002] BROKER: Call for bids issued.
[Cycle 002] BIDS: CourseAgent(40), RoomAgent(30)
[Cycle 002] WINNER: CourseAgent | Target: CS202 | Action: Assigned Timeslot Mon 09:00-10:00

[Cycle 003] BROKER: Call for bids issued.
[Cycle 003] BIDS: RoomAgent(30)
[Cycle 003] WINNER: RoomAgent | Target: CS101 | Action: Assigned Room R101

[Cycle 004] BROKER: Call for bids issued.
[Cycle 004] BIDS: RoomAgent(30)
[Cycle 004] WINNER: RoomAgent | Target: CS202 | Action: Assigned Room R101

[Cycle 005] BROKER: Call for bids issued.
[Cycle 005] BIDS: LecturerAgent(20)
[Cycle 005] WINNER: LecturerAgent | Target: CS101 | Action: Assigned Lecturer DR001

[Cycle 006] BROKER: Call for bids issued.
[Cycle 006] BIDS: LecturerAgent(20)
[Cycle 006] WINNER: LecturerAgent | Target: CS202 | Action: Assigned Lecturer DR001

[Cycle 007] BROKER: Call for bids issued.
[Cycle 007] BIDS: PolicyAgent(100)
[Cycle 007] WINNER: PolicyAgent | Target: CS101 | Action: CONFIRMED ✓

[Cycle 008] BROKER: Call for bids issued.
[Cycle 008] BIDS: PolicyAgent(100)
[Cycle 008] WINNER: PolicyAgent | Target: CS202
[Cycle 008] ERASER PROTOCOL EXECUTED.
[Cycle 008] REASON: "Room R101 already confirmed for CS101 at Mon 09:00-10:00"
[Cycle 008] FIELDS WIPED: timeslot, room_id, lecturer_id

[Cycle 009] BROKER: Call for bids issued.
[Cycle 009] BIDS: CourseAgent(40)
[Cycle 009] WINNER: CourseAgent | Target: CS202 | Action: Assigned NEW Timeslot Tue 10:00-11:00
[Cycle 009] NOTE: failure_context injected into prompt — conflict-aware retry.

...

[Cycle 013] WINNER: PolicyAgent | Target: CS202 | Action: CONFIRMED ✓

[MARKET CLOSED] Schedule finalized in 13 cycles.
```

This trace proves the system detected a double-booking at Cycle 8, self-corrected via the Eraser Protocol, and resolved the conflict autonomously by Cycle 13 — with no human intervention and no try/except chains.

---

## 11. Architectural Summary

### 11.1 Core Engineering Principles

**Single Responsibility Principle (SRP)**
Every component owns exactly one concern:
- The Broker orchestrates auctions — it contains no scheduling logic
- Agents schedule — they contain no orchestration logic
- The Ledger stores state — it contains no business logic
- The PolicyAgent validates — it contains no assignment logic

**Open/Closed Principle**
The system is open for extension, closed for modification. Adding a new constraint (e.g., a `LabTechnicianAgent`) requires only implementing `BaseAgent` and registering the agent with the Broker. No existing code changes.

**State-Driven Competency**
Agents do not reason about "what step am I on". They only evaluate the current snapshot of the Ledger against their internal bidding guards. Sequence is a side effect of constraints, not explicit programming.

### 11.2 What This Architecture Solves

| Problem | Solution |
|---------|----------|
| Spaghetti controller logic | Broker is domain-ignorant; logic lives in agents |
| Rigid sequential pipeline | Emergent ordering via data dependencies + priority |
| LLM hallucinations as crashes | Eraser Protocol converts bad outputs to self-correcting feedback |
| Agent-to-agent coupling | Blackboard (Ledger) as sole communication medium |
| Non-deterministic execution | Static priority arbitration guarantees determinism |
| Debugging difficulty | Full audit log traces every cycle, bid, and Eraser event |

### 11.3 File Structure
```
timetable/
├── agents/
│   ├── base_agent.py         # BaseAgent ABC — uniform agent interface
│   ├── course_agent.py       # CourseAgent — temporal initiator (priority 40)
│   ├── room_agent.py         # RoomAgent — spatial specialist (priority 30)
│   ├── lecturer_agent.py     # LecturerAgent — personnel specialist (priority 20)
│   └── policy_agent.py       # PolicyAgent — market regulator (priority 100)
├── blackboard/
│   └── blackboard.py         # AuctionLedger — the Blackboard / single source of truth
├── control/
│   └── scheduler.py          # run_broker_auction() — the Broker loop
├── core/
│   ├── data_loader.py        # Loads courses, rooms, lecturers, policy from JSON
│   ├── deps.py               # Deps — context carrier for winning agents
│   ├── logger.py             # Audit log — cycle traces, Eraser events, market close
│   └── llm_factory.py        # LLM instantiation — model config and agent wiring
├── schemas/
│   ├── timeslot.py           # Timeslot schema
│   ├── course.py             # Course schema
│   ├── room.py               # Room schema
│   ├── lecturer.py           # Lecturer schema
│   ├── policy.py             # Policy schema
│   └── timetable.py          # Proposal schema — the core auction unit
├── tools/
│   └── agent_logger.py       # PydanticAI tool for agents to emit structured log entries
├── data/
│   ├── courses.json          # Course catalog
│   ├── rooms.json            # Room catalog
│   ├── lecturers.json        # Lecturer catalog
│   └── policy.json           # School policy config
└── main.py                   # Entry point — initializes Ledger, Deps, agents, runs Broker
```

---

*End of Specification — Broker-Auction Blackboard Scheduling Engine V2.0*