
"""
Dataset collection service.

Responsible for capturing and registering original research images.
"""

import hashlib
import json
import shutil
import threading
import uuid
from datetime import datetime

import cv2

from app.config.settings import settings
from app.services.camera_service import CameraService


class DatasetCollectionService:
    """Capture original images independently of monitoring analysis."""

    def __init__(
        self,
        camera: CameraService,
        execution_lock,
    ) -> None:
        """
        Initialize the dataset collection service.

        Args:
            camera: Shared camera service.
            execution_lock: Lock shared with monitoring operations.
        """
        self._camera = camera
        self._execution_lock = execution_lock
        self._status_lock = threading.Lock()

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        unique_suffix = uuid.uuid4().hex[:6]

        self._session_id = (
            f"collection_{timestamp}_{unique_suffix}"
        )

        self._root = (
            settings.storage.datasets_directory
            / "raw"
            / self._session_id
        )

        self._images = self._root / "images"
        self._manifest = self._root / "metadata.jsonl"

        self._count = 0

    def status(self) -> dict:
        """Return the current collection session status."""

        with self._status_lock:
            image_count = self._count

        return {
            "session_id": self._session_id,
            "image_count": image_count,
            "directory": str(self._images),
        }

    def capture_one(self) -> dict:
        """Capture and register one original dataset image."""

        if not self._execution_lock.acquire(blocking=False):
            raise RuntimeError(
                "Camera is busy with another operation. "
                "Try again shortly."
            )

        try:
            return self._capture_and_register()
        finally:
            self._execution_lock.release()

    def _capture_and_register(self) -> dict:
        """Capture and register an image while holding the shared lock."""

        self._images.mkdir(
            parents=True,
            exist_ok=True,
        )

        captured = self._camera.capture()

        try:
            image = cv2.imread(
                str(captured.path),
                cv2.IMREAD_COLOR,
            )

            if image is None:
                raise ValueError(
                    "Captured image could not be decoded: "
                    f"{captured.path}"
                )

            height, width = image.shape[:2]

            image_id = f"IMG_{uuid.uuid4().hex[:12].upper()}"
            filename = f"{image_id}.jpg"

            destination = self._images / filename
            temporary_destination = destination.with_suffix(".tmp")

            # Copy first, then atomically finalize the destination.
            # This also supports Windows paths on different drives.
            try:
                shutil.copy2(
                    captured.path,
                    temporary_destination,
                )

                temporary_destination.replace(destination)

            except OSError:
                temporary_destination.unlink(missing_ok=True)
                raise

            checksum = hashlib.sha256(
                destination.read_bytes()
            ).hexdigest()

            record = {
                "image_id": image_id,
                "filename": filename,
                "captured_at": captured.timestamp.isoformat(),
                "camera": "OV5647_or_configured_camera",
                "width": width,
                "height": height,
                "color_mode": "RGB",
                "collection_id": self._session_id,
                "plant_id": None,
                "class_label": None,
                "label_status": "unlabeled",
                "sha256": checksum,
            }

            self._append_manifest_record(record)

            with self._status_lock:
                self._count += 1

            return record

        finally:
            # Always attempt to remove the temporary camera capture.
            # The finalized dataset image is stored separately.
            try:
                captured.path.unlink(missing_ok=True)
            except OSError:
                # Cleanup failure must not destroy the dataset image.
                pass

    def _append_manifest_record(self, record: dict) -> None:
        """Append one metadata record, rolling back partial writes."""

        self._manifest.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        with self._manifest.open(
            "a+",
            encoding="utf-8",
        ) as stream:
            stream.seek(0, 2)
            original_position = stream.tell()

            try:
                stream.write(json.dumps(record) + "\n")
                stream.flush()

            except Exception:
                stream.seek(original_position)
                stream.truncate()
                stream.flush()
                raise
