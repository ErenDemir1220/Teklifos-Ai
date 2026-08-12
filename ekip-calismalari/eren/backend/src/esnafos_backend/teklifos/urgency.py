"""Explainable urgency, safety, and difficulty rules."""

from __future__ import annotations

from dataclasses import dataclass

from .models import ServiceRequest


@dataclass(frozen=True)
class RuleScore:
    score: int
    level: str
    reasons: tuple[str, ...]


def urgency_score(request: ServiceRequest) -> RuleScore:
    score = 0
    reasons: list[str] = []
    if request.urgent_requested:
        score += 35
        reasons.append("Müşteri acil değerlendirme istedi.")
    if not request.device_operational:
        score += 20
        reasons.append("Cihaz çalışmıyor.")
    if request.data_loss_risk:
        score += 15
        reasons.append("Veri kaybı riski bildirildi.")
    if request.liquid_contact:
        score += 20
        reasons.append("Sıvı teması hızlı izolasyon gerektirir.")
    if request.battery_swelling or request.burning_smell or request.electrical_hazard:
        score += 45
        reasons.append("Fiziksel güvenlik riski öncelikli işlem gerektirir.")
    score = min(score, 100)
    level = "critical" if score >= 70 else "high" if score >= 35 else "normal"
    return RuleScore(score, level, tuple(reasons) or ("Acil durum işareti yok.",))


def safety_score(request: ServiceRequest) -> RuleScore:
    signals: list[tuple[int, str]] = []
    if request.electrical_hazard:
        signals.append((100, "Elektrik riski bildirildi; cihaz enerjiden ayrılmalıdır."))
    if request.burning_smell:
        signals.append((100, "Yanık kokusu bildirildi; cihaz çalıştırılmamalıdır."))
    if request.battery_swelling:
        signals.append((90, "Batarya şişmesi bildirildi; basınç ve yangın riski vardır."))
    if request.liquid_contact:
        signals.append((75, "Sıvı teması bildirildi; cihaz açılmamalı ve şarja takılmamalıdır."))
    if request.overheating:
        signals.append((65, "Aşırı ısınma bildirildi; kontrollü inceleme gerekir."))
    if request.data_loss_risk:
        signals.append((35, "Veri kaybı riski için işlem öncesi kullanıcı onayı gerekir."))
    score = max((value for value, _ in signals), default=0)
    level = (
        "critical"
        if score >= 85
        else "high"
        if score >= 60
        else "medium"
        if score >= 30
        else "low"
    )
    reasons = tuple(reason for _, reason in signals)
    return RuleScore(score, level, reasons or ("Bildirilen özel güvenlik riski yok.",))


DIFFICULTY_BY_FAULT = {
    "SOFTWARE_INSTALLATION": 25,
    "SOFTWARE_ISSUE": 35,
    "SLOW_PERFORMANCE": 40,
    "SCREEN_DAMAGE": 50,
    "BATTERY_ISSUE": 50,
    "TOUCHSCREEN_FAILURE": 55,
    "CHARGING_PORT_OR_ADAPTER": 55,
    "CAMERA_ISSUE": 55,
    "SPEAKER_OR_MICROPHONE": 55,
    "KEYBOARD_OR_TOUCHPAD": 55,
    "RAM_ISSUE": 60,
    "OVERHEATING": 65,
    "DEVICE_NOT_POWERING_ON": 75,
    "DISK_FAILURE": 80,
    "LIQUID_CONTACT": 85,
    "OTHER": 60,
}


def difficulty_score(request: ServiceRequest) -> RuleScore:
    score = DIFFICULTY_BY_FAULT.get(request.fault_category, 60)
    reasons = ["Zorluk seviyesi arıza kategorisinin servis kuralından hesaplandı."]
    if not request.device_operational:
        score += 10
        reasons.append("Cihazın çalışmaması belirsizliği artırdı.")
    if request.liquid_contact:
        score += 10
        reasons.append("Sıvı teması söküm ve kontrol kapsamını artırdı.")
    score = min(score, 100)
    level = "high" if score >= 70 else "medium" if score >= 40 else "low"
    return RuleScore(score, level, tuple(reasons))
