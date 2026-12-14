import shutil
import tempfile
import uuid
from unittest.mock import patch

from cryptography.fernet import Fernet
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from kyc.models import DocumentType, KYCDocument, KYCStatus, KYCSubmission
from management.auth import create_access_token
from management.models import User, UserRole
from storage.ipfs import IPFSStorage
from verification.models import BlockchainRecord, Verification

JPEG_BYTES = b"\xff\xd8\xff\xe0" + b"\x00" * 64
PDF_BYTES = b"%PDF-1.4\n" + b"\x00" * 64
TX_HASH = "0x" + "ab" * 32
DATA_HASH = "0x" + "11" * 32


def make_user(index, role=UserRole.USER):
    return User.objects.create(wallet_address=f"0x{index:040x}", role=role)


def make_submission(user, status=KYCStatus.PENDING):
    return KYCSubmission.objects.create(
        user=user,
        full_name=f"Applicant {user.wallet_address[-4:]}",
        date_of_birth="1990-01-01",
        country="Nepal",
        nationality="Nepali",
        document_number="12-01-70-04521",
        phone_number="+9779800000000",
        email="applicant@example.com",
        address="Kathmandu",
        status=status,
    )


def bearer(user):
    return {"HTTP_AUTHORIZATION": f"Bearer {create_access_token(user)}"}


class VerifierApiTestCase(TestCase):
    def setUp(self):
        self.verifier = make_user(1, UserRole.VERIFIER)
        self.auth = bearer(self.verifier)

    def use_temp_media(self):
        media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media, ignore_errors=True)
        override = override_settings(MEDIA_ROOT=media)
        override.enable()
        self.addCleanup(override.disable)

    def add_documents(self, submission):
        selfie = KYCDocument.objects.create(
            submission=submission,
            document_type=DocumentType.SELFIE,
            file=SimpleUploadedFile("selfie.jpg", JPEG_BYTES),
        )
        identity = KYCDocument.objects.create(
            submission=submission,
            document_type=DocumentType.CITIZENSHIP,
            file=SimpleUploadedFile("citizenship.pdf", PDF_BYTES),
        )
        return selfie, identity


class SubmissionListQueryTests(VerifierApiTestCase):
    def list_with_verifications(self, status, first_index):
        expected = {}
        for index in range(first_index, first_index + 3):
            submission = make_submission(make_user(index), status)
            verification = Verification.objects.create(
                submission=submission,
                verifier=self.verifier,
                remarks="Checked",
            )
            expected[str(submission.id)] = str(verification.id)
        return expected

    def test_pending_list_runs_a_fixed_number_of_queries(self):
        for index in range(10, 13):
            make_submission(make_user(index))

        with self.assertNumQueries(2):
            response = self.client.get("/api/verification/pending", **self.auth)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 3)
        self.assertTrue(all(item["verification_id"] is None for item in response.json()))

    def test_rejected_list_runs_a_fixed_number_of_queries(self):
        expected = self.list_with_verifications(KYCStatus.REJECTED, 20)

        with self.assertNumQueries(2):
            response = self.client.get("/api/verification/rejected", **self.auth)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            {item["submission_id"]: item["verification_id"] for item in response.json()},
            expected,
        )

    def test_approved_list_runs_a_fixed_number_of_queries(self):
        expected = self.list_with_verifications(KYCStatus.APPROVED, 30)

        with self.assertNumQueries(2):
            response = self.client.get("/api/verification/approved", **self.auth)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            {item["submission_id"]: item["verification_id"] for item in response.json()},
            expected,
        )


class DashboardTests(VerifierApiTestCase):
    def test_uploaded_count_ignores_records_that_were_never_anchored(self):
        for index, transaction_hash in ((40, TX_HASH), (41, None)):
            submission = make_submission(make_user(index), KYCStatus.APPROVED)
            verification = Verification.objects.create(
                submission=submission,
                verifier=self.verifier,
            )
            BlockchainRecord.objects.create(
                verification=verification,
                ipfs_cid="QmCid",
                data_hash=DATA_HASH,
                transaction_hash=transaction_hash,
                kyc_version=1,
            )

        response = self.client.get("/api/verification/dashboard", **self.auth)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["approved"], 2)
        self.assertEqual(response.json()["uploaded_to_blockchain"], 1)


@override_settings(KYC_ENCRYPTION_KEY=Fernet.generate_key().decode())
class PrepareForBlockchainTests(VerifierApiTestCase):
    def setUp(self):
        super().setUp()
        self.use_temp_media()
        submission = make_submission(make_user(50), KYCStatus.APPROVED)
        self.add_documents(submission)
        self.verification = Verification.objects.create(
            submission=submission,
            verifier=self.verifier,
        )

    def prepare(self):
        return self.client.post(
            f"/api/verification/{self.verification.id}/prepare",
            **self.auth,
        )

    def test_retry_reuses_the_package_already_pinned(self):
        with patch.object(IPFSStorage, "upload", return_value={"IpfsHash": "QmFirst"}) as upload:
            first = self.prepare()
            second = self.prepare()

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(upload.call_count, 1)
        self.assertEqual(first.json()["ipfs_cid"], "QmFirst")
        self.assertEqual(second.json(), first.json())

    def test_anchored_verification_is_not_prepared_again(self):
        BlockchainRecord.objects.create(
            verification=self.verification,
            ipfs_cid="QmCid",
            data_hash=DATA_HASH,
            transaction_hash=TX_HASH,
            kyc_version=1,
        )

        with patch.object(IPFSStorage, "upload") as upload:
            response = self.prepare()

        self.assertEqual(response.status_code, 400)
        upload.assert_not_called()


class VerifierDocumentTests(VerifierApiTestCase):
    def setUp(self):
        super().setUp()
        self.use_temp_media()
        self.submission = make_submission(make_user(60))
        self.selfie, self.identity = self.add_documents(self.submission)

    def download(self, document_id, **headers):
        return self.client.get(f"/api/verification/documents/{document_id}", **headers)

    def test_verifier_can_download_a_document(self):
        response = self.download(self.selfie.id, **self.auth)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/jpeg")
        self.assertEqual(b"".join(response.streaming_content), JPEG_BYTES)

    def test_pdf_is_served_as_pdf(self):
        response = self.download(self.identity.id, **self.auth)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertEqual(b"".join(response.streaming_content), PDF_BYTES)

    def test_anonymous_request_is_rejected(self):
        response = self.download(self.selfie.id)

        self.assertEqual(response.status_code, 401)

    def test_customer_cannot_download_documents(self):
        response = self.download(self.selfie.id, **bearer(self.submission.user))

        self.assertEqual(response.status_code, 401)

    def test_unknown_document_returns_404(self):
        response = self.download(uuid.uuid4(), **self.auth)

        self.assertEqual(response.status_code, 404)

    def test_detail_returns_document_ids_instead_of_storage_paths(self):
        response = self.client.get(f"/api/verification/{self.submission.id}", **self.auth)

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["selfie_id"], str(self.selfie.id))
        self.assertEqual(body["identity_document_id"], str(self.identity.id))
        self.assertEqual(body["document_type"], DocumentType.CITIZENSHIP)
        self.assertNotIn("selfie", body)
        self.assertNotIn("identity_document", body)
