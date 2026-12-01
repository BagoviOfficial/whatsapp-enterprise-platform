"""Official Meta WhatsApp Cloud API adapter (outbound text messaging)."""
import json
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .base import ProviderAdapter, ProviderError


class MetaWhatsAppAdapter(ProviderAdapter):
    provider_name = "meta_whatsapp"
    DEFAULT_API_VERSION = "v26.0"

    def validate(self, context):
        token = context.credentials.get("access_token")
        phone_id = context.credentials.get("phone_number_id")
        version = context.config.get("api_version", self.DEFAULT_API_VERSION)
        if not isinstance(token, str) or not token.strip():
            raise ProviderError("Meta access token is not configured.")
        if not isinstance(phone_id, str) or not re.fullmatch(r"[0-9]{5,30}", phone_id):
            raise ProviderError("Meta phone number ID is invalid or missing.")
        if not isinstance(version, str) or not re.fullmatch(r"v[0-9]{1,2}\\.[0-9]{1,2}", version):
            raise ProviderError("Meta Graph API version is invalid.")
        return token, phone_id, version

    def send_text(self, context, *, recipient, message, timeout=15):
        token, phone_id, version = self.validate(context)
        if not isinstance(recipient, str) or not re.fullmatch(r"[1-9][0-9]{7,14}", recipient):
            raise ProviderError("Recipient must be a valid international number without a plus sign.")
        if not isinstance(message, str) or not message.strip() or len(message) > 4096:
            raise ProviderError("Message must contain between 1 and 4096 characters.")
        url = f"https://graph.facebook.com/{version}/{phone_id}/messages"
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient,
            "type": "text",
            "text": {"preview_url": False, "body": message},
        }
        request = Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=timeout) as response:
                data = json.loads(response.read(1024 * 64).decode("utf-8"))
        except HTTPError as exc:
            # Never propagate the body: provider error payloads can echo request details.
            raise ProviderError(f"Meta Cloud API returned HTTP {exc.code}.") from None
        except (URLError, TimeoutError, OSError, ValueError):
            raise ProviderError("Meta Cloud API request failed.") from None
        messages = data.get("messages") if isinstance(data, dict) else None
        if not messages or not isinstance(messages[0], dict) or not messages[0].get("id"):
            raise ProviderError("Meta Cloud API did not confirm message acceptance.")
        return {"accepted": True, "provider_message_id": str(messages[0]["id"])}
