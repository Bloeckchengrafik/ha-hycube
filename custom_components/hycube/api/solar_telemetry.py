from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class WallboxMetrics:
    id: int
    power: float
    total_kwh: float
    today_kwh: float
    month_kwh: float
    is_charging: bool
    state: int
    connection_status: int


@dataclass(frozen=True)
class SolarString:
    id: int
    voltage: float
    current: float
    power: int


@dataclass(frozen=True)
class SolarSystemState:
    serial: str
    timestamp: datetime
    battery_soc: int
    battery_power: float
    grid_power: float
    home_consumption: float
    solar_total_power: int
    eps_voltage: float

    solar_strings: list[SolarString]
    wallboxes: list[WallboxMetrics]


def parse_telemetry(data: dict) -> SolarSystemState:
    wallboxes = []
    for i in range(1, 4):
        prefix = f"wallbox{i}_"
        if f"{prefix}total_kWh" in data:
            wallboxes.append(WallboxMetrics(
                id=i,
                power=float(data.get(f"{prefix}power", 0)),
                total_kwh=float(data.get(f"{prefix}total_kWh", 0)),
                today_kwh=float(data.get(f"{prefix}today_kWh", 0)),
                month_kwh=float(data.get(f"{prefix}month_kWh", 0)),
                is_charging=data.get(f"{prefix}state", 0) > 0,
                state=data.get(f"{prefix}state", 0),
                connection_status=data.get(f"{prefix}connection", 0)
            ))

    solar_strings = []
    for i in range(1, 5):
        prefix = f"solar{i}_"
        if f"{prefix}v" in data:
            solar_strings.append(SolarString(
                id=i,
                voltage=float(data.get(f"{prefix}v", 0)),
                current=float(data.get(f"{prefix}I", 0)),
                power=int(data.get(f"{prefix}p", 0))
            ))

    return SolarSystemState(
        serial=data.get("SERIAL", "UNKNOWN"),
        timestamp=datetime.fromisoformat(data.get("Date2", "2000-01-01T00:00:00")),
        battery_soc=data.get("BatteryCapacity", 0),
        battery_power=data.get("BatteryPower", 0.0),
        grid_power=data.get("GridPower", 0.0),
        home_consumption=data.get("HomePower", 0.0),
        solar_total_power=data.get("solarPower", 0),
        eps_voltage=data.get("EPS_voltage", 0.0),
        solar_strings=solar_strings,
        wallboxes=wallboxes
    )