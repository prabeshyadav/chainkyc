from datetime import timedelta
from unittest.mock import patch

import jwt
from django.conf import settings
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from eth_account import Account
from eth_account.messages import encode_defunct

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


@patch("management.auth_api.get_wallet_role", return_value=UserRole.USER)
class WalletLoginTests(TestCase):
    def setUp(self):
        cache.clear()
        self.account = Account.create()
        self.wallet = self.account.address

    def request_nonce(self, wallet):
        return self.client.post(
            "/api/auth/nonce",
            {"wallet_address": wallet},
            content_type="application/json",
        )

    def challenge(self, wallet=None):
        response = self.request_nonce(wallet or self.wallet)
        self.assertEqual(response.status_code, 200)
        return response.json()

    def sign(self, message, account=None):
        signed = (account or self.account).sign_message(encode_defunct(text=message))
        return signed.signature.to_0x_hex()

    def login(self, **payload):
        return self.client.post("/api/auth/login", payload, content_type="application/json")

    def test_login_without_signature_is_rejected(self, get_role):
        response = self.login(wallet_address=self.wallet)

        self.assertEqual(response.status_code, 422)
        self.assertFalse(User.objects.exists())
        get_role.assert_not_called()

    def test_login_with_signed_nonce_returns_token(self, get_role):
        challenge = self.challenge()

        response = self.login(
            wallet_address=self.wallet,
            nonce=challenge["nonce"],
            signature=self.sign(challenge["message"]),
        )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        user = User.objects.get(wallet_address=self.wallet.lower())
        claims = jwt.decode(body["access_token"], settings.SECRET_KEY, algorithms=["HS256"])
        self.assertEqual(claims["sub"], str(user.id))
        self.assertEqual(body["role"], UserRole.USER)
        self.assertEqual(body["wallet_address"], self.wallet)

    def test_nonce_cannot_be_reused(self, get_role):
        challenge = self.challenge()
        payload = {
            "wallet_address": self.wallet,
            "nonce": challenge["nonce"],
            "signature": self.sign(challenge["message"]),
        }

        first = self.login(**payload)
        second = self.login(**payload)

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 401)

    def test_signature_from_another_wallet_is_rejected(self, get_role):
        challenge = self.challenge()

        response = self.login(
            wallet_address=self.wallet,
            nonce=challenge["nonce"],
            signature=self.sign(challenge["message"], Account.create()),
        )

        self.assertEqual(response.status_code, 401)
        self.assertFalse(User.objects.exists())
        get_role.assert_not_called()

    def test_nonce_issued_for_another_wallet_is_rejected(self, get_role):
        challenge = self.challenge(Account.create().address)

        response = self.login(
            wallet_address=self.wallet,
            nonce=challenge["nonce"],
            signature=self.sign(challenge["message"]),
        )

        self.assertEqual(response.status_code, 401)

    def test_expired_nonce_is_rejected(self, get_role):
        challenge = self.challenge()
        WalletNonce.objects.filter(nonce=challenge["nonce"]).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )

        response = self.login(
            wallet_address=self.wallet,
            nonce=challenge["nonce"],
            signature=self.sign(challenge["message"]),
        )

        self.assertEqual(response.status_code, 401)

    def test_malformed_signature_is_rejected(self, get_role):
        challenge = self.challenge()

        response = self.login(
            wallet_address=self.wallet,
            nonce=challenge["nonce"],
            signature="0x1234",
        )

        self.assertEqual(response.status_code, 401)

    def test_nonce_request_rejects_invalid_wallet(self, get_role):
        response = self.request_nonce("not-a-wallet")

        self.assertEqual(response.status_code, 400)
        self.assertFalse(WalletNonce.objects.exists())

    def test_nonce_requests_are_throttled(self, get_role):
        statuses = [self.request_nonce(self.wallet).status_code for _ in range(11)]

        self.assertEqual(statuses[:10], [200] * 10)
        self.assertEqual(statuses[10], 429)
