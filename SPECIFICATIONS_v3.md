# PROJECT SPECIFICATION: BROKER-AUCTION BLACKBOARD SCHEDULING ENGINE (V3.0)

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

Version 3.0 replaces the rigid pipeline with a **dynamic Multi-Agent System (MAS)**. Instead of a controller that knows everything, the system operates as a **competitive marketplace of domain experts**.

The scheduler no longer asks: *"What should happen next?"*

Instead, it asks: *"Who among the experts sees something they can fix right now?"*

Agents bid for the right to act. The Broker runs the auction. Domain knowledge lives entirely within the agents, not the controller. This separation is the foundation of the entire architecture.

### 1.3 The Tripartite Architecture

The system is composed of three strictly separated components:

| Component | Role | Nature |
|-----------|------|--------|
| **The Auction Ledger** | The single source of truth. A centralized data store that all agents read from. The Broker writes to it after every contract execution. Agents never write directly. | Passive, Stateful |
| **The Broker** | The orchestrator of the auction. Runs the control loop, calls for bids, resolves conflicts via priority, grants execution rights, and owns all Ledger writes. Contains zero scheduling logic. | Active, Stateless |
| **The Agents** | The domain experts. Each agent knows one job. They evaluate the Ledger, bid if they see work they can do, and return an updated Proposal to the Broker. They contain zero orchestration logic. | Active, Domain-Aware |

---

## 2. The Hybrid Pattern Explained

This architecture is a deliberate hybrid of two classical Multi-Agent System patterns: the **Blackboard Pattern** and the **Broker-Auction Pattern**.

### 2.1 The Blackboard Pattern

The Blackboard pattern originates from AI research. All agents share a single, central data structure called the **Blackboard**. No agent talks to another agent directly. All communication happens by reading from and writing to the Blackboard.

In this system, the **Auction Ledger** is the Blackboard. It holds every `Proposal` — the unit of work representing a course that needs to be scheduled. Agents inspect the Ledger to decide if there is work they can do, and return their results to the Broker, who writes back to the Ledger.

This decouples agents entirely. The `RoomAgent` does not know the `CourseAgent` exists. It only knows that some `Proposal` objects on the Ledger are missing a `room_id`, and that is its signal to act.

### 2.2 The Broker-Auction Pattern

The Broker-Auction pattern governs *who acts and when*. In a pure Blackboard system, multiple agents might attempt to modify the same entry simultaneously, causing conflicts. The Broker-Auction prevents this by introducing a **competitive bidding round** before any agent is allowed to act.

Each cycle, the Broker:
1. Broadcasts the current state of the Ledger to all agents
2. Collects bids from agents that see actionable work
3. Resolves conflicts using a priority-based arbitration system
4. Grants exactly one agent the right to execute
5. Writes the result back to the Ledger

This ensures that at any given moment, only the Broker modifies the Ledger. Execution is strictly sequential and deterministic, even though the system behaves dynamically.

### 2.3 Why The Hybrid Works

The Blackboard provides the **shared state model** — a clean, decoupled way for agents to communicate indirectly. The Broker-Auction provides the **control model** — a fair, priority-driven mechanism for deciding who acts next.

Together, they eliminate the two core problems of legacy scheduling:

- **The spaghetti controller** — replaced by the domain-ignorant Broker
- **Race conditions and conflicts** — prevented by the single-winner auction model

---

## 3. The Broker-Auction Mechanics

### 3.1 The Auction Cycle

The Broker runs a continuous `while` loop. Each iteration is one **auction cycle**. A cycle has six distinct phases:

```
┌─────────────────────────────────────────────────────┐
│                   AUCTION CYCLE                     │
│                                                     │
│  PHASE 1: COMPLETION CHECK                          │
│  Is every proposal confirmed? Close the market.     │
│            │                                        │
│            ▼                                        │
│  PHASE 2: CALL FOR BIDS                             │
│  Every agent evaluates Ledger via is_competent_for()│
│  Agents that see work return a Proposal (their bid) │
│            │                                        │
│            ▼                                        │
│  PHASE 3: STAGNATION CHECK                          │
│  No bids? Deadlock detected. Halt and log.          │
│            │                                        │
│            ▼                                        │
│  PHASE 4: ARBITRATION                               │
│  Broker selects the highest-priority bidder         │
│  All other bids are discarded for this cycle        │
│            │                                        │
│            ▼                                        │
│  PHASE 5: CONTRACT EXECUTION                        │
│  Winning agent's run() is called                    │
│  Agent returns updated Proposal to Broker           │
│            │                                        │
│            ▼                                        │
│  PHASE 6: LEDGER WRITE                              │
│  Broker writes result back to Ledger                │
│  Broker handles Eraser Protocol if applicable       │
│  Next cycle begins                                  │
└─────────────────────────────────────────────────────┘
```

