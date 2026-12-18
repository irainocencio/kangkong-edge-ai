
"""Tests for the Bootstrap composition root."""

from threading import Event, Thread
from unittest.mock import Mock, patch

from app.core.bootstrap import Bootstrap
from app.core.application import Application
from app.services.dataset_collection_service import DatasetCollectionService


def test_bootstrap_build_returns_application():
    application = Bootstrap().build()
    assert isinstance(application, Application)


def test_bootstrap_build_is_not_none():
    application = Bootstrap().build()
    assert application is not None


def test_application_has_scheduler():
    application = Bootstrap().build()
    assert application.scheduler is not None


def test_application_has_lifecycle():
    application = Bootstrap().build()
    assert application.lifecycle is not None


def test_application_has_dataset_collection_service():
    application = Bootstrap().build()
    assert isinstance(
        application.dataset_collection_service,
        DatasetCollectionService,
    )


def test_dataset_collection_uses_same_camera_service():
    application = Bootstrap().build()

    assert (
        application.dataset_collection_service._camera
        is application.monitoring_manager.camera
    )


def test_application_shutdown_closes_camera_and_sensor(monkeypatch):
    """Application shutdown should release both hardware services."""

    monkeypatch.setenv("KANGKONG_HARDWARE", "mock")
    application = Bootstrap().build()

    camera_close = Mock()
    sensor_close = Mock()

    application.monitoring_manager.camera.close = camera_close
    application.monitoring_manager.sensor.close = sensor_close

    application.shutdown()

    camera_close.assert_called_once()
    sensor_close.assert_called_once()


def test_application_shutdown_waits_for_shared_execution_lock(
    monkeypatch,
):
    """Hardware must remain open until active operations finish."""

    monkeypatch.setenv("KANGKONG_HARDWARE", "mock")
    application = Bootstrap().build()

    camera_close = Mock()
    sensor_close = Mock()

    application.monitoring_manager.camera.close = camera_close
    application.monitoring_manager.sensor.close = sensor_close

    execution_lock = application.scheduler.execution_lock
    execution_lock.acquire()

    shutdown_finished = Event()

    def shutdown_application():
        try:
            application.shutdown()
        finally:
            shutdown_finished.set()

    shutdown_thread = Thread(target=shutdown_application)

    try:
        shutdown_thread.start()

        assert not shutdown_finished.wait(timeout=0.2)

        camera_close.assert_not_called()
        sensor_close.assert_not_called()

    finally:
        execution_lock.release()

    shutdown_thread.join(timeout=2)

    assert not shutdown_thread.is_alive()
    assert shutdown_finished.is_set()

    camera_close.assert_called_once()
    sensor_close.assert_called_once()


def test_application_shutdown_is_idempotent(monkeypatch):
    """Repeated shutdown calls must not release hardware twice."""

    monkeypatch.setenv("KANGKONG_HARDWARE", "mock")
    application = Bootstrap().build()

    camera_close = Mock()
    sensor_close = Mock()

    application.monitoring_manager.camera.close = camera_close
    application.monitoring_manager.sensor.close = sensor_close

    application.shutdown()
    application.shutdown()

    camera_close.assert_called_once()
    sensor_close.assert_called_once()

def test_concurrent_shutdown_closes_hardware_only_once(monkeypatch):
    """Concurrent shutdown calls must not close hardware twice."""

    from threading import Thread
    from unittest.mock import Mock

    monkeypatch.setenv("KANGKONG_HARDWARE", "mock")
    application = Bootstrap().build()

    camera_close = Mock()
    sensor_close = Mock()

    application.monitoring_manager.camera.close = camera_close
    application.monitoring_manager.sensor.close = sensor_close

    threads = [
        Thread(target=application.shutdown)
        for _ in range(5)
    ]

    for thread in threads:
        thread.start()

    for thread in threads:
        thread.join(timeout=3)

    assert all(not thread.is_alive() for thread in threads)
    camera_close.assert_called_once()
    sensor_close.assert_called_once()