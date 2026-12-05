"""Shared model-operation exclusion for a future single CT630 ingress."""

from contextlib import contextmanager

from reservation import Busy, locked, read_state, write_state


@contextmanager
def admitted_consumer(directory, request_id):
    """Hold until upstream termination is confirmed by the consumer adapter.

    Return normally only after draining or proving upstream termination.
    Exceptions retain the ownership record for operator reconciliation.
    """
    with locked(directory / "request.lock"):
        consumer = directory / "consumer.json"
        if read_state(directory / "request.json") is not None or read_state(consumer) is not None:
            raise Busy
        write_state(consumer, {"request_id": request_id})
        yield
        write_state(consumer, None)