### 3.2 The Bid

A **bid** is not a price. It is a declaration of competency. When an agent's `is_competent_for(ledger)` method returns a `Proposal` object, it is saying: *"I have the domain expertise to advance this specific proposal to its next state."*

If an agent has nothing to contribute given the current Ledger state, it returns `None` — it does not bid.

### 3.3 The Proposal: The Unit of Auction

The `Proposal` is the item being auctioned. It represents one course session that needs a complete schedule entry. A fully resolved `Proposal` has three fields assigned and is confirmed:

| Field | Assigned By | Meaning |
|-------|-------------|---------|
| `timeslot` | `CourseAgent` | When the course is taught |
| `room_id` | `RoomAgent` | Where the course is taught |
| `lecturer_id` | `LecturerAgent` | Who teaches the course |
| `confirmed` | `PolicyAgent` | Whether all constraints are satisfied |

A `Proposal` begins with all three fields as `None`. The auction progresses it toward a fully confirmed state, one field at a time.

### 3.4 Stagnation Detection

If no agent submits a bid in a cycle, the Broker detects a **stagnation** — a state where no agent sees any actionable work but the schedule is not yet complete. This indicates a deadlock or a logic gap in the agent implementations. The Broker halts and logs the event for debugging.

---

## 4. The Priority System & Arbitration Logic

### 4.1 Why Priority Is Necessary

In any given cycle, more than one agent may see work it can do. Without a resolution mechanism, the Broker would have no principled way to choose a winner. Random selection would produce non-deterministic behavior. Round-robin selection could violate data dependency rules (e.g., the `RoomAgent` acting before the `CourseAgent` has assigned a timeslot).

The **Priority System** solves this by assigning every agent a fixed integer **priority score**. When multiple agents bid simultaneously, the highest-priority agent always wins. This is deterministic, predictable, and requires no domain knowledge from the Broker.

### 4.2 The Priority Registry

| Agent | Priority Score | Role |
|-------|---------------|------|
| `PolicyAgent` | 100 (Highest) | The Market Regulator. Validates completed drafts and enforces all scheduling constraints. Always intercepts a fully-populated Proposal before any lower agent can touch it. |
| `CourseAgent` | 40 | The Temporal Initiator. Assigns the timeslot to a Proposal. No other agent can meaningfully act until a timeslot exists. |
| `RoomAgent` | 30 | The Spatial Specialist. Assigns a physical room. Requires a timeslot to exist before it can check for conflicts. |
| `LecturerAgent` | 20 (Lowest) | The Personnel Specialist. Assigns a lecturer. Acts last because its constraints depend on both timeslot and room being confirmed. |

### 4.3 How Priority Creates Emergent Order

The agents do not know about sequencing. There is no `step 1`, `step 2`, `step 3` hardcoded anywhere. The sequential order — `CourseAgent` → `RoomAgent` → `LecturerAgent` → `PolicyAgent` — emerges naturally from two forces:

**Force 1: Data Dependencies (Bidding Guards)**

Each agent's `is_competent_for()` method contains guards that check what fields already exist on a Proposal before it will bid:

- `CourseAgent` bids when `timeslot is None`
- `RoomAgent` bids when `timeslot is not None` AND `room_id is None`
- `LecturerAgent` bids when `timeslot is not None` AND `room_id is not None` AND `lecturer_id is None`
- `PolicyAgent` bids when all three fields exist AND `confirmed is False`

**Force 2: Priority Arbitration (Conflict Resolution)**

Priority only comes into play when two agents both have valid bids in the same cycle. The score breaks the tie deterministically, ensuring temporal assignments are prioritized before spatial ones.

### 4.4 Priority Is Static, Not Dynamic

Agent priority scores are fixed at initialization. They do not change based on performance, retry count, or system state. This ensures the arbitration logic remains deterministic and auditable at all times.

---

## 5. The Eraser Protocol & The Reset Loop

### 5.1 The Problem: LLM Outputs As Scheduling Errors

Because agents are powered by LLMs, they can produce invalid outputs. A `RoomAgent` might assign a room that is already booked. A `LecturerAgent` might assign a lecturer whose schedule conflicts with the timeslot. These are not crashes — they are semantically invalid states that pass type validation but violate domain rules.

### 5.2 The Eraser Protocol Defined

The Eraser Protocol is the system's self-correction mechanism. It is executed exclusively by the `PolicyAgent` when it detects a constraint violation. The protocol is simple:

**Step 1 — Detection**

`PolicyAgent` wins the auction (priority 100 guarantees this whenever a full draft exists). It calls `policy.validate_proposal()`, checking the proposal against all domain rules.

**Step 2 — Destruction**

If violations are found, `PolicyAgent` wipes the offending fields back to `None` and returns the proposal. It does not fix anything — it is an auditor, not a repair agent.

