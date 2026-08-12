from esnafos_backend.teklifos.models import ServiceRequest


def generate_status_message(request: ServiceRequest, new_status: str, public_url_base: str) -> str:
    device = f"{request.brand or ''} {request.model or ''} ({request.device_type})".strip()
    link = f"{public_url_base}/request/{request.public_token}"
    
    if new_status == "APPROVED":
        return f"Talebiniz ({request.tracking_code}) onaylandı ve teknik ekibimize atandı. Durumu takip etmek için: {link}"
    elif new_status == "IN_PROGRESS":
        return f"{device} cihazınızın ({request.tracking_code}) onarımı şu an teknisyenimiz tarafından yapılıyor. Takip: {link}"
    elif new_status == "WAITING_FOR_PART":
        return f"{device} cihazınız ({request.tracking_code}) için yedek parça bekleniyor. Gelişmeleri izleyin: {link}"
    elif new_status == "COMPLETED":
        return f"Harika haber! {device} cihazınızın ({request.tracking_code}) işlemleri tamamlandı ve teslime hazır. Detaylar: {link}"
    else:
        return f"Talebiniz ({request.tracking_code}) {new_status} aşamasına geçti. Detaylar için: {link}"
