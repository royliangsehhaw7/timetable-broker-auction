from datetime import datetime, timezone
from typing import List, override, Any
from agents.base_agent import BaseAgent
from schemas.proposal import Proposal
from core.deps import Deps
from ledgers.auction_ledger import AuctionLedger
from typing import Optional


""" ******************* THIS IS NOT AN AGENT ************************* """
"""   CURRENTLY WILL BE USING NORMAL DETERMINISTIC LOGIC FOR CHECKING  """
""" ******************* THIS IS NOT AN AGENT ************************* """

class PolicyAgent(BaseAgent):
    def __init__(self, model: Any = None):
        super().__init__(name="PolicyAgent", priority=100, model=None)

    @override
    def init_agent(self):
        pass

    @override
    def submit_bid(self, ledger: AuctionLedger) -> Optional[Proposal]:
        return next(
            (p for p in ledger.get_all_lots()
                 if p.timeslot is not None and p.room_id is not None and p.lecturer_id is not None and not p.confirmed),
            None
        )

    @override
    async def run(self, proposal: Proposal, deps: Deps) -> Proposal:
        errors = self._validate(proposal, deps)

        if not errors:
            proposal.confirmed = True
            proposal.last_updated = datetime.now(timezone.utc)
            return proposal

        # Eraser Protocol — wipe and return. Broker owns what happens next.
        proposal.timeslot = None
        proposal.room_id = None
        proposal.lecturer_id = None
        proposal.last_updated = datetime.now(timezone.utc)
        return proposal


    def _validate(self, proposal: Proposal, deps: Deps) -> List[str]:
        errors = []
        confirmed = [
            p for p in deps.ledger.get_all_lots()
            if p.confirmed and p.proposal_id != proposal.proposal_id
        ]
        policy = deps.policy
        timeslot = proposal.timeslot

        # Resolve linked entities
        room = next((r for r in deps.rooms if r.id == proposal.room_id), None)
        lecturer = next((l for l in deps.lecturers if l.id == proposal.lecturer_id), None)
        course = next((c for c in deps.courses if c.id == proposal.course_id), None)

        # 1. Valid school day
        if timeslot.day_of_week not in policy.school_days:
            errors.append(f"{timeslot.day_of_week} is not a valid school day.")

        # 2. Within school operating hours
        if timeslot.start_time < policy.school_start_time:
            errors.append(f"Timeslot starts before school opens at {policy.school_start_time}.")
        if timeslot.end_time > policy.school_end_time:
            errors.append(f"Timeslot ends after school closes at {policy.school_end_time}.")

        # 3. No overlap with lunch break
        if (
            timeslot.start_time < policy.lunch_break_end
            and timeslot.end_time > policy.lunch_break_start
        ):
            errors.append(
                f"Timeslot overlaps with lunch break "
                f"({policy.lunch_break_start}–{policy.lunch_break_end})."
            )

        # 4. Room double-booking
        for p in confirmed:
            if p.room_id == proposal.room_id and self._overlaps(p.timeslot, timeslot):
                errors.append(
                    f"Room {proposal.room_id} already confirmed for "
                    f"{p.course_id} at {p.timeslot.day_of_week} "
                    f"{p.timeslot.start_time}–{p.timeslot.end_time}."
                )

        # 5. Lecturer double-booking
        # for p in confirmed:
        #     if p.lecturer_id == proposal.lecturer_id and self._overlaps(p.timeslot, timeslot):
        #         errors.append(
        #             f"Lecturer {proposal.lecturer_id} already confirmed for "
        #             f"{p.course_id} at {p.timeslot.day_of_week} "
        #             f"{p.timeslot.start_time}–{p.timeslot.end_time}."
        #         )

        # # 6. Lecturer unavailable slots
        # if lecturer:
        #     for unavailable in lecturer.unavailable_slots:
        #         if self._overlaps(unavailable, timeslot):
        #             errors.append(
        #                 f"Lecturer {lecturer.id} is unavailable at "
        #                 f"{timeslot.day_of_week} {timeslot.start_time}–{timeslot.end_time}."
        #             )

        # # 7. Lecturer max hours per week
        # if lecturer:
        #     confirmed_hours = sum(
        #         (p.timeslot.end_time.hour - p.timeslot.start_time.hour)
        #         for p in confirmed if p.lecturer_id == lecturer.id
        #     )
        #     session_hours = timeslot.end_time.hour - timeslot.start_time.hour
        #     if confirmed_hours + session_hours > lecturer.max_hours_per_week:
        #         errors.append(
        #             f"Lecturer {lecturer.id} would exceed max hours per week "
        #             f"({confirmed_hours + session_hours} > {lecturer.max_hours_per_week})."
        #         )

        # # 8. Room capacity
        # if room and course:
        #     if course.student_count > room.capacity:
        #         errors.append(
        #             f"Room {room.id} capacity {room.capacity} insufficient "
        #             f"for course student count {course.student_count}."
        #         )

        # # 9. Room type vs course requirement
        # if room and course:
        #     if course.lab_required and room.room_type != "lab":
        #         errors.append(
        #             f"Course {course.id} requires a lab but Room {room.id} "
        #             f"is type '{room.room_type}'."
        #         )

        return errors

    @staticmethod
    def _overlaps(a, b) -> bool:
        if a.day_of_week != b.day_of_week:
            return False
        return a.start_time < b.end_time and b.start_time < a.end_time