from io import BytesIO
from typing import Any
from storage3 import create_client, SyncStorageClient # pylint: disable=import-error
from utils import get_image_metadata
from .save_strategy import SaveStrategy

class SupabaseSaveStrategy(SaveStrategy):
    client: SyncStorageClient
    bucket: str

    def __init__(self, supabase_id: str, token: str, bucket):
        url = f"https://{supabase_id}.supabase.co/storage/v1"
        headers = {
            "apiKey": token,
            "Authorization": f"Bearer {token}"
        }
        self.client = create_client(url=url, headers=headers, is_async=False)
        self.bucket = bucket

    def save(self, name: str, plot: Any):
        with BytesIO() as buffer:
            plot.savefig(buffer, format='png', metadata=get_image_metadata())
            image_bytes = buffer.getvalue()

        files = self.client.from_(self.bucket).list()
        file_exists = any(x['name'] == name for x in files)
        action = 'update' if file_exists else 'upload'
        headers = { "content-type": "image/png" }
        getattr(self.client.from_(self.bucket), action)(name, image_bytes, headers)
