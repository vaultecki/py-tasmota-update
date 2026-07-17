from __future__ import annotations

import json
from pathlib import Path

import pytest

from tasmota_update import crypto_store
from tasmota_update.models import DefaultConfig, DeviceCredentials, StoreData


def _sample_store() -> StoreData:
    return StoreData(
        devices={
            "192.168.1.50": DeviceCredentials(username="admin", password="secret"),
            "192.168.1.51": DeviceCredentials(),
        },
        default_config=DefaultConfig(mqtt_host="mqtt.local", mqtt_port="1883"),
    )


def test_round_trip(store_path: Path) -> None:
    data = _sample_store()
    crypto_store.save_store(data, "correct horse", path=store_path)

    loaded = crypto_store.load_store("correct horse", path=store_path)

    assert loaded.devices.keys() == data.devices.keys()
    assert loaded.devices["192.168.1.50"].username == "admin"
    assert loaded.devices["192.168.1.50"].password == "secret"
    assert loaded.default_config.mqtt_host == "mqtt.local"


def test_wrong_password_raises(store_path: Path) -> None:
    crypto_store.save_store(_sample_store(), "correct horse", path=store_path)

    with pytest.raises(crypto_store.StoreError):
        crypto_store.load_store("wrong password", path=store_path)


def test_missing_file_raises(store_path: Path) -> None:
    with pytest.raises(crypto_store.StoreError):
        crypto_store.load_store("whatever", path=store_path)


def test_corrupted_file_raises(store_path: Path) -> None:
    crypto_store.save_store(_sample_store(), "correct horse", path=store_path)

    envelope = json.loads(store_path.read_text(encoding="utf-8"))
    envelope["encrypted"] = envelope["encrypted"][:-4] + "abcd"
    store_path.write_text(json.dumps(envelope), encoding="utf-8")

    with pytest.raises(crypto_store.StoreError):
        crypto_store.load_store("correct horse", path=store_path)


def test_malformed_envelope_raises(store_path: Path) -> None:
    store_path.write_text(json.dumps({"not": "an envelope"}), encoding="utf-8")

    with pytest.raises(crypto_store.StoreError):
        crypto_store.load_store("correct horse", path=store_path)


def test_create_empty_store() -> None:
    data = crypto_store.create_empty_store()

    assert data.devices == {}
    assert data.default_config.mqtt_host == ""
