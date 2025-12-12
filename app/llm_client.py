"""Gemini LLM integration for parsing WhatsApp messages."""

import json
import logging
from typing import Optional

import httpx

from app.config import get_settings
from app.schemas import (
    ClientNegotiationParsed,
    JyrMessageClassification,
    ParsedClientRequest,
)

logger = logging.getLogger(__name__)
settings = get_settings()


class GeminiClient:
    """Async client for Google Generative Language API (Gemini)."""

    BASE_URL = "https://generativelanguage.googleapis.com/v1beta"

    def __init__(self, api_key: str, model: str = "gemini-1.5-flash"):
        """
        Initialize Gemini client.

        Args:
            api_key: Google Generative Language API key.
            model: Model name (default: gemini-1.5-flash).
        """
        self.api_key = api_key
        self.model = model
        self.client = httpx.AsyncClient(timeout=30.0)

    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()

    async def _call_generate_content(self, prompt: str) -> Optional[str]:
        """
        Call Gemini generateContent endpoint.

        Args:
            prompt: Text prompt for Gemini.

        Returns:
            Response text from Gemini's first candidate, or None on error.
        """
        url = f"{self.BASE_URL}/models/{self.model}:generateContent"
        headers = {"Content-Type": "application/json"}
        params = {"key": self.api_key}

        payload = {
            "contents": [
                {
                    "parts": [
                        {
                            "text": prompt,
                        }
                    ]
                }
            ]
        }

        try:
            response = await self.client.post(url, json=payload, headers=headers, params=params)
            response.raise_for_status()

            result = response.json()
            # Extract text from candidates[0].content.parts[0].text
            text = result.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "")
            return text if text else None

        except httpx.HTTPError as e:
            logger.error(f"Gemini API error: {e}")
            return None
        except (json.JSONDecodeError, KeyError, IndexError) as e:
            logger.error(f"Error parsing Gemini response: {e}")
            return None

    async def parse_client_request(self, message_text: str) -> ParsedClientRequest:
        """
        Parse a client's free-text request for auto parts.

        Sends a prompt to Gemini asking it to extract structured data:
        car_make, car_model, year, part_description, transmission_type, extra_notes.

        Args:
            message_text: Raw WhatsApp message from client.

        Returns:
            ParsedClientRequest with extracted fields (nulls if unknown).
        """
        prompt = f"""You are a parser for WhatsApp messages requesting car parts. 
Extract information from the message and return ONLY valid JSON (no markdown, no extra text).

JSON structure:
{{
  "car_make": <string or null>,
  "car_model": <string or null>,
  "year": <integer or null>,
  "part_description": <string or null>,
  "transmission_type": <string or null>,
  "extra_notes": <string or null>
}}

Message: {message_text}
"""

        response_text = await self._call_generate_content(prompt)
        if not response_text:
            logger.warning(f"Empty response from Gemini for client request parsing")
            return ParsedClientRequest()

        try:
            # Try to extract JSON from response (may contain markdown or extra text)
            json_str = response_text.strip()
            if json_str.startswith("```json"):
                json_str = json_str[7:]
            if json_str.endswith("```"):
                json_str = json_str[:-3]
            json_str = json_str.strip()

            data = json.loads(json_str)
            return ParsedClientRequest(**data)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse client request JSON: {e}\nResponse: {response_text}")
            return ParsedClientRequest()

    async def classify_jyr_message(self, message_text: str) -> JyrMessageClassification:
        """
        Classify a junkyard rep's message.

        Determines if the message is:
        - YES_NO_AVAILABILITY: Simple yes/no about having the part
        - DETAILS: Message includes price, condition, warranty, etc.
        - NEGOTIATION_REPLY: Response to a counter-offer

        Args:
            message_text: Raw WhatsApp message from JYR.

        Returns:
            JyrMessageClassification with message_type and extracted fields.
        """
        prompt = f"""You are a classifier for WhatsApp messages from junkyard representatives selling car parts.
Analyze the message and return ONLY valid JSON (no markdown, no extra text).

Classify the message_type as one of: "YES_NO_AVAILABILITY", "DETAILS", "NEGOTIATION_REPLY"
Extract price, currency, condition, mileage, warranty if mentioned.
Extract accept_offer (true/false) or counter_price if relevant to negotiation.

JSON structure:
{{
  "message_type": <string>,
  "availability": <boolean or null>,
  "price": <number or null>,
  "currency": <string or null>,
  "condition": <string or null>,
  "mileage": <integer or null>,
  "warranty": <string or null>,
  "accept_offer": <boolean or null>,
  "counter_price": <number or null>
}}

Message: {message_text}
"""

        response_text = await self._call_generate_content(prompt)
        if not response_text:
            logger.warning(f"Empty response from Gemini for JYR classification")
            return JyrMessageClassification(message_type="UNKNOWN")

        try:
            json_str = response_text.strip()
            if json_str.startswith("```json"):
                json_str = json_str[7:]
            if json_str.endswith("```"):
                json_str = json_str[:-3]
            json_str = json_str.strip()

            data = json.loads(json_str)
            return JyrMessageClassification(**data)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JYR classification JSON: {e}\nResponse: {response_text}")
            return JyrMessageClassification(message_type="UNKNOWN")

    async def parse_client_negotiation(
        self, message_text: str, offers_summary: str
    ) -> ClientNegotiationParsed:
        """
        Parse a client's negotiation message given available offers.

        Determines if client wants to:
        - ACCEPT_OFFER: Select an offer to accept
        - COUNTER_OFFER: Make a counter-price
        - ASK_QUESTION: Ask clarifying question
        - CANCEL: Cancel the negotiation
        - UNKNOWN: Cannot parse

        Args:
            message_text: Client's WhatsApp message.
            offers_summary: Formatted summary of available offers for context.

        Returns:
            ClientNegotiationParsed with action and relevant fields.
        """
        prompt = f"""You are a parser for WhatsApp negotiation messages from customers buying car parts.
Given the available offers and the client message, determine the client's action.
Return ONLY valid JSON (no markdown, no extra text).

Available offers:
{offers_summary}

Client message: {message_text}

Determine:
- client_action: one of "ACCEPT_OFFER", "COUNTER_OFFER", "ASK_QUESTION", "CANCEL", "UNKNOWN"
- chosen_offer_id: if accepting, the ID of the chosen offer
- counter_price: if making counter-offer, the proposed price
- question: if asking question, the question text

JSON structure:
{{
  "client_action": <string>,
  "chosen_offer_id": <integer or null>,
  "counter_price": <number or null>,
  "question": <string or null>
}}
"""

        response_text = await self._call_generate_content(prompt)
        if not response_text:
            logger.warning(f"Empty response from Gemini for client negotiation parsing")
            return ClientNegotiationParsed(client_action="UNKNOWN")

        try:
            json_str = response_text.strip()
            if json_str.startswith("```json"):
                json_str = json_str[7:]
            if json_str.endswith("```"):
                json_str = json_str[:-3]
            json_str = json_str.strip()

            data = json.loads(json_str)
            return ClientNegotiationParsed(**data)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse client negotiation JSON: {e}\nResponse: {response_text}")
            return ClientNegotiationParsed(client_action="UNKNOWN")


# Global client instance
_gemini_client: Optional[GeminiClient] = None


def get_gemini_client() -> GeminiClient:
    """Get or create global Gemini client instance."""
    global _gemini_client
    if _gemini_client is None:
        _gemini_client = GeminiClient(api_key=settings.GEMINI_API_KEY, model=settings.GEMINI_MODEL)
    return _gemini_client


async def close_gemini_client():
    """Close the global Gemini client."""
    global _gemini_client
    if _gemini_client:
        await _gemini_client.close()
        _gemini_client = None
