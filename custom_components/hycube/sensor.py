import json
import logging
from dataclasses import dataclass
from typing import Any, Callable

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfPower,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers.typing import StateType

from .coordinator import HycubeDataUpdateCoordinator
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, kw_only=True)
class HycubeSensorEntityDescription(SensorEntityDescription):
    """Describes Hycube sensor entity."""
    value_fn: Callable[[Any], StateType]


SYSTEM_SENSORS: tuple[HycubeSensorEntityDescription, ...] = (
    HycubeSensorEntityDescription(
        key="solar_total_power",
        name="Solar Production",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda data: data.realtime.solar_total_power if data.realtime else None,
    ),
    HycubeSensorEntityDescription(
        key="grid_power",
        name="Grid Power",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda data: data.realtime.grid_power if data.realtime else None,
    ),
    HycubeSensorEntityDescription(
        key="battery_soc",
        name="Battery SOC",
        native_unit_of_measurement=PERCENTAGE,
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda data: data.realtime.battery_soc if data.realtime else None,
    ),
    HycubeSensorEntityDescription(
        key="battery_power",
        name="Battery Power",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda data: data.realtime.battery_power if data.realtime else None,
    ),
    HycubeSensorEntityDescription(
        key="home_consumption",
        name="Home Consumption",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda data: data.realtime.home_consumption if data.realtime else None,
    ),
    HycubeSensorEntityDescription(
        key="eps_voltage",
        name="EPS Voltage",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda data: data.realtime.eps_voltage if data.realtime else None,
    ),
)


async def async_setup_entry(
        hass: HomeAssistant,
        entry: ConfigEntry,
        async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Hycube sensors."""
    coordinator: HycubeDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]

    entities: list[SensorEntity] = [
        HycubeStatusSensor(coordinator),
        HycubeVersionSensor(coordinator, "CubeConnect_Version", "Bridge Version"),
        HycubeVersionSensor(coordinator, "HyWeb_Version", "Web Version"),
    ]

    entities.extend(
        HycubeRealtimeSensor(coordinator, description)
        for description in SYSTEM_SENSORS
    )

    for wallbox in range(1, 4):
        entities.append(HycubeWallboxSensor(coordinator, wallbox))
    for string in range(1, 5):
        entities.append(HycubeSolarStringSensor(coordinator, string))

    async_add_entities(entities, update_before_add=True)


class HycubeBaseSensor(CoordinatorEntity, SensorEntity):
    """Common base for Hycube sensors."""
    coordinator: HycubeDataUpdateCoordinator

    def __init__(self, coordinator: HycubeDataUpdateCoordinator):
        super().__init__(coordinator)
        self._attr_device_info: DeviceInfo = {
            "identifiers": {(DOMAIN, str(coordinator.api.plant))},
            "name": "Hycube System",
            "manufacturer": "Hycube",
        }


class HycubeRealtimeSensor(HycubeBaseSensor):
    """Generic sensor using the lambda value_fn."""
    entity_description: HycubeSensorEntityDescription

    def __init__(self, coordinator, description):
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.api.plant}_{description.key}"

    @property
    def native_value(self):
        return self.entity_description.value_fn(self.coordinator.data)


class HycubeStatusSensor(HycubeBaseSensor):
    """Legacy-based sensor for online status."""
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["online", "offline"]

    def __init__(self, coordinator):
        super().__init__(coordinator)
        self._attr_name = "Hycube Status"
        self._attr_unique_id = f"{coordinator.api.plant}_status"

    @property
    def native_value(self):
        status = self.coordinator.data.plant_info["plantInformation"].get("online")
        return "online" if status == 1 else "offline"


class HycubeVersionSensor(HycubeBaseSensor):
    """Legacy-based sensor for software versions."""
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, info_key, label):
        super().__init__(coordinator)
        self._info_key = info_key
        self._attr_name = f"Hycube {label}"
        self._attr_unique_id = f"{coordinator.api.plant}_{info_key}"

    @property
    def native_value(self):
        raw_info = self.coordinator.data.plant_info["plantInformation"].get("software_infos")
        if not raw_info: return None
        return json.loads(raw_info).get(self._info_key)


class HycubeWallboxSensor(HycubeBaseSensor):
    """Sensor for Wallbox Energy."""
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR

    def __init__(self, coordinator, wallbox_id):
        super().__init__(coordinator)
        self.wallbox_id = wallbox_id
        self._attr_name = f"Wallbox {wallbox_id} Total Energy"
        self._attr_unique_id = f"{coordinator.api.plant}_wallbox_{wallbox_id}_energy"

    @property
    def native_value(self):
        if rt := self.coordinator.data.realtime:
            wb = next((w for w in rt.wallboxes if w.id == self.wallbox_id), None)
            return wb.total_kwh if wb else None
        return None


class HycubeSolarStringSensor(HycubeBaseSensor):
    """Diagnostic sensor for Solar Strings."""
    _attr_native_unit_of_measurement = UnitOfPower.WATT
    _attr_device_class = SensorDeviceClass.POWER
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator, string_id):
        super().__init__(coordinator)
        self.string_id = string_id
        self._attr_name = f"Solar String {string_id} Power"
        self._attr_unique_id = f"{coordinator.api.plant}_string_{string_id}_power"

    @property
    def native_value(self):
        if rt := self.coordinator.data.realtime:
            ss = next((s for s in rt.solar_strings if s.id == self.string_id), None)
            return ss.power if ss else None
        return None
