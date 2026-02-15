import dataclasses
import logging
from dataclasses import asdict, dataclass
from datetime import timedelta
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from . import HycubeApi
from .api import PlantInfo, SolarSystemState

_LOGGER = logging.getLogger(__name__)

@dataclass
class HycubeData:
    plant_info: PlantInfo
    realtime: SolarSystemState | None = None

class HycubeDataUpdateCoordinator(DataUpdateCoordinator[HycubeData]):
    plant_info: PlantInfo
    def __init__(self, hass, api):
        super().__init__(
            hass,
            _LOGGER,
            name="Hycube Data",
            update_interval=timedelta(seconds=30),
        )
        self.api: HycubeApi = api
        self.last_task_no_update = 0
        self.task = self.hass.async_create_background_task(
            self.api.listen_websocket_data(self._handle_websocket_data),
            "hycube_ws_listener"
        )

    async def _async_update_data(self) -> HycubeData:
        """Fetch data from API endpoint."""
        plant_info = await self.api.plant_info()
        if plant_info is None:
            raise UpdateFailed("API connection error")

        self.last_task_no_update += 1
        if self.last_task_no_update > 3:
            self.task.cancel()
            self.task = self.hass.async_create_background_task(
                self.api.listen_websocket_data(self._handle_websocket_data),
                "hycube_ws_listener"
            )

        return HycubeData(
            plant_info=plant_info,
            realtime=self.data.realtime if self.data else None
        )

    def _handle_websocket_data(self, state: SolarSystemState) -> None:
        if self.data:
            self.last_task_no_update = 0
            self.async_set_updated_data(
                dataclasses.replace(self.data, realtime=state)
            )
