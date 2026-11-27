from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from ai.backend.manager.api.gql_legacy.storage import StorageVolume
from ai.backend.manager.errors.storage import UnexpectedStorageProxyResponseError

_METRIC = {
    "iops_read": 1,
    "iops_write": 2,
    "io_bytes_read": 3,
    "io_bytes_write": 4,
    "io_usec_read": 5.0,
    "io_usec_write": 6.0,
}


class TestResolvePerformanceMetric:
    @pytest.fixture
    def manager_client(self) -> MagicMock:
        client = MagicMock()
        client.get_volume_performance_metric = AsyncMock(return_value={"metric": _METRIC})
        return client

    @pytest.fixture
    def info(self, manager_client: MagicMock) -> MagicMock:
        info = MagicMock()
        info.context.storage_manager.get_proxy_and_volume.return_value = ("local", "volume1")
        info.context.storage_manager.get_manager_facing_client.return_value = manager_client
        return info

    def _volume(self, capabilities: list[str]) -> Any:
        return StorageVolume.from_info(
            "local",
            {
                "name": "volume1",
                "backend": "vfs",
                "path": "/vfroot/volume1",
                "fsprefix": ".",
                "capabilities": capabilities,
            },
        )

    async def test_volume_without_metric_capability_is_not_queried(
        self, info: MagicMock, manager_client: MagicMock
    ) -> None:
        # The storage proxy answers 400 for such a backend, which failed the whole query.
        volume = self._volume(["vfolder"])
        assert await volume.resolve_performance_metric(info) == {}
        manager_client.get_volume_performance_metric.assert_not_awaited()

    async def test_volume_with_metric_capability_returns_the_metric(
        self, info: MagicMock, manager_client: MagicMock
    ) -> None:
        volume = self._volume(["vfolder", "metric"])
        assert await volume.resolve_performance_metric(info) == _METRIC
        manager_client.get_volume_performance_metric.assert_awaited_once_with("volume1")

    async def test_storage_proxy_error_does_not_fail_the_query(
        self, info: MagicMock, manager_client: MagicMock
    ) -> None:
        manager_client.get_volume_performance_metric.side_effect = (
            UnexpectedStorageProxyResponseError(
                extra_msg="Unexpected error 400 from storage proxy",
            )
        )
        volume = self._volume(["vfolder", "metric"])
        assert await volume.resolve_performance_metric(info) == {}
