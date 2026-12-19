"""Stand-ins for running the same integer kernels under desktop Python."""
from types import SimpleNamespace

micropython = SimpleNamespace(viper=lambda function: function)


def ptr8(buf):
    return memoryview(buf).cast("B")


def ptr32(buf):
    return memoryview(buf).cast("i")
