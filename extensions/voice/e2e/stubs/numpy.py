"""A stand-in for numpy, for the e2e: it keeps how many bytes of samples the worker was given (`STUB_LOG`), so that the test sees that the
browser's recording arrived."""

import os

float32 = "float32"


class Array:
    def astype(self, kind):
        return self

    def __truediv__(self, other):
        return self


def frombuffer(data, dtype):
    with open(os.environ["STUB_LOG"], "a") as log:
        log.write(f"{len(data)}\n")
    return Array()
