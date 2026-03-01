from pydantic import BaseModel


class AuthRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class Friend(BaseModel):
    handle_id: int
    phone_or_email: str
    message_count: int
    last_message: str | None = None
    display_name: str | None = None
    last_message_from_me: bool | None = None
    last_message_timestamp: float | None = None


class Reaction(BaseModel):
    emoji: str
    from_me: bool


class Attachment(BaseModel):
    id: int
    mime_type: str | None
    name: str | None


class Message(BaseModel):
    text: str | None
    is_from_me: bool
    timestamp: float
    reactions: list[Reaction] | None = None
    attachments: list[Attachment] | None = None


class GapAlert(BaseModel):
    handle_id: int
    phone_or_email: str
    median_interval_days: float
    current_gap_days: float
    gap_ratio: float
    priority: float = 0.0
    display_name: str | None = None


class ContactStats(BaseModel):
    handle_id: int
    phone_or_email: str
    total_messages: int
    sent: int
    received: int
    first_message: float
    last_message: float
    display_name: str | None = None


class ReplyRequest(BaseModel):
    pass


class ReplyResponse(BaseModel):
    suggestion: str
    debug_system_prompt: str | None = None
    debug_user_prompt: str | None = None


class InsightsResponse(BaseModel):
    insights: str
    stale: bool = False


class CachedInsightsResponse(BaseModel):
    insights: str | None = None
    stale: bool = False


# --- Group chat models ---


class GroupChat(BaseModel):
    chat_id: int
    display_name: str | None
    chat_identifier: str | None = None
    total_messages: int
    sent_by_me: int
    last_message_timestamp: float | None = None


class GroupMessage(BaseModel):
    text: str | None
    is_from_me: bool
    handle_id: int | None = None
    sender_name: str | None = None
    timestamp: float
    reactions: list[Reaction] | None = None
    attachments: list[Attachment] | None = None


class GroupParticipant(BaseModel):
    handle_id: int | None
    phone_or_email: str | None
    display_name: str | None = None
    message_count: int


class GroupChatStats(BaseModel):
    chat_id: int
    display_name: str | None
    chat_identifier: str | None = None
    total_messages: int
    sent_by_me: int
    first_message: float
    last_message: float
    participants: list[GroupParticipant]