```python
proposal.timeslot = None
proposal.room_id = None
proposal.lecturer_id = None
return proposal
```

**Step 3 — Broker Takes Over**

The Broker receives the wiped proposal, recognises the Eraser event via `isinstance(winning_agent, PolicyAgent) and not result.confirmed`, increments `retry_count`, and either requeues the proposal at the back of the Ledger or marks it unresolvable if the retry budget is exhausted.

**Step 4 — Re-Auction**

The proposal re-enters the market at the back of the queue. No special mode, no retry command. The normal auction loop applies to a proposal that has been reset to an earlier state.

### 5.3 Why Back of Queue

Sending the erased proposal to the back of the Ledger is deliberate. Other proposals proceed and get confirmed. By the time the erased proposal surfaces again, the Ledger state is richer — more confirmed entries means the agent's next prompt contains more constraints, naturally guiding it toward a different, valid choice.

The correction is **emergent**. No hints, no failure messages passed to agents. The market self-corrects through state.

### 5.4 The Reset Loop Visualized

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                              THE RESET LOOP                                  │
│                                                                              │
│  CourseAgent assigns timeslot ───────────────────────────┐                   │
│       ▲                                                  │                   │
│       │                                                  ▼                   │
│       │                                      RoomAgent assigns room_id       │
│       │                                                  │                   │
│       │                                                  ▼                   │
│  [Broker sends to                          cturerAgent assigns lecturer_id   │
│   back of queue]                                         │                   │
│       │                                                  ▼                   │
│       │                                        PolicyAgent validates         │ 
│       │                                                  │                   │
│       │                                         ┌────────┴────────┐          │
│       │                                         │                 │          │
│       │                                      [VALID]           [INVALID]     │
│       │                                         │                 │          │
│       │                                         ▼                 ▼          │
│       │                                  confirmed=True        ERASER        │
│       │                                                       PROTOCOL       │
│       │                                                           │          │
│       └────────────── fields reset to None, sent to back ─────────┘          │
│                                                                              │
└──────────────────────────────────────────────────────────────────────────────┘
```

### 5.5 Circuit Breaker

`retry_count` is tracked on the `Proposal` itself. If a single proposal exceeds `MAX_RETRIES` erasure events, the Broker marks it `unresolvable = True`. The Ledger's `get_all_lots()` filters out unresolvable proposals, making them invisible to all agents. The auction continues for remaining proposals. The system closes the market when all resolvable proposals are confirmed.

---

## 6. Data Architecture: The Auction Ledger

### 6.1 Overview

The Auction Ledger is the Blackboard implementation. It is the only stateful component in the application. All agents interact with the schedule exclusively through the Ledger — never through direct method calls to each other, and never through shared global variables. The Broker is the sole writer to the Ledger.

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

#### 6.2.2 The Proposal Schema

The `Proposal` is a pure scheduling data contract. It carries no failure messages, no recovery hints, and no agent-facing retry metadata. `retry_count` and `unresolvable` are Broker operational fields persisted on the proposal for Ledger consistency — agents read neither.

```python
from pydantic import BaseModel, Field
from typing import Optional
from uuid import UUID, uuid4
from datetime import datetime, timezone

class Proposal(BaseModel):
    proposal_id: UUID = Field(default_factory=uuid4)
    course_id: str

    # Mutable state — populated progressively by auction winners
    timeslot: Optional[Timeslot] = None
    room_id: Optional[str] = None
    lecturer_id: Optional[str] = None

    # Lifecycle flags — written by Broker only
    confirmed: bool = False
    unresolvable: bool = False
    retry_count: int = 0

    last_updated: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
```

| Field | Owner | Purpose |
|-------|-------|---------|
| `timeslot` | `CourseAgent` | When the course is taught |
| `room_id` | `RoomAgent` | Where the course is taught |
| `lecturer_id` | `LecturerAgent` | Who teaches the course |
| `confirmed` | `PolicyAgent` | All constraints satisfied |
| `unresolvable` | Broker | Circuit breaker flag |
| `retry_count` | Broker | Erasure event counter |

#### 6.2.3 Resource Entity Schemas

```python
class Room(BaseModel):
    id: str
    name: str
    room_type: str  # "lecture_hall", "lab", "seminar_room"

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

### 6.3 The AuctionLedger Class

`OrderedDict` is used over a plain `dict` to support `send_to_back()` via `move_to_end()` — an O(1) operation purpose-built for queue reordering. `get_all_lots()` filters out unresolvable proposals, making them invisible to all agents without any agent-side changes.

