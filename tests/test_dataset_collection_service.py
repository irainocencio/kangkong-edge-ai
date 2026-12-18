
"""Tests for the dataset collection service."""

import hashlib
import json
from datetime import datetime
from threading import Lock
from types import SimpleNamespace
from unittest.mock import Mock

import cv2
import numpy as np
import pytest

from app.services.dataset_collection_service import (
    DatasetCollectionService,
)


def make_service(tmp_path, monkeypatch):
    """Create a dataset collection service with a mock camera."""

    camera_raw_directory = tmp_path / "camera_raw"
    datasets_directory = tmp_path / "datasets"

    camera_raw_directory.mkdir(parents=True)

    fake_image = np.zeros(
        (480, 640, 3),
        dtype=np.uint8,
    )

    camera = Mock()

    def capture():
        image_path = camera_raw_directory / "captured.jpg"

        assert cv2.imwrite(
            str(image_path),
            fake_image,
        )

        return SimpleNamespace(
            path=image_path,
            timestamp=datetime(2026, 12, 18, 10, 30, 0),
            width=640,
            height=480,
        )

    camera.capture.side_effect = capture

    mock_settings = SimpleNamespace(
        storage=SimpleNamespace(
            datasets_directory=datasets_directory,
        )
    )

    monkeypatch.setattr(
        "app.services.dataset_collection_service.settings",
        mock_settings,
    )

    service = DatasetCollectionService(
        camera=camera,
        execution_lock=Lock(),
    )

    return service, camera, camera_raw_directory


def test_capture_one_saves_image_and_metadata(
    tmp_path,
    monkeypatch,
):
    """Capture should save an image and register its metadata."""

    service, camera, camera_raw_directory = make_service(
        tmp_path,
        monkeypatch,
    )

    record = service.capture_one()

    image_path = service._images / record["filename"]

    assert image_path.is_file()
    assert record["image_id"].startswith("IMG_")
    assert record["filename"].endswith(".jpg")

    assert record["collection_id"] == service.status()["session_id"]
    assert record["plant_id"] is None
    assert record["class_label"] is None
    assert record["label_status"] == "unlabeled"

    assert record["width"] == 640
    assert record["height"] == 480

    assert len(record["sha256"]) == 64

    actual_checksum = hashlib.sha256(
        image_path.read_bytes()
    ).hexdigest()

    assert record["sha256"] == actual_checksum

    manifest_records = [
        json.loads(line)
        for line in service._manifest.read_text(
            encoding="utf-8",
        ).splitlines()
    ]

    assert manifest_records == [record]
    assert service.status()["image_count"] == 1

    assert image_path.parent == service._images

    assert not (camera_raw_directory / "captured.jpg").exists()

    camera.capture.assert_called_once()


def test_capture_rejects_when_camera_is_busy(
    tmp_path,
    monkeypatch,
):
    """Dataset capture must not interrupt another camera operation."""

    service, camera, _ = make_service(
        tmp_path,
        monkeypatch,
    )

    assert service._execution_lock.acquire(blocking=False)

    try:
        with pytest.raises(
            RuntimeError,
            match="Camera is busy",
        ):
            service.capture_one()
    finally:
        service._execution_lock.release()

    camera.capture.assert_not_called()
    assert service.status()["image_count"] == 0


def test_each_capture_gets_a_unique_image_id(
    tmp_path,
    monkeypatch,
):
    """Each captured image should have a unique identifier."""

    service, camera, _ = make_service(
        tmp_path,
        monkeypatch,
    )

    first = service.capture_one()
    second = service.capture_one()

    assert first["image_id"] != second["image_id"]
    assert first["filename"] != second["filename"]

    assert service.status()["image_count"] == 2

    assert (service._images / first["filename"]).is_file()
    assert (service._images / second["filename"]).is_file()

    camera.capture.assert_called()
    assert camera.capture.call_count == 2


def test_manifest_failure_preserves_image_and_releases_lock(
    tmp_path,
    monkeypatch,
):
    """A manifest failure must not destroy the captured original."""

    service, camera, camera_raw_directory = make_service(
        tmp_path,
        monkeypatch,
    )

    original_open = type(service._manifest).open

    def failing_manifest_open(path, *args, **kwargs):
        if path == service._manifest:
            raise OSError("Simulated manifest write failure")

        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(
        type(service._manifest),
        "open",
        failing_manifest_open,
    )

    with pytest.raises(
        OSError,
        match="Simulated manifest write failure",
    ):
        service.capture_one()

    saved_images = list(service._images.glob("IMG_*.jpg"))

    assert len(saved_images) == 1
    assert saved_images[0].is_file()

    assert service.status()["image_count"] == 0

    assert not (camera_raw_directory / "captured.jpg").exists()

    assert service._execution_lock.acquire(blocking=False)
    service._execution_lock.release()

    camera.capture.assert_called_once()


def test_partial_manifest_write_is_rolled_back(
    tmp_path,
    monkeypatch,
):
    """A failed partial write must not corrupt the JSONL manifest."""

    service, camera, _ = make_service(
        tmp_path,
        monkeypatch,
    )

    original_open = type(service._manifest).open

    class FailingWriter:
        def __init__(self, stream):
            self._stream = stream

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            self._stream.close()

        def seek(self, *args):
            return self._stream.seek(*args)

        def tell(self):
            return self._stream.tell()

        def truncate(self, *args):
            return self._stream.truncate(*args)

        def flush(self):
            return self._stream.flush()

        def write(self, content):
            self._stream.write(content[:20])
            raise OSError(
                "Simulated partial manifest write failure"
            )

    def failing_open(path, *args, **kwargs):
        stream = original_open(path, *args, **kwargs)

        if path == service._manifest:
            return FailingWriter(stream)

        return stream

    monkeypatch.setattr(
        type(service._manifest),
        "open",
        failing_open,
    )

    with pytest.raises(
        OSError,
        match="Simulated partial manifest write failure",
    ):
        service.capture_one()

    # Read using the original open method, bypassing the mock.
    with original_open(
        service._manifest,
        "r",
        encoding="utf-8",
    ) as stream:
        assert stream.read() == ""

    saved_images = list(service._images.glob("IMG_*.jpg"))

    assert len(saved_images) == 1
    assert saved_images[0].is_file()

    assert service.status()["image_count"] == 0

    assert service._execution_lock.acquire(blocking=False)
    service._execution_lock.release()

    camera.capture.assert_called_once()


def test_invalid_camera_image_is_rejected_and_temp_file_removed(
    tmp_path,
    monkeypatch,
):
    """An unreadable camera capture should be rejected and cleaned up."""

    service, camera, camera_raw_directory = make_service(
        tmp_path,
        monkeypatch,
    )

    def capture_invalid_image():
        image_path = camera_raw_directory / "invalid.jpg"
        image_path.write_bytes(b"not a valid image")

        return SimpleNamespace(
            path=image_path,
            timestamp=datetime(2026, 12, 18, 10, 30, 0),
            width=640,
            height=480,
        )

    camera.capture.side_effect = capture_invalid_image

    with pytest.raises(
        ValueError,
        match="Captured image could not be decoded",
    ):
        service.capture_one()

    assert not (
        camera_raw_directory / "invalid.jpg"
    ).exists()

    assert service.status()["image_count"] == 0

    assert service._execution_lock.acquire(blocking=False)
    service._execution_lock.release()

    camera.capture.assert_called_once()
