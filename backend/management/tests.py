import jwt
from django.conf import settings
from django.test import TestCase
from django.utils import timezone

from management.auth import create_access_token, create_refresh_token
from management.models import User, UserRole, WalletNonce


class AuthTokenTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(
            wallet_address="0xAbCdEf1234567890AbCdEf1234567890AbCdEf12",
            role=UserRole.USER,
        )

    def test_wallet_address_normalized_to_lowercase(self):
        self.assertEqual(
            self.user.wallet_address,
            "0xabcdef1234567890abcdef1234567890abcdef12",
        )

    def test_create_access_token_contains_expected_claims(self):
        token = create_access_token(self.user)
        decoded = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        self.assertEqual(decoded["sub"], str(self.user.id))
        self.assertEqual(decoded["wallet"], self.user.wallet_address)
        self.assertEqual(decoded["type"], "access")

    def test_create_refresh_token_contains_expected_claims(self):
        token = create_refresh_token(self.user)
        decoded = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        self.assertEqual(decoded["sub"], str(self.user.id))
        self.assertEqual(decoded["type"], "refresh")


class WalletNonceTests(TestCase):
    def test_generate_nonce_and_expiry(self):
        nonce_a = WalletNonce.generate_nonce()
        nonce_b = WalletNonce.generate_nonce()
        self.assertEqual(len(nonce_a), 64)
        self.assertNotEqual(nonce_a, nonce_b)
        self.assertGreater(WalletNonce.expiry_time(), timezone.now())