```python
from collections import OrderedDict
from typing import List
from uuid import UUID

class AuctionLedger:
    def __init__(self):
        self._entries: OrderedDict[str, Proposal] = OrderedDict()

    def register_lot(self, proposal: Proposal) -> None:
        self._entries[str(proposal.proposal_id)] = proposal

    def get_all_lots(self) -> List[Proposal]:
        """Returns all active proposals. Unresolvable proposals are excluded."""
        return [p for p in self._entries.values() if not p.unresolvable]

    def update_entry(self, proposal: Proposal) -> None:
        """Broker-only write. Updates the proposal in place."""
        self._entries[str(proposal.proposal_id)] = proposal

    def send_to_back(self, proposal: Proposal) -> None:
        """
        Requeues an erased proposal at the end of the Ledger.
        Allows other proposals to proceed and confirm, enriching the
        Ledger state before this proposal is re-auctioned.
        """
        self._entries[str(proposal.proposal_id)] = proposal
        self._entries.move_to_end(str(proposal.proposal_id))

    def mark_unresolvable(self, proposal: Proposal) -> None:
        """Circuit breaker. Removes proposal from active market permanently."""
        proposal.unresolvable = True
        self.update_entry(proposal)

    def is_auction_complete(self) -> bool:
        active = [p for p in self._entries.values() if not p.unresolvable]
        return bool(active) and all(p.confirmed for p in active)

    def get_unresolvable_lots(self) -> List[Proposal]:
        return [p for p in self._entries.values() if p.unresolvable]
```

### 6.4 The Deps Context Object

`Deps` is the context payload delivered to a winning agent. It bundles immutable resource catalogs with a reference to the mutable Ledger for read access during prompt construction.

```python
from pydantic.dataclasses import dataclass
from pydantic import ConfigDict
from .models import Course, Room, Lecturer, Policy
from .ledger import AuctionLedger

@dataclass(config=ConfigDict(arbitrary_types_allowed=True))
class Deps:
    courses: list[Course]
    rooms: list[Room]
    lecturers: list[Lecturer]
    policy: Policy
    ledger: AuctionLedger
```

---

## 7. The Imperative Broker: Orchestration Loop

### 7.1 Design Philosophy

The Broker is deliberately ignorant of domain logic. It does not know what a `Course` is, what a `Timeslot` means, or what makes a valid schedule. It knows only how to run an auction. It owns three exclusive responsibilities:

- **Arbitration** — who wins each cycle
- **Ledger writes** — the sole writer after every contract execution
- **Eraser management** — retry counting, requeuing, circuit breaking

Nothing else.

### 7.2 Implementation

```python
import asyncio
from typing import List
from agents.base_agent import BaseAgent
from agents.policy_agent import PolicyAgent
from core.deps import Deps

MAX_RETRIES = 5

async def run_broker_auction(
    deps: Deps,
    agents: List[BaseAgent],
    max_cycles: int = 200
):
    cycle = 0

    while cycle < max_cycles:

        # PHASE 1: COMPLETION CHECK
        if deps.ledger.is_auction_complete():
            logger.info(f"[MARKET CLOSED] Finalized in {cycle} cycles.")
            return deps.ledger.get_all_lots()

        # PHASE 2: CALL FOR BIDS
        active_bids = [
            (agent, proposal)
            for agent in agents
            if (proposal := agent.is_competent_for(deps.ledger)) is not None
        ]

        # PHASE 3: STAGNATION CHECK
        if not active_bids:
            logger.critical("[AUCTION STALLED] No bids. Deadlock.")
            break

        # PHASE 4: ARBITRATION
        winning_agent, winning_proposal = max(
            active_bids, key=lambda bid: bid[0].priority
        )
        logger.info(
            f"[Cycle {cycle:03}] BIDS: {[f'{a.name}({a.priority})' for a, _ in active_bids]} | "
            f"WINNER: {winning_agent.name} | Target: {winning_proposal.course_id}"
        )

        # PHASE 5: CONTRACT EXECUTION
        result = await winning_agent.run(winning_proposal, deps)

        # PHASE 6: LEDGER WRITE
        if isinstance(winning_agent, PolicyAgent) and not result.confirmed:
            result.retry_count += 1
            logger.warning(
                f"[Cycle {cycle:03}] ERASER | {result.course_id} | "
                f"Attempt {result.retry_count}/{MAX_RETRIES}"
            )
            if result.retry_count >= MAX_RETRIES:
                deps.ledger.mark_unresolvable(result)
                logger.critical(
                    f"[Cycle {cycle:03}] UNRESOLVABLE | {result.course_id} | "
                    f"Removed from market after {MAX_RETRIES} erasures."
                )
            else:
                deps.ledger.send_to_back(result)
        else:
            deps.ledger.update_entry(result)

        cycle += 1

    if cycle >= max_cycles:
        logger.critical(f"[TIMEOUT] Auction reached {max_cycles} cycle limit.")
```

---

## 8. Agent Interface & Implementation

