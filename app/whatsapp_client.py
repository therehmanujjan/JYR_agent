"""360Messenger WhatsApp HTTP API client."""

import logging
from typing import Optional

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class WhatsAppClient:
    """Async client for 360Messenger WhatsApp API."""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.360messenger.com",
        send_message_path: str = "/sendMessage/{api_key}",
    ):
        """
        Initialize WhatsApp client.

        Args:
            api_key: 360Messenger API key.
            base_url: Base URL for 360Messenger API.
            send_message_path: Path template for sending messages (e.g., /sendMessage/{api_key}).
        """
        self.api_key = api_key
        self.base_url = base_url
        self.send_message_path = send_message_path
        self.client = httpx.AsyncClient(timeout=30.0)

    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()

    def _build_send_message_url(self) -> str:
        """
        Build the full URL for sending a message.

        Returns:
            Full URL for sendMessage endpoint.
        """
        path = self.send_message_path.format(api_key=self.api_key)
        return f"{self.base_url}{path}"

    async def send_text_message(self, to_phone: str, body: str) -> bool:
        """
        Send a text message via 360Messenger.

        TODO: Verify the exact field names required by 360Messenger API.
        Placeholder field names below are typical for WhatsApp/messaging APIs:
        - phonenumber or to_number: recipient phone number
        - message or body: message text
        - type: message type (e.g., "text")
        - Additional fields may include: session_token, sender_id, etc.

        Args:
            to_phone: Recipient phone number (including country code, e.g., "+1234567890").
            body: Message text.

        Returns:
            True if successful, False otherwise.
        """
        url = self._build_send_message_url()
        headers = {"Content-Type": "application/json"}

        # TODO: Replace placeholder field names with actual 360Messenger field names
        payload = {
            "phonenumber": to_phone,  # TODO: Verify field name (could be: to_number, to, recipient, etc.)
            "message": body,  # TODO: Verify field name (could be: body, text, content, etc.)
            "type": "text",  # TODO: Verify field name and values (could be: message_type, etc.)
            # Additional fields may be required:
            # "session_token": "...",
            # "sender_id": "...",
            # "from": "...",
        }

        try:
            response = await self.client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            logger.info(f"Message sent to {to_phone}")
            return True

        except httpx.HTTPError as e:
            logger.error(f"Failed to send message to {to_phone}: {e}")
            return False

    async def send_message_with_media(
        self,
        to_phone: str,
        caption: Optional[str] = None,
        media_url: Optional[str] = None,
        media_type: Optional[str] = None,
    ) -> bool:
        """
        Send a message with media (photo, document, etc.) via 360Messenger.

        TODO: Implement media field names and structure based on 360Messenger API.
        Common fields:
        - media_url: URL to media file
        - media_type: "image", "document", "video", etc.
        - caption: Optional caption for the media

        Args:
            to_phone: Recipient phone number.
            caption: Optional caption text.
            media_url: URL of the media file.
            media_type: Type of media (e.g., "image", "document").

        Returns:
            True if successful, False otherwise.
        """
        url = self._build_send_message_url()
        headers = {"Content-Type": "application/json"}

        # TODO: Replace placeholder field names and structure
        payload = {
            "phonenumber": to_phone,
            "media_url": media_url,
            "media_type": media_type,
            "message": caption,
            # TODO: Add actual media field structure expected by 360Messenger
            # Could be nested like:
            # "media": {
            #     "url": media_url,
            #     "type": media_type,
            # }
        }

        try:
            response = await self.client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            logger.info(f"Media message sent to {to_phone}")
            return True

        except httpx.HTTPError as e:
            logger.error(f"Failed to send media message to {to_phone}: {e}")
            return False

    async def mark_as_read(self, message_id: str) -> bool:
        """
        Mark an incoming message as read.

        TODO: Implement if 360Messenger API supports this.

        Args:
            message_id: ID of the message to mark as read.

        Returns:
            True if successful, False otherwise.
        """
        # TODO: Implement mark-as-read endpoint
        logger.info(f"TODO: Mark message {message_id} as read")
        return True


# Global client instance
_whatsapp_client: Optional[WhatsAppClient] = None


def get_whatsapp_client() -> WhatsAppClient:
    """Get or create global WhatsApp client instance."""
    global _whatsapp_client
    if _whatsapp_client is None:
        _whatsapp_client = WhatsAppClient(
            api_key=settings.WHATSAPP_360_API_KEY,
            base_url=settings.WHATSAPP_360_BASE_URL,
            send_message_path=settings.WHATSAPP_360_SEND_MESSAGE_PATH,
        )
    return _whatsapp_client


async def close_whatsapp_client():
    """Close the global WhatsApp client."""
    global _whatsapp_client
    if _whatsapp_client:
        await _whatsapp_client.close()
        _whatsapp_client = None
