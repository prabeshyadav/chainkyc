from io import BytesIO
from unittest.mock import patch

import requests
from django.test import SimpleTestCase, override_settings

from storage.ipfs import IPFSStorage


def send_through(action):
    with patch.object(requests.Session, "send") as send:
        send.return_value.content = b"payload"
        result = action(IPFSStorage())
    return result, send.call_args.args[0]


@override_settings(PINATA_JWT="pinata-api-token")
class IPFSStorageTests(SimpleTestCase):
    @override_settings(PINATA_GATEWAY="https://example.mypinata.cloud/")
    def test_download_uses_the_dedicated_gateway(self):
        content, request = send_through(lambda storage: storage.download("QmCid"))

        self.assertEqual(content, b"payload")
        self.assertEqual(request.url, "https://example.mypinata.cloud/ipfs/QmCid")

    @override_settings(PINATA_GATEWAY=None)
    def test_download_falls_back_to_the_public_gateway(self):
        _, request = send_through(lambda storage: storage.download("QmCid"))

        self.assertEqual(request.url, "https://gateway.pinata.cloud/ipfs/QmCid")

    @override_settings(PINATA_GATEWAY="https://example.mypinata.cloud")
    def test_download_does_not_send_the_pinata_api_token(self):
        _, request = send_through(lambda storage: storage.download("QmCid"))

        self.assertNotIn("Authorization", request.headers)

    def test_upload_sends_the_pinata_api_token(self):
        _, request = send_through(lambda storage: storage.upload(BytesIO(b"encrypted")))

        self.assertEqual(request.url, "https://api.pinata.cloud/pinning/pinFileToIPFS")
        self.assertEqual(request.headers["Authorization"], "Bearer pinata-api-token")