### 8.1 The BaseAgent Contract

All agents inherit from `BaseAgent`. The Broker interacts with every agent through this uniform interface. Agents have no knowledge of retry mechanics, failure history, or Ledger write logic.

```python
from abc import ABC, abstractmethod
from typing import Optional, Any
from pydantic_ai import Agent
from schemas.proposal import Proposal
from core.deps import Deps
from ledgers.auction_ledger import AuctionLedger

class BaseAgent(ABC):
    def __init__(self, name: str, priority: int, model: Any):
        self.name = name
        self.priority = priority
        self._model = model
        self._agent = Optional[Any] = None

    @abstractmethod
    def init_agent()
        """
        Initialize a new Pydantic Agent using the model passed in
        """
        ...

    @abstractmethod
    def is_competent_for(self, ledger: AuctionLedger) -> Optional[Proposal]:
        """
        THE BIDDING MECHANISM.
        Pure field-state evaluation against the current Ledger snapshot.
        No failure awareness. No triage. No side effects.
        Returns a Proposal if this agent has work to do, None to abstain.
        """
        ...

    @abstractmethod
    async def run(self, proposal: Proposal, deps: Deps) -> Proposal:
        """
        THE EXECUTION MECHANISM.
        Populates only the agent's responsible field.
        Returns the updated Proposal to the Broker.
        Does NOT write to the Ledger — the Broker owns that.
        """
        ...
```

### 8.2 CourseAgent (Priority: 40) — The Temporal Initiator

```python
from models import Proposal
from pydantic import BaseModel
from datetime import datetime, timezone

class TimeslotResult(BaseModel):
    timeslot: Timeslot

class CourseAgent(BaseAgent):
    def __init__(self, model: Any):
        super().__init__(name="CourseAgent", priority=40, model=model)
        self.init_agent(model)

    @override
    def init_agent(self, model):
        self._agent = Agent(
            model=model,
            output_type=TimeslotResult,
            system_prompt="""
                You are the Temporal Allocation Agent.
                Your ONLY job is to assign a valid timeslot to the provided Proposal.
                Respect school hours, school days, and lunch break policy.
                Do NOT modify room_id or lecturer_id.
            """
        )

    @override
    def is_competent_for(self, ledger: AuctionLedger) -> Optional[Proposal]:
        """
        BIDDING MECHANISM:
        CourseAgent bids on any proposal where timeslot has not yet been assigned.
        It is the first agent to act on every proposal — no other field needs to
        exist before a timeslot can be selected.
        """
        return next(
            (p for p in ledger.get_all_lots() if p.timeslot is None),
            None
        )

    @override
    async def run(self, proposal: Proposal, deps: Deps) -> Proposal:
        # Collect all timeslots already assigned to other proposals.
        # These are not hard blocks (two courses can share a timeslot),
        # but the LLM uses them to spread load and avoid unnecessary clashes.
        occupied_timeslots = [
            {
                "course_id": p.course_id,
                "timeslot": p.timeslot.model_dump()
            }
            for p in deps.ledger.get_all_lots()
            if p.timeslot is not None and p.proposal_id != proposal.proposal_id
        ]

        prompt = self._build_prompt(proposal, deps.courses, deps.policy, occupied_timeslots)
        result = await self._agent.run(user_prompt=prompt, deps=deps)

        # Only write the field this agent owns
        proposal.timeslot = result.output.timeslot
        proposal.last_updated = datetime.now(timezone.utc)
        return proposal

    def _build_prompt(self, proposal, courses, policy, occupied_timeslots) -> str:
        # Look up the full course record so the LLM knows duration (hours)
        course = next((c for c in courses if c.id == proposal.course_id), None)

        return f"""
            TARGET PROPOSAL:
            {proposal.model_dump_json()}

            COURSE DETAILS:
            {course.model_dump() if course else "Unknown"}

            SCHOOL POLICY (you must stay within these bounds):
            {policy.model_dump()}

            TIMESLOTS ALREADY IN USE BY OTHER PROPOSALS:
            {occupied_timeslots}

            Select a timeslot that:
            - Falls on a valid school day and within school hours per policy
            - Does not overlap with the lunch break window per policy
            - Fits the course duration (hours field above)
            - Avoids unnecessary overlap with already-occupied timeslots where possible
        """
```

### 8.3 RoomAgent (Priority: 30) — The Spatial Specialist

