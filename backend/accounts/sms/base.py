"""Small provider contract shared by SMS delivery implementations."""

from dataclasses import dataclass
from typing import Optional, Protocol


@dataclass(frozen=True)
class SMSResult:
    accepted: bool
    provider: str
    message_id: Optional[str] = None

    def __post_init__(self):
        if type(self.accepted) is not bool:
            raise TypeError("SMSResult.accepted must be a bool.")


class SMSProvider(Protocol):
    def send_otp(self, *, phone_number: str, code: str) -> SMSResult:
        """Submit one OTP message and return a typed provider result."""
