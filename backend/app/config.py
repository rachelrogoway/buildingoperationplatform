from __future__ import annotations

import os
from functools import lru_cache
from typing import List, Optional

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ShellyDevice(BaseSettings):
    name: str
    url: str
    username: Optional[str] = None
    password: Optional[str] = None
    location: str = "Unknown"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/building_ai_demo"
    redis_url: str = "redis://localhost:6379/0"
    openai_api_key: Optional[str] = None

    # Shelly — up to 10 devices via env vars
    shelly_device_1_name: Optional[str] = None
    shelly_device_1_url: Optional[str] = None
    shelly_device_1_username: Optional[str] = None
    shelly_device_1_password: Optional[str] = None
    shelly_device_1_location: str = "Unknown"

    shelly_device_2_name: Optional[str] = None
    shelly_device_2_url: Optional[str] = None
    shelly_device_2_username: Optional[str] = None
    shelly_device_2_password: Optional[str] = None
    shelly_device_2_location: str = "Unknown"

    shelly_device_3_name: Optional[str] = None
    shelly_device_3_url: Optional[str] = None
    shelly_device_3_username: Optional[str] = None
    shelly_device_3_password: Optional[str] = None
    shelly_device_3_location: str = "Unknown"

    # Shelly Cloud (used when SHELLY_CLOUD_SERVER is set)
    shelly_cloud_server: Optional[str] = None   # e.g. shelly-13-eu.shelly.cloud
    shelly_cloud_auth_key: Optional[str] = None

    # YoLink (disabled when client_id/secret are blank)
    yolink_server_url: str = "https://api.yosmart.com"
    yolink_client_id: Optional[str] = None
    yolink_client_secret: Optional[str] = None
    yolink_mqtt_url: str = "mqtt://api.yosmart.com:8003"

    # CoolAutomation / CoolRemote
    coolautomation_mode: str = "cloud"   # "local" or "cloud"
    coolautomation_base_url: Optional[str] = None   # CoolRemote API base (auto-detected if blank)
    coolautomation_username: Optional[str] = None
    coolautomation_password: Optional[str] = None

    # Email — production SMTP
    building_manager_email: str = "manager@example.com"
    smtp_host: Optional[str] = None
    smtp_port: int = 587
    smtp_username: Optional[str] = None
    smtp_password: Optional[str] = None
    smtp_from: str = "platform@example.com"

    # Platform
    log_level: str = "INFO"
    environment: str = "development"
    cors_origins: str = "http://localhost:3000"

    @property
    def shelly_devices(self) -> List[ShellyDevice]:
        devices = []
        for i in range(1, 11):
            url = getattr(self, f"shelly_device_{i}_url", None)
            name = getattr(self, f"shelly_device_{i}_name", None)
            if url and name:
                devices.append(ShellyDevice(
                    name=name,
                    url=url,
                    username=getattr(self, f"shelly_device_{i}_username", None),
                    password=getattr(self, f"shelly_device_{i}_password", None),
                    location=getattr(self, f"shelly_device_{i}_location", "Unknown"),
                ))
        return devices

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",")]


@lru_cache
def get_settings() -> Settings:
    return Settings()