```python
class RoomResult(BaseModel):
    room_id: str

class RoomAgent(BaseAgent):
    def __init__(self, model: Any):
        super().__init__(name="RoomAgent", priority=30, model=model)

        self._agent = Agent(
            model=model,
            output_type=RoomResult,
            system_prompt="""
                You are the Spatial Allocation Agent.
                Your ONLY job is to assign a valid room_id to the provided Proposal.
                Verify that the room type matches the course requirement (lab vs lecture).
                Do NOT modify timeslot or lecturer_id.
            """
        )

    def is_competent_for(self, ledger: AuctionLedger) -> Optional[Proposal]:
        """
        BIDDING MECHANISM:
        RoomAgent bids only after CourseAgent has assigned a timeslot.
        A timeslot must exist before room conflicts can be evaluated.
        """
        return next(
            (p for p in ledger.get_all_lots()
             if p.timeslot is not None and p.room_id is None),
            None
        )

    async def run(self, proposal: Proposal, deps: Deps) -> Proposal:
        # Only confirmed proposals represent locked room allocations.
        # Unconfirmed proposals have not passed PolicyAgent validation yet
        # and cannot be treated as hard blocks.
        confirmed = [p for p in deps.ledger.get_all_lots() if p.confirmed]

        result = await self._agent.run(
            self._build_prompt(proposal, deps.courses, deps.rooms, confirmed)
        )
        proposal.room_id = result.output.room_id
        proposal.last_updated = datetime.now(timezone.utc)
        return proposal

    def _build_prompt(self, proposal, courses, rooms, confirmed) -> str:
        # Look up the course to determine room type requirement (lab vs lecture hall)
        course = next((c for c in courses if c.id == proposal.course_id), None)

        # Pre-compute which rooms are already taken at this exact timeslot.
        # A room is blocked only when BOTH conditions are true:
        #   1. The confirmed proposal occupies the same timeslot as our target
        #   2. The confirmed proposal holds the same room_id
        # This is a two-key check — a room used at Mon 09:00 is free at Tue 10:00.
        # We do this in Python (not the LLM) to guarantee correctness.
        blocked_rooms = [
            {
                "room_id": p.room_id,
                "blocked_by_course": p.course_id
            }
            for p in confirmed
            if p.timeslot == proposal.timeslot and p.room_id is not None
        ]

        return f"""
            TARGET PROPOSAL:
            {proposal.model_dump_json()}

            COURSE DETAILS (use lab_required to match room type):
            {course.model_dump() if course else "Unknown"}

            AVAILABLE ROOMS:
            {[r.model_dump() for r in rooms]}

            ROOMS BLOCKED AT THIS TIMESLOT ({proposal.timeslot}):
            {blocked_rooms}

            You MUST NOT assign any room_id that appears in the BLOCKED list above.
            You MUST match room type to the course requirement (lab_required field).
            All rooms not in the BLOCKED list are available for this timeslot.
        """
```

### 8.4 LecturerAgent (Priority: 20) — The Personnel Specialist

```python
class LecturerResult(BaseModel):
    lecturer_id: str

class LecturerAgent(BaseAgent):
    def __init__(self, model: Any):
        super().__init__(name="LecturerAgent", priority=20, model=model)
        self._agent = Agent(
            model=model,
            output_type=LecturerResult,
            system_prompt="""
                You are the Personnel Allocation Agent.
                Your ONLY job is to assign a valid lecturer_id to the provided Proposal.
                Only assign from the ELIGIBLE list provided. Never assign from the BLOCKED list.
                Do NOT modify timeslot or room_id.
            """
        )

    def is_competent_for(self, ledger: AuctionLedger) -> Optional[Proposal]:
        """
        BIDDING MECHANISM:
        LecturerAgent bids only after both timeslot and room_id are assigned.
        Both must exist before lecturer availability can be evaluated against
        the confirmed schedule.
        """
        return next(
            (p for p in ledger.get_all_lots()
             if p.timeslot is not None
             and p.room_id is not None
             and p.lecturer_id is None),
            None
        )

    async def run(self, proposal: Proposal, deps: Deps) -> Proposal:
        # Only confirmed proposals represent locked lecturer allocations.
        confirmed = [p for p in deps.ledger.get_all_lots() if p.confirmed]

        result = await self._agent.run(
            self._build_prompt(proposal, deps.courses, deps.lecturers, confirmed)
        )
        proposal.lecturer_id = result.output.lecturer_id
        proposal.last_updated = datetime.now(timezone.utc)
        return proposal

    def _build_prompt(self, proposal, courses, lecturers, confirmed) -> str:
        # Look up the course to determine subject/expertise requirement
        course = next((c for c in courses if c.id == proposal.course_id), None)

        # STEP 1 — Filter by expertise.
        # Only lecturers whose expertise matches the course subject are eligible.
        # This is a deterministic Python filter — the LLM only ever sees
        # qualified candidates, never the full roster.
        eligible_lecturers = [
            l for l in lecturers
            if course and any(exp in course.name for exp in l.expertise)
        ]

        # STEP 2 — Block by confirmed schedule conflict.
        # A lecturer is blocked at this timeslot if they are already assigned
        # to another confirmed proposal at the same timeslot.
        # Two-key check: timeslot AND lecturer_id must both match.
        blocked_by_schedule = [
            {
                "lecturer_id": p.lecturer_id,
                "reason": f"already teaching {p.course_id} at this timeslot"
            }
            for p in confirmed
            if p.timeslot == proposal.timeslot and p.lecturer_id is not None
        ]

        # STEP 3 — Block by declared unavailability.
        # Lecturers can declare timeslots they are personally unavailable for
        # via their unavailable_slots field. Compare day_of_week and start_time
        # explicitly — Pydantic models cannot be compared with `in` directly.
        blocked_by_unavailability = [
            {
                "lecturer_id": l.id,
                "reason": "declared unavailable at this timeslot"
            }
            for l in eligible_lecturers
            if any(
                slot.day_of_week == proposal.timeslot.day_of_week
                and slot.start_time == proposal.timeslot.start_time
                for slot in l.unavailable_slots
            )
        ]

        # Merge both block sources into one definitive blocked list
        all_blocked = blocked_by_schedule + blocked_by_unavailability

        return f"""
            TARGET PROPOSAL:
            {proposal.model_dump_json()}

            COURSE DETAILS:
            {course.model_dump() if course else "Unknown"}

            ELIGIBLE LECTURERS (expertise matched to course — only pick from this list):
            {[l.model_dump() for l in eligible_lecturers]}

            LECTURERS BLOCKED AT THIS TIMESLOT ({proposal.timeslot}):
            {all_blocked}

            You MUST only assign a lecturer_id from the ELIGIBLE list above.
            You MUST NOT assign any lecturer_id that appears in the BLOCKED list above.
        """
```

