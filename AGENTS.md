# Working on moonboard-ble (Python)

Commands are in `CONTRIBUTING.md`, under *Development*.

## The specification comes first

`spec/SPEC.md` defines the behaviour, and comments in the code cite its sections. `spec/`
is a submodule pinned to a release. If the specification is wrong or silent, change it in
the `moonboard-protocol` repository first, then move the submodule.

## Protecting the controller

A client that misbehaves leaves the controller unreachable until someone unplugs it, so
these properties of `_client.py` matter more than speed or brevity:

- **Frames are atomic.** One frame is written at a time, and a frame that has started is
  finished even if the caller is cancelled. `_lock` and `_finish` do this.
- **Every radio call has a time limit**, including disconnecting. A hung program gets
  killed, and that is what wedges the controller.
- **A failed write ends the connection.** The controller may be holding half a frame.
- **Every way out disconnects**: errors, cancellation, and an unsupported device.
- **The defaults of `Pacing` are measurements**, from section 7 of the specification.
  Change them only together with it.

## Real hardware

`examples/show_problem.py` and `examples/rising_line.py` connect to any wall in range and
change what it shows. Ask the person before running them, and stop them with SIGINT:
`kill`, `timeout` and closing the terminal can wedge the controller.
`examples/list_boards.py` only scans.

## Tests

- `Radio` in `tests/test_client.py` simulates bleak and the controller. Keep it as
  asynchronous as the real thing: when its writes did not yield to the event loop, the
  test for concurrent frames passed with the lock removed.
- After adding a safeguard, remove it and watch its test go red.

## The other library

`moonboard-ble-js` has the same names, errors and defaults, adapted to TypeScript. When you
change the public API here, say what the matching change there would be.
