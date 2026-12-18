
"""
Bootstrap module.

Responsible for constructing and wiring the application's
core components before execution.
"""

from threading import Lock

from app.config.settings import ApplicationSettings, settings

from app.core.application import Application
from app.core.lifecycle import Lifecycle
from app.core.monitoring_controller import MonitoringController
from app.core.monitoring_manager import MonitoringManager
from app.core.scheduler import Scheduler

from app.hardware.contracts.hardware_provider_contract import (
    HardwareProviderContract,
)
from app.hardware.hardware_provider import HardwareProvider

from app.services.alert_service import AlertService
from app.services.camera_service import CameraService
from app.services.dashboard_service import DashboardService
from app.services.dataset_collection_service import DatasetCollectionService
from app.services.decision_service import DecisionService
from app.services.inference_service import InferenceService
from app.services.preprocessing_service import PreprocessingService
from app.services.sensor_service import SensorService
from app.services.storage_service import StorageService
from app.services.validation_service import ValidationService


class Bootstrap:
    """Builds and wires the application's dependencies."""

    def __init__(self) -> None:
        """Initialize the bootstrap process."""
        self._settings: ApplicationSettings = settings

    # ==================================================
    # Infrastructure
    # ==================================================

    def _build_lifecycle(self) -> Lifecycle:
        """Create the application lifecycle manager."""
        return Lifecycle()

    def _build_execution_lock(self) -> Lock:
        """Create the lock shared by camera operations."""
        return Lock()

    # ==================================================
    # Hardware
    # ==================================================

    def _build_hardware_provider(
        self,
    ) -> HardwareProviderContract:
        """Create the hardware provider."""
        return HardwareProvider()

    # ==================================================
    # Services
    # ==================================================

    def _build_camera_service(
        self,
        hardware_provider: HardwareProviderContract,
    ) -> CameraService:
        """Create the camera service."""
        return CameraService(hardware=hardware_provider.camera())

    def _build_dataset_collection_service(
        self,
        camera_service: CameraService,
        execution_lock: Lock,
    ) -> DatasetCollectionService:
        """Create the independent dataset collection service."""
        return DatasetCollectionService(
            camera=camera_service,
            execution_lock=execution_lock,
        )

    def _build_sensor_service(
        self,
        hardware_provider: HardwareProviderContract,
    ) -> SensorService:
        """Create the sensor service."""
        return SensorService(hardware=hardware_provider.sensor())

    def _build_validation_service(self) -> ValidationService:
        return ValidationService()

    def _build_preprocessing_service(self) -> PreprocessingService:
        return PreprocessingService()

    def _build_inference_service(self) -> InferenceService:
        return InferenceService()

    def _build_decision_service(self) -> DecisionService:
        return DecisionService()

    def _build_storage_service(self) -> StorageService:
        return StorageService()

    def _build_dashboard_service(self) -> DashboardService:
        return DashboardService()

    def _build_alert_service(self) -> AlertService:
        return AlertService()

    # ==================================================
    # Core Components
    # ==================================================

    def _build_monitoring_manager(
        self,
        camera_service: CameraService,
        sensor_service: SensorService,
        validation_service: ValidationService,
        preprocessing_service: PreprocessingService,
        inference_service: InferenceService,
        decision_service: DecisionService,
        storage_service: StorageService,
        dashboard_service: DashboardService,
        alert_service: AlertService,
    ) -> MonitoringManager:
        """Create the monitoring manager."""
        return MonitoringManager(
            camera_service=camera_service,
            sensor_service=sensor_service,
            validation_service=validation_service,
            preprocessing_service=preprocessing_service,
            inference_service=inference_service,
            decision_service=decision_service,
            storage_service=storage_service,
            dashboard_service=dashboard_service,
            alert_service=alert_service,
        )

    def _build_scheduler(
        self,
        monitoring_manager: MonitoringManager,
        execution_lock: Lock,
    ) -> Scheduler:
        """Create the scheduler."""
        return Scheduler(
            monitoring_manager=monitoring_manager,
            execution_lock=execution_lock,
        )

    def _build_monitoring_controller(
        self,
        monitoring_manager: MonitoringManager,
        execution_lock: Lock,
    ) -> MonitoringController:
        """Create the manual monitoring controller."""
        return MonitoringController(
            monitoring_manager=monitoring_manager,
            execution_lock=execution_lock,
        )

    def _build_application(
        self,
        lifecycle: Lifecycle,
        scheduler: Scheduler,
        monitoring_manager: MonitoringManager,
        monitoring_controller: MonitoringController,
        dataset_collection_service: DatasetCollectionService,
    ) -> Application:
        """Create the application."""
        return Application(
            lifecycle=lifecycle,
            scheduler=scheduler,
            monitoring_manager=monitoring_manager,
            monitoring_controller=monitoring_controller,
            dataset_collection_service=dataset_collection_service,
        )

    # ==================================================
    # Composition Root
    # ==================================================

    def build(self) -> Application:
        """Build and wire all application components."""

        lifecycle = self._build_lifecycle()
        execution_lock = self._build_execution_lock()

        hardware_provider = self._build_hardware_provider()

        camera_service = self._build_camera_service(hardware_provider)
        dataset_collection_service = self._build_dataset_collection_service(
            camera_service=camera_service,
            execution_lock=execution_lock,
        )

        sensor_service = self._build_sensor_service(hardware_provider)
        validation_service = self._build_validation_service()
        preprocessing_service = self._build_preprocessing_service()
        inference_service = self._build_inference_service()
        decision_service = self._build_decision_service()
        storage_service = self._build_storage_service()
        dashboard_service = self._build_dashboard_service()
        alert_service = self._build_alert_service()

        monitoring_manager = self._build_monitoring_manager(
            camera_service=camera_service,
            sensor_service=sensor_service,
            validation_service=validation_service,
            preprocessing_service=preprocessing_service,
            inference_service=inference_service,
            decision_service=decision_service,
            storage_service=storage_service,
            dashboard_service=dashboard_service,
            alert_service=alert_service,
        )

        scheduler = self._build_scheduler(
            monitoring_manager=monitoring_manager,
            execution_lock=execution_lock,
        )

        monitoring_controller = self._build_monitoring_controller(
            monitoring_manager=monitoring_manager,
            execution_lock=execution_lock,
        )

        return self._build_application(
            lifecycle=lifecycle,
            scheduler=scheduler,
            monitoring_manager=monitoring_manager,
            monitoring_controller=monitoring_controller,
            dataset_collection_service=dataset_collection_service,
        )
