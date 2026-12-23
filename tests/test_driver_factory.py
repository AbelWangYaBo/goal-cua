from goalcua.drivers import create_driver
from goalcua.drivers.mock import MockDriver


def test_driver_factory_mock():
    assert isinstance(create_driver("mock"), MockDriver)


def test_driver_factory_rejects_unsupported_platform():
    import pytest

    with pytest.raises(ValueError):
        create_driver("linux")
