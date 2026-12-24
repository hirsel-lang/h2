# hirsel.ai/h2_server

HTTP/2 server groups for Hirsel: [`hirsel.ai/h2`](../README.md) connections in bounded units on
several cores. It needs `Cores` and `Stderr` besides the rights of `h2`.

A program adds this package and [`h2`](../README.md#which-package-to-add), whose `Options` and
`Handler` its factory and handler use. A client needs only `h2`.

```
pub fn serve[X: cross, S: shareable + send](take listeners: List[Listener], clock: Clock,
    tasks: Tasks, err: Stderr, take identities: List[std.https.Identity], limits: ServerLimits,
    take control: Control, take seeds: List[X],
    make: fn(take X, u64) -> Option[(h2.conn.Options, S)] waits,
    handler: h2.conn.Handler[S]) -> Result[(), h2.conn.Error] waits
```

Give `serve` one seed per unit. The plain function `make` receives the seed and its zero-based index
and returns the connection options and state for that unit. Handlers within the unit view the same
state. `h2.conn.raw` and `h2.conn.direct` make a handler. Each listener has one acceptor. Each
socket stays whole until the unit starts the socket driver. For custom ingress use
`h2.conn.serve_socket` with a local TLS server or `h2.conn.serve_connection` on an established
transport.

`serve` writes failed handlers to `err`, at most one line per failure kind per second across
the group. Each line names the failure status, trap kind and site. A byte-budget failure
includes the handler limit, requested bytes and available bytes. Request data, header values
and failure messages are not in it. No connection waits for stderr: when reports come faster
than they are written, the rest are dropped, and a later line says `dropped=N` for its
connection. `log_failures` does the same for a program that calls `h2.conn.serve_connection` or
`h2.conn.serve_socket` itself: pass the inbox it returns as `failures` and keep the task.

Set positive `ServerLimits` for `units`, `unit_bytes`, `connections_per_unit`,
`queue_per_unit`, `startup_ns` and `drain_ns`. Queued sockets count toward both
connection and queue limits. The supervisor skips full members and closes a socket
if none has capacity. `Control.cores` can hold an owned split of a Cores grant to
reserve one core for each unit. `None` lets the scheduler place them without a reservation.
A program that calls `serve` declares a `Cores` entry parameter even with `None`.
Use `--grant Cores=0` for unreserved placement or grant at least one core per dedicated unit.

Use capacity-one channels for `Control.ready` and `Control.stop`. The supervisor
sends one ready value after every unit has built its TLS server and state. A factory
returning `None` rolls back the group. Each start uses one certificate snapshot.
To replace certificates, start a new group on its listeners and wait for readiness
before draining the old one. Send an absolute `Until` on stop to close admission and
start two-phase GOAWAY. The earlier of that deadline and `drain_ns` from shutdown
bounds the wait for live connections. Lost workers trigger the same bounded drain.
The supervisor cancels remaining work and joins the group before returning.

The options, budgets, deadlines and handler failures are those of
[`h2.conn`](../README.md#connections-conn).

## Capability row

```
("h2_server", Published(package: "hirsel.ai/h2_server", major: 2, root: "sha256:…", locator: …,
    authority: [Net, Clock, Tasks, Secret, Cores, Stderr])),
```

## Laws

`hirsel test server --all --frozen --package-store vendor --grant Tasks --grant Cores=2 --grant Net --grant Clock`
runs them. Groups accept real TCP connections on ephemeral loopback ports, and a virtual clock
keeps the loan, stream and drain deadlines independent of wall time.
