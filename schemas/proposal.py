from uuid import uuid4, UUID
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime

from schemas.timeslot import TimeSlot

class Proposal(BaseModel):
    proposal_id: UUID = Field(default_factory=uuid4)
    course_id: str  # Foreign Key to deps.courses
    
    # The Mutable State Fields (Modified by Auction Winners)
    timeslot: Optional[TimeSlot] = None
    room_id: Optional[str] = None
    lecturer_id: Optional[str] = None
    
    # State Machine Metadata
    confirmed: bool = False
    failure_context: Optional[str] = None  # Acts as a "Negative Review" in future auctions
    last_updated: datetime = Field(default_factory=datetime.utcnow)