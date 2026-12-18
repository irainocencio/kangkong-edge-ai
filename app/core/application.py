
"""
Application module.

Coordinates the application's lifecycle and monitoring components.
"""

from threading import Lock

from app.utils.logger import logger


class Application:
    """Main application class."""

    def __init__(
        self,
        lifecycle,
        scheduler,
        monitoring_manager,
        monitoring_controller,
        dataset_collection_service=None,
    ):
        """Initialize the application and its core components."""

        self.lifecycle = lifecycle
        self.scheduler = scheduler
        self.monitoring_manager = monitoring_manager
        self.monitoring_controller = monitoring_controller
        self.dataset_collection_service = dataset_collection_service

        # Shared by monitoring, scheduling, and dataset capture.
        self._execution_lock = scheduler.execution_lock

        # Protect shutdown against concurrent calls.
        self._shutdown_lock = Lock()
        self._shutdown_complete = False

    def shutdown(self) -> None:
        """Safely stop workers and release shared hardware resources."""

        with self._shutdown_lock:
            if self._shutdown_complete:
                return

            logger.info("Beginning application shutdown...")

            try:
                self.monitoring_controller.shutdown()
            except Exception:
                logger.exception(
                    "Error while stopping the monitoring controller."
                )

            # Wait for monitoring or dataset capture to finish.
            with self._execution_lock:
                try:
                    self.monitoring_manager.camera.close()
                except Exception:
                    logger.exception(
                        "Error while closing camera hardware."
                    )

                try:
                    self.monitoring_manager.sensor.close()
                except Exception:
                    logger.exception(
                        "Error while closing sensor hardware."
                    )

            try:
                self.lifecycle.shutdown()
            except Exception:
                logger.exception(
                    "Error during lifecycle shutdown."
                )
            finally:
                self._shutdown_complete = True

            logger.info("Application shutdown complete.")

    def run(self, continuous: bool = False):
        """Execute the application."""

        self.lifecycle.startup()

        try:
            if continuous:
                self.scheduler.run_forever()
            else:
                self.scheduler.run()

        except KeyboardInterrupt:
            pass

        finally:
            self.shutdown()
