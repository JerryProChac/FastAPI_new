from app.events.bus import dispatch, on


def test_on_registers_a_handler_and_dispatch_invokes_it() -> None:
    received = []

    @on("test.custom.event.for.bus.unit.test")
    def _handler(crm, payload) -> None:
        received.append((crm, payload))

    sentinel_crm = object()
    dispatch("test.custom.event.for.bus.unit.test", {"key": "value"}, sentinel_crm)

    assert received == [(sentinel_crm, {"key": "value"})]


def test_dispatch_on_an_unregistered_event_type_is_a_no_op() -> None:
    dispatch("test.custom.event.nobody.listens.to", {}, object())
