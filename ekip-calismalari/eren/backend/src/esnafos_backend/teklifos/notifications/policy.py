import re
from typing import Literal
from esnafos_backend.teklifos.models import Customer, ServiceRequest

def normalize_phone(phone: str) -> str | None:
    # Ensure + and digits only, E.164
    cleaned = "+" + re.sub(r"[^\d]", "", phone)
    if re.fullmatch(r"^\+[1-9]\d{7,14}$", cleaned):
        return cleaned
    return None

def decide_notification_outcome(
    customer: Customer,
) -> tuple[Literal["QUEUED", "SKIPPED_NO_CHANNEL", "SKIPPED_NO_CONSENT", "SKIPPED_INVALID_PHONE", "NOT_REQUIRED"], str | None]:
    
    channel = customer.preferred_notification_channel
    if channel == "NONE" or not channel:
        return "SKIPPED_NO_CHANNEL", None
        
    if channel == "WHATSAPP" and not customer.whatsapp_consent:
        return "SKIPPED_NO_CONSENT", None
        
    if channel == "SMS" and not customer.sms_consent:
        return "SKIPPED_NO_CONSENT", None
        
    phone = normalize_phone(customer.phone)
    if not phone:
        return "SKIPPED_INVALID_PHONE", None
        
    return "QUEUED", channel
