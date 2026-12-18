
"""Tests for Raspberry Pi hardware implementations."""

import importlib.util
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

from app.hardware.contracts.camera_hardware_contract import (
    CameraHardwareContract,
)
from app.hardware.contracts.sensor_hardware_contract import (
    SensorHardwareContract,
)


ROOT = Path(__file__).resolve().parents[1]


def load_hardware_module(monkeypatch, relative_path, modules):
    """Load a hardware module with mocked Raspberry Pi dependencies."""

    for name, module in modules.items():
        monkeypatch.setitem(sys.modules, name, module)

    module_name = f"test_{relative_path.stem}"

    spec = importlib.util.spec_from_file_location(
        module_name,
        ROOT / relative_path,
    )

    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, module_name, module)

    spec.loader.exec_module(module)

    return module


def test_pi_camera_closes_once(monkeypatch):
    """Camera stop and close should each execute only once."""

    camera = Mock()
    camera.create_still_configuration.return_value = {}

    picamera_module = ModuleType("picamera2")
    picamera_module.Picamera2 = Mock(return_value=camera)

    module = load_hardware_module(
        monkeypatch,
        Path("app/hardware/raspberry_pi/picamera2_hardware.py"),
        {"picamera2": picamera_module},
    )

    hardware = module.PiCameraHardware()

    assert isinstance(hardware, CameraHardwareContract)

    hardware.close()
    hardware.close()

    camera.stop.assert_called_once()
    camera.close.assert_called_once()


def test_pi_camera_rejects_capture_after_close(monkeypatch, tmp_path):
    """A closed camera must not accept further capture requests."""

    camera = Mock()
    camera.create_still_configuration.return_value = {}

    picamera_module = ModuleType("picamera2")
    picamera_module.Picamera2 = Mock(return_value=camera)

    module = load_hardware_module(
        monkeypatch,
        Path("app/hardware/raspberry_pi/picamera2_hardware.py"),
        {"picamera2": picamera_module},
    )

    hardware = module.PiCameraHardware()
    hardware.close()

    try:
        hardware.capture_image(tmp_path / "image.jpg")
    except RuntimeError as error:
        assert "already closed" in str(error)
    else:
        raise AssertionError("Closed camera should reject capture")

    camera.capture_file.assert_not_called()


def test_ads1115_releases_i2c_once(monkeypatch):
    """ADS1115 cleanup should release the I2C connection once."""

    i2c = Mock()

    busio_module = ModuleType("busio")
    busio_module.I2C = Mock(return_value=i2c)

    board_module = ModuleType("board")
    board_module.SCL = object()
    board_module.SDA = object()

    ads_module = ModuleType("adafruit_ads1x15.ads1115")
    ads_module.ADS1115 = Mock()
    ads_module.P0 = object()
    ads_module.P1 = object()

    adafruit_package = ModuleType("adafruit_ads1x15")
    adafruit_package.__path__ = []

    analog_module = ModuleType("adafruit_ads1x15.analog_in")
    analog_module.AnalogIn = Mock(
        return_value=SimpleNamespace(voltage=1.0)
    )

    module = load_hardware_module(
        monkeypatch,
        Path("app/hardware/raspberry_pi/ads1115_sensor_hardware.py"),
        {
            "board": board_module,
            "busio": busio_module,
            "adafruit_ads1x15": adafruit_package,
            "adafruit_ads1x15.ads1115": ads_module,
            "adafruit_ads1x15.analog_in": analog_module,
        },
    )

    hardware = module.ADS1115SensorHardware()

    assert isinstance(hardware, SensorHardwareContract)

    hardware.close()
    hardware.close()

    i2c.deinit.assert_called_once()


def test_ads1115_rejects_read_after_close(monkeypatch):
    """A closed ADS1115 connection must reject further reads."""

    i2c = Mock()

    busio_module = ModuleType("busio")
    busio_module.I2C = Mock(return_value=i2c)

    board_module = ModuleType("board")
    board_module.SCL = object()
    board_module.SDA = object()

    ads_module = ModuleType("adafruit_ads1x15.ads1115")
    ads_module.ADS1115 = Mock()
    ads_module.P0 = object()
    ads_module.P1 = object()

    adafruit_package = ModuleType("adafruit_ads1x15")
    adafruit_package.__path__ = []

    analog_module = ModuleType("adafruit_ads1x15.analog_in")
    analog_module.AnalogIn = Mock(
        return_value=SimpleNamespace(voltage=1.0)
    )

    module = load_hardware_module(
        monkeypatch,
        Path("app/hardware/raspberry_pi/ads1115_sensor_hardware.py"),
        {
            "board": board_module,
            "busio": busio_module,
            "adafruit_ads1x15": adafruit_package,
            "adafruit_ads1x15.ads1115": ads_module,
            "adafruit_ads1x15.analog_in": analog_module,
        },
    )

    hardware = module.ADS1115SensorHardware()
    hardware.close()

    try:
        hardware.read()
    except RuntimeError as error:
        assert "already closed" in str(error)
    else:
        raise AssertionError("Closed ADS1115 should reject reads")