### 8.5 PolicyAgent (Priority: 100) — The Market Regulator

No LLM. All validation is deterministic rule-checking. The only agent that can trigger the Eraser Protocol. Returns a wiped `Proposal` on rejection — the Broker detects the Eraser event and handles all retry logic.

```python
class PolicyAgent(BaseAgent):
    def __init__(self):
        super().__init__(name="PolicyAgent", priority=100, model=None)

    def is_competent_for(self, ledger: AuctionLedger) -> Optional[Proposal]:
        return next(
            (p for p in ledger.get_all_lots()
             if p.timeslot is not None
             and p.room_id is not None
             and p.lecturer_id is not None
             and not p.confirmed),
            None
        )

    async def run(self, proposal: Proposal, deps: Deps) -> Proposal:
        errors = deps.policy.validate_proposal(proposal, deps.ledger.get_all_lots())

        if not errors:
            proposal.confirmed = True
            return proposal

        # Eraser Protocol — wipe and return. Broker owns what happens next.
        proposal.timeslot = None
        proposal.room_id = None
        proposal.lecturer_id = None
        logger.warning(f"[ERASER] {proposal.course_id} | {', '.join(errors)}")
        return proposal
```

---

## 9. Prompt Engineering & LLM Integration

### 9.1 System Instructions — Strict Role Boundaries

Every LLM-powered agent receives a system prompt that rigidly defines its scope. This prevents the LLM from performing work outside its lane, which would violate SRP and potentially corrupt proposals mid-auction.

Each system prompt follows three rules:
- State the agent's single responsibility explicitly
- List what the agent must NOT touch
- Say nothing about retry, failure, or other agents

### 9.2 Dynamic Context Injection

When an agent wins the auction, its `_build_prompt()` method constructs a context-rich prompt from the current Ledger state. Every agent prompt includes:

- **The Target Proposal** — the specific proposal serialized as JSON
- **The Resource Catalog** — available rooms, lecturers, or policy (depending on agent)
- **The Confirmed Ledger** — all already-confirmed proposals for conflict avoidance

The confirmed ledger snapshot is the self-correction mechanism. After an Eraser event, the proposal is sent to the back of the queue. By the time it resurfaces, the confirmed ledger is richer — new confirmed proposals naturally constrain the agent's choices without any explicit failure hint being passed.

### 9.3 Encapsulated Output Schemas

Each agent defines its own output schema, scoped to only the field it owns. This prevents the LLM from accidentally populating fields outside its responsibility.

```python
class TimeslotResult(BaseModel):
    timeslot: Timeslot

class RoomResult(BaseModel):
    room_id: str

class LecturerResult(BaseModel):
    lecturer_id: str
```

The agent receives the full `Proposal` as context, extracts only its result field, and maps it onto the proposal before returning. The narrow output schema enforces the SRP at the type level.

---

## 10. Traceability & Audit Log

### 10.1 The Black Box Problem in MAS

A known risk of Multi-Agent Systems is the **black box effect** — the system produces a result but it is difficult to reconstruct how it got there. With LLMs involved, this risk is amplified. The audit log is the primary defense against it.

