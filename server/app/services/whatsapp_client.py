import httpx

from app.core.config import get_settings


class WhatsAppClient:
    def send_message(self, phone: str, message: str) -> str | None:
        """Send through the configured approved integration; returns provider id when supplied."""
        settings = get_settings()
        if not settings.whatsapp_api_key or not settings.whatsapp_session_id:
            if settings.otp_dev_mode:
                return "dev-simulated"
            raise RuntimeError("WhatsApp is not configured")
        body = {"session": settings.whatsapp_session_id, "to": phone, "media_type": "text", "message": message, "contactName": settings.whatsapp_sender_name}
        with httpx.Client(timeout=15) as client:
            response = client.post(f"{settings.whatsapp_api_base_url.rstrip('/')}/api/messages/send", json=body, headers={"x-api-key": settings.whatsapp_api_key, "Content-Type": "application/json"})
        if response.status_code >= 400:
            raise RuntimeError(f"WhatsApp send failed: {response.status_code} {response.text[:240]}")
        try:
            return str(response.json().get("id") or response.json().get("message_id") or "") or None
        except ValueError:
            return None

    def send_otp(self, phone: str, otp: str) -> None:
        settings = get_settings()
        if not settings.whatsapp_api_key or not settings.whatsapp_session_id:
            if settings.otp_dev_mode:
                return
            raise RuntimeError("WhatsApp OTP is not configured")

        self.send_message(phone, f"Your Saarthi AI verification code is {otp}. It expires in {settings.otp_expires_minutes} minutes.")


whatsapp_client = WhatsAppClient()
