from io import BytesIO
from pathlib import Path

import requests
from django.conf import settings

PUBLIC_GATEWAY = "https://gateway.pinata.cloud"


class IPFSStorage:
    BASE_URL = "https://api.pinata.cloud"

    def __init__(self):
        self.session = requests.Session()

    def upload(self, file):
        """
        Upload a Django UploadedFile or any file-like object to IPFS.
        Returns the Pinata response.
        """

        url = f"{self.BASE_URL}/pinning/pinFileToIPFS"

        filename = Path(
            getattr(file, "name", "document")
        ).name

        files = {
            "file": (filename, file)
        }

        response = self.session.post(
            url,
            files=files,
            headers={"Authorization": f"Bearer {settings.PINATA_JWT}"},
            timeout=60,
        )

        response.raise_for_status()

        return response.json()

    def upload_bytes(
        self,
        data: bytes,
        filename="kyc.enc",
    ):
        """
        Upload raw bytes directly to IPFS.
        """

        file = BytesIO(data)
        file.name = filename

        return self.upload(file)

    def download(self, cid):
        gateway = (settings.PINATA_GATEWAY or PUBLIC_GATEWAY).rstrip("/")
        url = f"{gateway}/ipfs/{cid}"

        response = self.session.get(
            url,
            timeout=60,
        )

        response.raise_for_status()

        return response.content


ipfs_storage = IPFSStorage()
