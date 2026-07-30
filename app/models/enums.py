import enum


class DealStage(str, enum.Enum):
    LEAD = "lead"
    QUALIFIED = "qualified"
    PROPOSAL = "proposal"
    NEGOTIATION = "negotiation"
    WON = "won"
    LOST = "lost"


class TaskStatus(str, enum.Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    DONE = "done"
    CANCELLED = "cancelled"


class TaskOutcome(str, enum.Enum):
    WON = "won"
    LOST = "lost"
    REPLIED = "replied"
    NO_RESPONSE = "no_response"
    COMPLETED = "completed"
    FAILED = "failed"


class AutonomyLevel(str, enum.Enum):
    SUGGEST_ONLY = "suggest_only"
    APPROVE_TO_SEND = "approve_to_send"
    AUTO_WITH_NOTIFY = "auto_with_notify"
    FULL_AUTO = "full_auto"


class InteractionChannel(str, enum.Enum):
    CALL = "call"
    EMAIL = "email"
    SMS = "sms"
    MEETING = "meeting"
    CHAT = "chat"
    AD = "ad"
    OTHER = "other"


class InteractionDirection(str, enum.Enum):
    INBOUND = "inbound"
    OUTBOUND = "outbound"
