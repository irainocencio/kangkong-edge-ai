"""One-at-a-time raw image collection for the research dataset."""
import json
import threading
import uuid
from datetime import datetime
from pathlib import Path

import cv2

from app.services.camera_service import CameraService
from app.config.settings import settings


class DatasetCollectionService:
    """Capture original images independently of the monitoring pipeline."""

    def __init__(self, camera: CameraService) -> None:
        self._camera = camera
        self._lock = threading.Lock()
        self._session_id = datetime.now().strftime("collection_%Y%m%d_%H%M%S")
        self._root = settings.storage.datasets_directory / "raw" / self._session_id
        self._images = self._root / "images"
        self._manifest = self._root / "metadata.jsonl"
        self._count = 0

    def status(self) -> dict:
        return {
            "session_id": self._session_id,
            "image_count": self._count,
            "directory": str(self._images),
        }

    def capture_one(self) -> dict:
        """Capture, decode-check, and register one original image."""
        if not self._lock.acquire(blocking=False):
            raise RuntimeError("A dataset capture is already in progress.")
        try:
            self._images.mkdir(parents=True, exist_ok=True)
            captured = self._camera.capture()
            image = cv2.imread(str(captured.path), cv2.IMREAD_COLOR)
            if image is None:
                captured.path.unlink(missing_ok=True)
                raise ValueError("Captured image could not be decoded.")

            height, width = image.shape[:2]
            image_id = f"IMG_{uuid.uuid4().hex[:12].upper()}"
            destination = self._images / f"{image_id}.jpg"
            captured.path.replace(destination)

            record = {
                "image_id": image_id,
                "filename": destination.name,
                "captured_at": captured.timestamp.isoformat(),
                "camera": "OV5647_or_configured_camera",
                "width": width,
                "height": height,
                "color_mode": "RGB",
                "collection_id": self._session_id,
                "class_label": None,
                "label_status": "unlabeled",
                "sha256": __import__("hashlib").sha256(destination.read_bytes()).hexdigest(),
            }
            with self._manifest.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(record) + "\n")
            self._count += 1
            return record
        finally:
            self._lock.release()
