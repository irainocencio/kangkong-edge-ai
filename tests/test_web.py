
"""Tests for the Flask web application."""

from types import SimpleNamespace
from unittest.mock import Mock

from app.web import create_app


def make_test_client():
    monitoring_controller = Mock()
    monitoring_controller.get_status.return_value = {
        "running": False
    }

    dataset_service = Mock()
    dataset_service.status.return_value = {
        "session_id": "collection_test",
        "image_count": 0,
        "directory": "datasets/raw/collection_test/images",
    }

    application = SimpleNamespace(
        monitoring_controller=monitoring_controller,
        dataset_collection_service=dataset_service,
    )

    app = create_app(application)
    app.config["TESTING"] = True

    return app.test_client(), dataset_service


def test_dataset_status_returns_session_information():
    client, dataset_service = make_test_client()

    response = client.get("/api/dataset/status")

    assert response.status_code == 200
    assert response.json["session_id"] == "collection_test"
    assert response.json["image_count"] == 0
    dataset_service.status.assert_called_once()


def test_dataset_capture_returns_created_image():
    client, dataset_service = make_test_client()

    dataset_service.capture_one.return_value = {
        "image_id": "IMG_TEST123",
        "filename": "IMG_TEST123.jpg",
        "label_status": "unlabeled",
    }
    dataset_service.status.return_value["image_count"] = 1

    response = client.post("/api/dataset/capture")

    assert response.status_code == 201
    assert response.json["image"]["image_id"] == "IMG_TEST123"
    assert response.json["status"]["image_count"] == 1
    dataset_service.capture_one.assert_called_once()


def test_dataset_capture_returns_conflict_when_camera_is_busy():
    client, dataset_service = make_test_client()

    dataset_service.capture_one.side_effect = RuntimeError(
        "Camera is busy with another operation."
    )

    response = client.post("/api/dataset/capture")

    assert response.status_code == 409
    assert "Camera is busy" in response.json["error"]


def test_dataset_capture_returns_server_error_on_unexpected_failure():
    client, dataset_service = make_test_client()

    dataset_service.capture_one.side_effect = OSError(
        "Camera hardware failure"
    )

    response = client.post("/api/dataset/capture")

    assert response.status_code == 500
    assert response.json["error"] == "Dataset image capture failed."


def test_dataset_routes_return_unavailable_without_service():
    monitoring_controller = Mock()
    application = SimpleNamespace(
        monitoring_controller=monitoring_controller,
        dataset_collection_service=None,
    )

    app = create_app(application)
    client = app.test_client()

    status_response = client.get("/api/dataset/status")
    capture_response = client.post("/api/dataset/capture")

    assert status_response.status_code == 503
    assert capture_response.status_code == 503
