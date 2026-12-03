import logging

import requests
from flask import current_app


logger = logging.getLogger(__name__)
AFRICASTALKING_URL = "https://api.africastalking.com/version1/messaging"


class SmsConfigurationError(RuntimeError):
    pass


class SmsProviderError(RuntimeError):
    pass


def send_sms(phone_number: str, message: str) -> None:
    username = current_app.config.get("AFRICASTALKING_USERNAME")
    api_key = current_app.config.get("AFRICASTALKING_API_KEY")
    if not username or not api_key:
        raise SmsConfigurationError(
            "SMS is not configured. Set AFRICASTALKING_USERNAME and AFRICASTALKING_API_KEY."
        )

    data = {"username": username, "to": phone_number, "message": message}
    sender_id = current_app.config.get("AFRICASTALKING_SENDER_ID")
    if sender_id:
        data["from"] = sender_id
    try:
        response = requests.post(
            AFRICASTALKING_URL,
            data=data,
            headers={"apiKey": api_key, "Accept": "application/json"},
            timeout=current_app.config.get("SMS_TIMEOUT_SECONDS", 10),
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as error:
        raise SmsProviderError(f"Africa's Talking could not send the SMS: {error}") from error

    if not isinstance(payload, dict):
        raise SmsProviderError("Africa's Talking returned an unexpected response.")
    message_data = payload.get("SMSMessageData")
    if not isinstance(message_data, dict):
        raise SmsProviderError("Africa's Talking returned an unexpected response.")
    recipients = message_data.get("Recipients", [])
    if (
        not isinstance(recipients, list)
        or not recipients
        or not isinstance(recipients[0], dict)
        or recipients[0].get("status") != "Success"
    ):
        logger.error("Africa's Talking rejected SMS delivery.")
        raise SmsProviderError("Africa's Talking did not accept the SMS for delivery.")
