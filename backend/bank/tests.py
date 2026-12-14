import hashlib
from unittest.mock import MagicMock, patch

from cryptography.fernet import Fernet
from django.test import TestCase, override_settings
from web3.exceptions import ContractLogicError

from management.auth import create_access_token
from management.models import User, UserRole
from storage.ipfs import IPFSStorage
from verification.encryption import KYCEncryption

CUSTOMER = "0x" + "c" * 40
VERIFIER = "0x" + "d" * 40
PACKAGE = {
    "submission": {
        "id": "s-1",
        "status": "APPROVED",
        "version": 1,
        "created_at": "2026-01-01T00:00:00+00:00",
        "updated_at": "2026-01-02T00:00:00+00:00",
    },
    "user": {
        "wallet_address": CUSTOMER,
        "full_name": "Sita Sharma",
        "date_of_birth": "1990-01-01",
        "country": "Nepal",
        "nationality": "Nepali",
        "phone_number": "+9779800000000",
        "email": "sita@example.com",
        "address": "Kathmandu",
        "document_number": "12-01-70-04521",
    },
    "documents": {"document_type": "CITIZENSHIP", "identity_document": "aWQ=", "selfie": "c2Vs"},
    "verification": {
        "verifier_wallet": VERIFIER,
        "remarks": "",
        "verified_at": "2026-01-02T00:00:00+00:00",
    },
}
NO_KYC = ContractLogicError("execution reverted: No verified KYC")


@override_settings(KYC_ENCRYPTION_KEY=Fernet.generate_key().decode())
class BankKycTests(TestCase):
    def setUp(self):
        bank = User.objects.create(wallet_address="0x" + "b" * 40, role=UserRole.BANK)
        self.auth = {"HTTP_AUTHORIZATION": f"Bearer {create_access_token(bank)}"}

        registry = patch("bank.service.kyc_registry", new=MagicMock())
        self.registry = registry.start()
        self.addCleanup(registry.stop)

        access = patch("bank.service.has_access", return_value=True)
        self.has_access = access.start()
        self.addCleanup(access.stop)

    def onchain_record(self, encrypted, version=1):
        return (version, "QmCid", hashlib.sha256(encrypted).digest(), 1700000000, VERIFIER)

    def test_kyc_view_reads_the_registry_once(self):
        encrypted = KYCEncryption().encrypt(PACKAGE)
        latest = self.registry.functions.getLatestKYC.return_value.call
        latest.return_value = self.onchain_record(encrypted)

        with patch.object(IPFSStorage, "download", return_value=encrypted) as download:
            response = self.client.get(f"/api/banks/kyc/{CUSTOMER}", **self.auth)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["kyc_data"]["user"]["full_name"], "Sita Sharma")
        download.assert_called_once_with("QmCid")
        latest.assert_called_once()
        self.registry.functions.hasVerifiedKYC.assert_not_called()

    def test_kyc_view_reports_missing_kyc(self):
        self.registry.functions.getLatestKYC.return_value.call.side_effect = NO_KYC

        response = self.client.get(f"/api/banks/kyc/{CUSTOMER}", **self.auth)

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json(), {"message": "User has no verified KYC"})

    def test_kyc_view_requires_access(self):
        self.has_access.return_value = False

        response = self.client.get(f"/api/banks/kyc/{CUSTOMER}", **self.auth)

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json(), {"message": "Bank does not have access"})
        self.registry.functions.getLatestKYC.assert_not_called()

    def test_public_verification_reads_the_registry_once(self):
        public = self.registry.functions.getPublicKYC.return_value.call
        public.return_value = self.onchain_record(b"package", version=2)

        response = self.client.get(f"/api/banks/verify/{CUSTOMER}", **self.auth)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["version"], 2)
        public.assert_called_once()
        self.registry.functions.hasVerifiedKYC.assert_not_called()

    def test_public_verification_of_unverified_wallet_returns_404(self):
        self.registry.functions.getPublicKYC.return_value.call.side_effect = NO_KYC

        response = self.client.get(f"/api/banks/verify/{CUSTOMER}", **self.auth)

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json(), {"message": "User has no verified KYC"})