### 10.2 Log Specification

The Broker emits a structured log entry at every phase of every cycle. This provides a complete, human-readable trace of every bid, every winner, every Eraser event, and every circuit-breaker activation.

### 10.3 Example Trace — Including an Eraser Event

```
[Cycle 001] BIDS: CourseAgent(40) | WINNER: CourseAgent | Target: CS101 | Assigned Timeslot Mon 09:00
[Cycle 002] BIDS: CourseAgent(40) | WINNER: CourseAgent | Target: CS202 | Assigned Timeslot Mon 09:00
[Cycle 003] BIDS: CourseAgent(40), RoomAgent(30) | WINNER: CourseAgent | Target: CS303 | Assigned Timeslot Tue 10:00
[Cycle 004] BIDS: RoomAgent(30) | WINNER: RoomAgent | Target: CS101 | Assigned Room R101
[Cycle 005] BIDS: RoomAgent(30) | WINNER: RoomAgent | Target: CS202 | Assigned Room R101
[Cycle 006] BIDS: RoomAgent(30), LecturerAgent(20) | WINNER: RoomAgent | Target: CS303 | Assigned Room R202
[Cycle 007] BIDS: LecturerAgent(20) | WINNER: LecturerAgent | Target: CS101 | Assigned Lecturer DR001
[Cycle 008] BIDS: LecturerAgent(20) | WINNER: LecturerAgent | Target: CS202 | Assigned Lecturer DR001
[Cycle 009] BIDS: PolicyAgent(100), LecturerAgent(20) | WINNER: PolicyAgent | Target: CS101 | CONFIRMED ✓
[Cycle 010] BIDS: PolicyAgent(100), LecturerAgent(20) | WINNER: PolicyAgent | Target: CS202
[Cycle 010] ERASER | CS202 | Attempt 1/5 | Room R101 already confirmed for CS101 at Mon 09:00
[Cycle 011] BIDS: LecturerAgent(20), CourseAgent(40) | WINNER: CourseAgent | Target: CS202 | Assigned Timeslot Wed 14:00
...
[Cycle 015] WINNER: PolicyAgent | Target: CS202 | CONFIRMED ✓
[Cycle 016] WINNER: LecturerAgent | Target: CS303 | Assigned Lecturer DR002
[Cycle 017] WINNER: PolicyAgent | Target: CS303 | CONFIRMED ✓

[MARKET CLOSED] Schedule finalized in 17 cycles.
```

The trace proves the system detected a double-booking at Cycle 10, self-corrected via the Eraser Protocol, and resolved the conflict autonomously — with no human intervention, no failure hints passed to agents, and no special retry mode. The market re-priced the bad outcome through state.

---

## 11. Architectural Summary

### 11.1 Core Engineering Principles

**Single Responsibility Principle (SRP)**

| Component | Single Responsibility | Knows Nothing About |
|---|---|---|
| `Proposal` | Scheduling data contract | Failure reasons, recovery hints |
| `AuctionLedger` | State store and queue ordering | Domain rules, agent logic |
| `is_competent_for()` | Pure field-state bid evaluation | Retry state, failure history |
| `run()` | Call LLM, populate own field, return | Retry state, failure history |
| `PolicyAgent` | Validate, wipe, log, return | What happens after rejection |
| `Broker` | Orchestration, retry, requeue, circuit break | Domain rules, prompt content |

**Open/Closed Principle**

Adding a new constraint (e.g., a `LabTechnicianAgent`) requires only implementing `BaseAgent` and registering the agent with the Broker. No existing code changes.

**State-Driven Competency**

Agents do not reason about "what step am I on". They evaluate the current Ledger snapshot against their bidding guards. Sequence is a side effect of constraints, not explicit programming.

### 11.2 What This Architecture Solves

| Problem | Solution |
|---------|----------|
| Spaghetti controller logic | Broker is domain-ignorant; logic lives in agents |
| Rigid sequential pipeline | Emergent ordering via data dependencies and priority |
| LLM invalid outputs | Eraser Protocol converts bad outputs to automatic re-auction |
| Agent-to-agent coupling | Ledger as sole communication medium |
| Non-deterministic execution | Static priority arbitration guarantees determinism |
| Repeated failures | Back-of-queue reordering and MAX_RETRIES circuit breaker |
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
│   └── blackboard.py         # AuctionLedger — Blackboard, single source of truth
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
│   └── proposal.py           # Proposal schema — the core auction unit
├── data/
│   ├── courses.json          # Course catalog
│   ├── rooms.json            # Room catalog
│   ├── lecturers.json        # Lecturer catalog
│   └── policy.json           # School policy config
└── main.py                   # Entry point — initializes Ledger, Deps, agents, runs Broker
```

---

*End of Specification — Broker-Auction Blackboard Scheduling Engine V3.0*