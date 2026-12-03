import unittest
from unittest.mock import Mock, patch

from app import create_app
from services.sms import SmsConfigurationError, SmsProviderError, send_sms


class SmsServiceTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            {
                "TESTING": True,
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
                "WTF_CSRF_ENABLED": False,
            }
        )

    def test_sms_requires_credentials(self):
        with self.app.app_context(), patch("services.sms.requests.post") as post:
            with self.assertRaises(SmsConfigurationError):
                send_sms("+254712345678", "Payment confirmed.")
            post.assert_not_called()

    def test_sms_submits_registered_number_and_message(self):
        self.app.config.update(
            AFRICASTALKING_USERNAME="test-app",
            AFRICASTALKING_API_KEY="test-api-key",
            AFRICASTALKING_SENDER_ID="MATWANA",
        )
        response = Mock()
        response.json.return_value = {
            "SMSMessageData": {
                "Recipients": [{"status": "Success", "statusCode": 101}]
            }
        }
        with self.app.app_context(), patch(
            "services.sms.requests.post",
            return_value=response,
        ) as post:
            send_sms("+254712345678", "Payment confirmed.")

        post.assert_called_once()
        self.assertEqual(post.call_args.kwargs["data"]["to"], "+254712345678")
        self.assertEqual(post.call_args.kwargs["data"]["message"], "Payment confirmed.")
        self.assertEqual(post.call_args.kwargs["data"]["from"], "MATWANA")
        self.assertEqual(post.call_args.kwargs["headers"]["apiKey"], "test-api-key")

    def test_sms_provider_rejection_is_reported(self):
        self.app.config.update(
            AFRICASTALKING_USERNAME="test-app",
            AFRICASTALKING_API_KEY="test-api-key",
        )
        response = Mock()
        response.json.return_value = {
            "SMSMessageData": {
                "Recipients": [{"status": "Failed", "statusCode": 405}]
            }
        }
        with self.app.app_context(), patch(
            "services.sms.requests.post",
            return_value=response,
        ):
            with self.assertRaises(SmsProviderError):
                send_sms("+254712345678", "Payment confirmed.")


if __name__ == "__main__":
    unittest.main()
