"""
Camera service.

Responsible for capturing and orienting images.
"""

from datetime import datetime

import cv2

from app.config.settings import settings
from app.contracts.camera_contract import CameraServiceContract
from app.domain.captured_image import CapturedImage
from app.hardware.contracts.camera_hardware_contract import (
    CameraHardwareContract,
)
from app.utils.logger import logger


class CameraService(CameraServiceContract):
    """Handles image acquisition."""

    def __init__(
        self,
        hardware: CameraHardwareContract,
    ) -> None:
        self._hardware = hardware
        logger.info("Camera service initialized.")

    def capture(self) -> CapturedImage:
        """Capture, orient, and return image metadata."""

        logger.info("1. Capturing image...")

        timestamp = datetime.now()

        raw_images_directory = (
            settings.storage.raw_images_directory
        )
        raw_images_directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        filename = (
            f"image_{timestamp.strftime('%Y%m%d_%H%M%S_%f')}.jpg"
        )
        image_path = raw_images_directory / filename

        self._hardware.capture_image(image_path)

        image = cv2.imread(str(image_path))
        if image is None:
            raise ValueError(
                f"Unable to load captured image: {image_path}"
            )

        rotation = settings.camera.rotation

        rotations = {
            0: None,
            90: cv2.ROTATE_90_CLOCKWISE,
            180: cv2.ROTATE_180,
            270: cv2.ROTATE_90_COUNTERCLOCKWISE,
        }

        if rotation not in rotations:
            raise ValueError(
                f"Unsupported camera rotation: {rotation}. "
                "Use 0, 90, 180, or 270 degrees."
            )

        rotation_code = rotations[rotation]

        if rotation_code is not None:
            image = cv2.rotate(image, rotation_code)

            if not cv2.imwrite(str(image_path), image):
                raise OSError(
                    f"Unable to save rotated image: {image_path}"
                )

        height, width = image.shape[:2]

        logger.info(
            "Image capture completed: %s",
            image_path,
        )

        return CapturedImage(
            path=image_path,
            timestamp=timestamp,
            width=width,
            height=height,
        )

    def close(self) -> None:
        """Release the underlying camera hardware."""

        self._hardware.close()
        logger.info("Camera service closed.")