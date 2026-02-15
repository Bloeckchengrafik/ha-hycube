import asyncio
import logging
from typing import final, TypedDict, Callable

import aiohttp
from aiohttp import ClientWebSocketResponse

from .solar_telemetry import parse_telemetry, SolarSystemState

_LOGGER = logging.getLogger(__name__)

API_BASE = "https://myhycube.com/api"
WS_URL = "wss://hycube.com:8080/webApp"

class HycubeAuthenticationException(Exception):
    pass

class PlantInfoInner(TypedDict):
    plant_id: int
    online: int
    lastActivity: str
    software_infos: str
    latitude: str
    longitude: str
    ext_src: int
    name: str
    path: str

class PlantInfo(TypedDict):
    plantInformation: PlantInfoInner

@final
class HycubeApi:
    def __init__(self, token: str, plant: int) -> None:
        self.session = aiohttp.ClientSession(headers={"Authorization": f"Bearer {token}"})
        self.plant = plant
        self.token = token

    @staticmethod
    async def login(user: str, password: str, plant_id: int) -> "HycubeApi":
        async with aiohttp.ClientSession() as session:
            async with session.post(f"{API_BASE}/login", data={
                "username": user,
                "password": password
            }) as response:
                result: dict = await response.json()

        if token := result.get("access_token"):
            return HycubeApi(token, plant_id)

        raise HycubeAuthenticationException()

    async def __aenter__(self) -> "HycubeApi":
        await self.session.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.session.__aexit__(exc_type, exc_val, exc_tb)

    async def plant_info(self) -> PlantInfo | None:
        # noinspection PyBroadException
        try:
            async with self.session.get(f"{API_BASE}/plantInformation?plantID={self.plant}") as response:
                data: PlantInfo = await response.json()
            return data
        except:
            return None

    async def _handle_ws(self, ws: ClientWebSocketResponse, callback: Callable[[SolarSystemState], None]):
        await ws.send_json({"cmd": "auth", "seq": 0, "data": {"access_token": f"Bearer {self.token}"}})
        resp = await anext(ws)
        if resp.type in (aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
                return

        await ws.send_json({"cmd": "setTarget", "seq": 1, "data": [], "target": self.plant})

        async for msg in ws:
            if msg.type == aiohttp.WSMsgType.TEXT:
                data = msg.json()
                if "cmd" in data and data["cmd"] == "datarow":
                    callback(parse_telemetry(data["data"]))
            elif msg.type in (aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
                return

    async def listen_websocket_data(self, callback: Callable[[SolarSystemState], None]) -> None:
        """Listen for real-time updates via WebSocket."""
        while True:
            try:
                async with self.session.ws_connect(WS_URL) as ws:
                    await self._handle_ws(ws, callback)
            except Exception as e:
                _LOGGER.error("WebSocket connection failed: %s. Retrying...", e)
                await asyncio.sleep(10)