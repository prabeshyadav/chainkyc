import json
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.test.client import BOUNDARY, MULTIPART_CONTENT, encode_multipart

from kyc.models import KYCDocument, KYCStatus, KYCSubmission
from management.auth import create_access_token
from management.models import User, UserRole

JPEG_BYTES = b"\xff\xd8\xff\xe0" + b"\x00" * 64
PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
PDF_BYTES = b"%PDF-1.4\n" + b"\x00" * 64
GIF_BYTES = b"GIF89a" + b"\x00" * 64
PERSONAL_DATA = {
    "full_name": "Sita Sharma",
    "date_of_birth": "1990-01-01",
    "country": "Nepal",
    "nationality": "Nepali",
    "document_number": "12-01-70-04521",
    "phone_number": "+9779800000000",
    "email": "sita@example.com",
    "address": "Kathmandu",
}


def upload(name, content):
    return SimpleUploadedFile(name, content)


def oversized(content):
    return content + b"\x00" * (5 * 1024 * 1024)


class KycApiTestCase(TestCase):
    def setUp(self):
        media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media, ignore_errors=True)
        override = override_settings(MEDIA_ROOT=media)
        override.enable()
        self.addCleanup(override.disable)

        self.user = User.objects.create(wallet_address="0x" + "a" * 40, role=UserRole.USER)
        self.auth = {"HTTP_AUTHORIZATION": f"Bearer {create_access_token(self.user)}"}

    def submit(self, identity_document, selfie):
        return self.client.post(
            "/api/kyc/",
            {
                "data": json.dumps(PERSONAL_DATA),
                "identity_document": identity_document,
                "selfie": selfie,
            },
            **self.auth,
        )


class SubmitKycUploadTests(KycApiTestCase):
    def test_valid_files_are_accepted(self):
        response = self.submit(upload("id.pdf", PDF_BYTES), upload("selfie.png", PNG_BYTES))

        self.assertEqual(response.status_code, 201)
        self.assertEqual(KYCDocument.objects.count(), 2)

    def test_oversized_identity_document_is_rejected(self):
        response = self.submit(
            upload("id.jpg", oversized(JPEG_BYTES)),
            upload("selfie.jpg", JPEG_BYTES),
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.json(),
            {"message": "Identity document must be 5 MB or smaller."},
        )
        self.assertFalse(KYCSubmission.objects.exists())

    def test_oversized_selfie_is_rejected(self):
        response = self.submit(
            upload("id.jpg", JPEG_BYTES),
            upload("selfie.jpg", oversized(JPEG_BYTES)),
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json(), {"message": "Selfie must be 5 MB or smaller."})

    def test_unsupported_identity_document_type_is_rejected(self):
        response = self.submit(upload("id.gif", GIF_BYTES), upload("selfie.jpg", JPEG_BYTES))

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.json(),
            {"message": "Identity document must be a JPEG, PNG or WebP image, or a PDF."},
        )
        self.assertFalse(KYCSubmission.objects.exists())

    def test_selfie_must_be_an_image(self):
        response = self.submit(upload("id.jpg", JPEG_BYTES), upload("selfie.pdf", PDF_BYTES))

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.json(),
            {"message": "Selfie must be a JPEG, PNG or WebP image."},
        )

    def test_update_rejects_oversized_selfie(self):
        created = self.submit(upload("id.jpg", JPEG_BYTES), upload("selfie.jpg", JPEG_BYTES))
        self.assertEqual(created.status_code, 201)
        submission_id = created.json()["id"]

        response = self.client.put(
            f"/api/kyc/{submission_id}",
            data=encode_multipart(
                BOUNDARY,
                {
                    "data": json.dumps(PERSONAL_DATA),
                    "selfie": upload("selfie.jpg", oversized(JPEG_BYTES)),
                },
            ),
            content_type=MULTIPART_CONTENT,
            **self.auth,
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json(), {"message": "Selfie must be 5 MB or smaller."})


class LatestKycTests(KycApiTestCase):
    def test_customer_without_submission_gets_404(self):
        response = self.client.get("/api/kyc/me", **self.auth)

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json(), {"message": "No KYC submission found."})

    def test_customer_gets_latest_submission(self):
        created = self.submit(upload("id.jpg", JPEG_BYTES), upload("selfie.jpg", JPEG_BYTES))
        self.assertEqual(created.status_code, 201)

        response = self.client.get("/api/kyc/me", **self.auth)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], KYCStatus.PENDING)
