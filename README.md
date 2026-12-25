# hirsel.ai/h2

HTTP/2 (RFC 9113) and HPACK (RFC 7541) for Hirsel `std@1`: a sans-IO engine that reaches no
authority, and the `conn` drivers that run it over sockets.

- `h2`: error codes, roles, settings, `DataFrameBudget`, and the `Limits` / `Tuning` a connection is built from.
- `absprio`: RFC 9218 8-urgency (`0..7`) scheduler with non-incremental ascending-ID and incremental round-robin queues.
- `frame`: the stateless codec, the 9-byte header and an encoder for each frame type including RFC 9218 `PRIORITY_UPDATE` (`0x10`).
- `hpack`: `Fields`, the static table, a lazily allocated bounded dynamic table, one `Decoder` and one
  `Encoder` over `http_wire.field_coding`.
- `engine`: the connection state machine for either role. It handles the preface, header-block
  reassembly, stream states, flow control in both directions, settings, PING, two-phase graceful GOAWAY,
  RFC 9218 priority scheduling, work-coupled stream credit (`release_stream`), anti-DoS budgets, and
  message validation.
- `conn`: the client (`connect` over TLS, `connect_cleartext` with prior knowledge) and the
  server of one connection (`serve_connection`, `serve_connection_with_stop`, `serve_socket`).

A server for many connections on several cores is the package
[`hirsel.ai/h2_server`](server/README.md) in this repository. It needs `Cores` and `Stderr`;
this one does not.

## Which package to add

| You write | Add | Rights the program needs |
|---|---|---|
| a client | `h2` | `Net`, `Clock`, `Tasks` |
| a server that accepts its own connections | `h2` | the same, and `Secret` for TLS |
| a server on several cores | `h2_server`, and `h2` for `Options` and `Stream` | also `Cores` and `Stderr`, and `Secret` for TLS |

```sh
hirsel add github:hirsel-lang/h2 --allow Net,Clock,Tasks,Secret
# server on several cores
hirsel add github:hirsel-lang/h2/server --allow Net,Clock,Tasks,Secret,Cores,Stderr
```

[`examples/consumer`](examples/consumer/main.hirsel) uses `h2` alone, and
[`examples/interop`](examples/interop/main.hirsel) both packages.

```
pub fn serve_socket[S: shareable + send](tasks: Tasks, clock: Clock,
    take failures: Option[core.Client[HandlerFailure]], take socket: Socket,
    take server: Option[std.https.Server], take o: Options, take state: Arc[S],
    handler: Handler[S], take stop: Receiver[Until]) -> Result[(), Error] waits
pub fn serve_connection[S: shareable + send](tasks: Tasks, clock: Clock,
    take failures: Option[core.Client[HandlerFailure]], take r: ReadHalf,
    take w: WriteHalf, take o: Options, take state: S,
    handler: Handler[S]) -> Result[(), Error] waits
pub fn serve_connection_with_stop[S: shareable + send](tasks: Tasks, clock: Clock,
    take failures: Option[core.Client[HandlerFailure]], take r: ReadHalf,
    take w: WriteHalf, take o: Options, take state: S,
    handler: Handler[S], take stop: Receiver[Until]) -> Result[(), Error] waits
```

The handler is one of two:

```
pub fn raw[S: shareable + send](run: fn(S, take Stream) waits) -> Handler[S]
pub fn direct[S: shareable + send](answer: fn(S, hpack.Fields) -> Option[Reply], steps: u64,
    run: fn(S, take Stream) waits) -> Handler[S]
```

`raw` runs each request in its own task, where `run` can wait, stream and send trailers.
`direct` first offers each request without a body to `answer`, which cannot wait and returns the
whole response: `Reply(head, body)`. Such a request needs no task or channel. `answer`
returns `None` for a request it leaves to `run`, and requests with a body always go to `run`. See
[Replies without a task](#replies-without-a-task).

`serve_connection` takes an established transport. `serve_socket` takes an accepted socket and,
for TLS, a `std.https.Server`.

`failures` is an inbox the caller made, or `None` for no reports. Each handler that fails is
reported there as a `HandlerFailure`: the kind and site of its trap, what the peer was sent,
and for a byte budget the handler's limit, the bytes asked for and those left. It holds no
header value, body byte or other content from the peer, and not the failure's own text. The
connection never waits for the inbox. A report that finds it full, or its receiver gone, is
dropped, and the next one that arrives says in `dropped` how many were. Peer cancellations and
server shutdown do not count as failures. `h2_server.log_failures` writes such reports to
stderr.

`serve_pool`, `PoolLimits`, `PoolWork`, `PoolEvent`, `pool_socket` and `pool_drain` exist for
`h2_server`, which runs one pool in each of its units. Programs should call `h2_server.serve`.

`engine.new(role, limits, pool)` reserves the idle connection heap reported by
`engine.reservation(limits)`. A worker can share an `engine.StreamPool` and an `engine.Scratch`
across connections. Size the pool with `engine.pool_reservation` and the scratch with
`engine.scratch_reservation`. Use scratch sized for the largest header limits the worker serves.
Each pool slot funds wire state and its RFC 9218 scheduler node, or one outstanding handler.
The wire slot returns when the stream closes. The handler slot returns on `engine.release_stream`,
including after a reset. Pool exhaustion refuses peer streams with `REFUSED_STREAM` and local
opens with `StreamLimit`. Call `engine.discard_streams` when retiring a connection from its pool.

Pass the same scratch to `receive`, `open`, `send_headers` and `send_terminal_headers`. Read the
fields of a HEADERS event through `engine.scratch_fields` before the next receive. Complete
header blocks can decode directly from the input. The connection funds any partial block and
its dynamic HPACK tables. When the peer acknowledges a smaller table size, the decoder
evicts entries above the limit and releases the old backing immediately, even when the peer
omits an explicit HPACK dynamic table size update on its next header block.

`engine.set_quiet` empties and frees both HPACK tables of a connection while it has no
header work, and restores them when it has. The encoder follows at once. The decoder follows
when the peer acknowledges the SETTINGS frame that the change sends, so a caller that uses it
arms its SETTINGS timer whenever `engine.settings_unacked` is true.

The receive engine returns one event at a time and describes DATA as a range of the input.
Release consumed DATA with `engine.consumed`, then use `engine.write_credit` during a control
output turn to encode due WINDOW_UPDATE frames within the available output budget. HEADERS,
including final responses on already admitted streams, can be sent with zero DATA window.
Engine output is staged on the caller's buffer. The transport owner reports actual writes
using its transport's completion boundary.

Protocol floods and abuse end in `ENHANCE_YOUR_CALM` under caller-configurable `Tuning` budgets
(`pending_reset_max`, `local_error_reset_max`, `max_malformed_streams`,
`data_frame_budget`, `data_frame_overhead_threshold`, `empty_data_max`, `nuisance_max`,
`reaction_max`, `continuation_max`).
A PING is charged to `nuisance_max` only when no DATA of ours went out since the last one:
grpc-go's bandwidth estimator answers each round trip's DATA with a PING.
Small bodies are not a flood. Only a server charges small DATA to `data_frame_budget`; the frame
that ends a stream and the first since the server last sent on it are free, and the charge
returns as the application reads. A client relies on flow control for response bodies.
`empty_data_max` counts per one-second window, not per connection, and a stream's only empty
frame is free. Frames already on their way when we reset a stream are not charged to
`nuisance_max`.

Not included, by design: h2c upgrade, server push, the RFC 7540 priority tree, extended CONNECT,
padding on send, and integration with `std.http`'s router or `std.http_client`.

RFC 9218 priority values and field parsing live in `http_wire.priority`.

## Capability row

```
("h2", Published(package: "hirsel.ai/h2", major: 6, root: "sha256:…", locator: …,
    authority: [Net, Clock, Tasks, Secret])),
```

`h2`, `frame`, `hpack` and `engine` reach nothing. `conn.connect` and `connect_cleartext` reach `Net`, `Clock` and `Tasks`.
So do the server entries, and `conn.close` reaches `Tasks`. `conn.serve_socket` and
`conn.serve_pool` also use `Secret`, for TLS. A consumer
that never serves TLS still writes the row above, because a binding covers
every kind the package reaches. What the handler reaches through `state` is the caller's
own authority and is not part of this row.

## Connections (`conn`)

One connection is three tasks:

```
 Client / Stream handles ── commands ──┐
                                       ▼
 reader task ─── ReadHalf ───▶  connection task  ── what the ─────▶ writer task
 (waits for input)              (owns engine.Connection,  socket    (waits for room)
                                 the timers and every     did not
                                 stream)                  take
```

- The reader waits until the socket has input, then lends the connection task its
  `ReadHalf`. The connection task reads at most `read_chunk` bytes into the one read buffer
  its budget funds and calls `engine.receive` on them, so the parser lives with the state it
  checks. It returns the half once those bytes are consumed. A stream's DATA is copied once,
  into that stream's bounded channel.
- The connection task writes `out` to a cleartext socket itself. Only when the socket does
  not take all of it does the writer get the `WriteHalf` and the rest, and it reports
  `Written`. TLS output, and output on a supplied clock, always goes through the writer. When
  all of `out` is written, the connection task calls `engine.drained`.
- A server's replies to messages that have already arrived share a write. The connection task
  keeps `out` only while handlers are still ready to run and all of it is replies to streams
  that have more messages here, it is under 4 KiB, and the first reply in it is under 200 µs
  old. A task queued behind the ready handlers tells it when they have had their turn, so no
  timer is set. A stream whose handler did not answer in its turn, or took 200 µs, writes its
  next reply singly, then two, up to 32 while that repeats. A reply with no further message
  here is never kept, and clients never keep output back.
- `respond`, `write` and `finish` each wait for the connection task and can each cost a write
  to the transport. `finish_with(s, head, body, trailers)` hands over everything left of a
  message at once, so a response that fits the windows and `out_max` leaves in one write.
  Pass `hpack.empty_fields()` for a message without trailers.
- The inbox (`inbox_cap`) and each stream channel (`stream_cap`) are bounded. Input that
  is not yet consumed stops the reads, and TCP pushes back on the peer. A stream's receive
  window is returned only when its consumer takes the bytes with `next`, which copies them
  into the consumer's budget, so the connection never pays for more than its window. A server
  handler gets the last piece of a request as it came.
- Output waiting for the writer is bounded by `out_max`. Past it, the connection task writes
  no more DATA. Frames the engine makes in reply, such as PING and SETTINGS ACKs, count
  against `Limits.reaction_max` until the writer drains them. A peer that never reads
  therefore cannot grow memory: it ends in `GOAWAY(ENHANCE_YOUR_CALM)`, still inside the
  connection's budget. The GOAWAY debug text identifies the cause as `frame_flood`,
  `reaction_backlog`, or `continuation_flood`.
- `Connection` owns the engine `Task`; `Client` is the cloneable sender for `open`. `close`
  sends `GOAWAY(NO_ERROR)`, lets live streams finish until its deadline, closes the
  transport, and joins the task.

The connection task uses one clock for its timers. It ticks the engine every second while
the connection has streams or a counter to reset, so a quiet connection does not wake. It
reports `SETTINGS_TIMEOUT` if the peer has not acknowledged its SETTINGS within 10 seconds.

### Deadlines and cancellation

A client stream's deadline resets the stream with `CANCEL`. A server stream's deadline sends
the `Expiry` set with it:

- `Reset(code)` sends `RST_STREAM(code)`. `Reset(Cancel)` is the default.
- `Trailers(ExpiryHeaders(trailers_only, trailers))` ends the response with one HEADERS frame
  carrying END_STREAM: `trailers_only` (a full response head with `:status`) if no response
  head has gone out, `trailers` after one. If the client has not ended its request, the
  server then sends `RST_STREAM(NO_ERROR)` (RFC 9113 §8.1), as grpc-go does. If the response
  had already ended, only that reset is sent. Both field lists are checked when the deadline
  is set. If the final HEADERS can no longer be sent validly at expiry (an unfinished
  `content-length`, or a peer header-list limit lowered since), the stream is reset with
  `INTERNAL_ERROR`.

In every case the driver cancels and joins the handler at the deadline and drops the output
it had queued: a `respond`, `write` or `finish` still waiting gets `Timeout`, and no frame
for the stream follows the expiry response. Application output is encoded only when the
writer can take it, so queued output has not reached the wire.

The driver also cancels the server handler on `RST_STREAM`, fatal GOAWAY, transport loss, or
local abandonment of the stream. The handler observes cancellation at its next cancellation
point. The driver joins it to reclaim its allowance and discards further output for the
stream. A server handler that drops its stream after a complete response while the request
is still open resets it with `NO_ERROR`; before that, with `CANCEL`. A client keeps a
response already received when such a reset arrives: `next` returns the queued pieces first.
A peer's graceful `GOAWAY(NO_ERROR)` lets eligible streams finish. It ends locally initiated
streams above the peer's last-stream ID with `GoAway(last, code)`.

`open` takes a client deadline on the connection's clock. `Options.handler_timeout_ns`
gives each server stream a relative deadline starting when its request head arrives, with
`Options.handler_timeout_expiry` as its response. It defaults to `0`, which leaves the
server deadline unset. A handler can read the request head, compute an absolute monotonic
time, and call `conn.set_deadline(mut s, at_ns, expiry)`. The earliest deadline wins and
keeps its response; at an equal time the new response replaces the old one. A client stream
accepts only `Reset(Cancel)`. `conn.stream_deadline(s)` returns the effective `Until` for
calls on the stream or for the handler to pass to other waiting operations.

### Replies without a task

`direct` keeps the promises of `std.http`'s `router.direct`:

- `steps` limits the work of `answer`, not its time. Nothing interrupts it, and the other
  streams of its connection wait until it returns. Other connections go on.
- A reply made after the request's deadline is dropped, and the client gets
  `Options.handler_timeout_expiry`. After the deadline of a stop it gets nothing. The server ends
  only when `answer` has returned, so choose `steps` to end well within both.
- An `answer` that fails, runs out of steps or `handler_bytes`, or makes a reply that HTTP/2 does
  not allow ends its stream with `Options.on_handler_failure`. It is reported to `failures` like
  any failed handler, except for a reply that HTTP/2 does not allow. The request never goes on
  to `run`.

It differs in three ways. A connection has no routes, so `answer` picks its requests by
returning `None`, before it has any effect. A deadline and a failure send what `Options` says and not
503 and 500. A request with a body always goes to `run`.

Replies to requests that arrived together leave in one write, in RFC 9218 order. The connection never
waits to fill one. What the windows or `out_max` do not take stays with the connection, within the
stream's share of its budget, and other streams go on. Such a stream counts as a running handler
until its reply has left or the peer resets it.

### Handler failure

A handler that fails (FAIL-11, for example `core.fail` or a bounds fault)
ends its stream with `Options.on_handler_failure`, an `Expiry` sent exactly as a deadline's
is: the same code path, with the same trailers-only, trailers and `RST_STREAM(NO_ERROR)`
cases above. The default is `Reset(Cancel)`. The driver sends it when the handler task ends,
not at the next tick, and drops the output the handler had queued. The failure's own text
stays in the server: no part of it is sent to the peer. A handler that returns normally is
not a failure, and neither is one the driver cancelled. The connection and its other
streams carry on, and the failed handler's allowance returns to the connection's budget.

`next` frees its piece's place in the stream's queue for every kind of piece, so a request
whose HEADERS, DATA and trailers all arrived before the handler read anything is delivered
in full even with `stream_cap: 1`.

### Keepalive, deadline and failure policy

These settings follow SPEC-RULE-1128. Callers can override each default in `Options`.

| Setting | Default | Behavior |
| --- | --- | --- |
| `keepalive_ns` | `0` | Client keepalive is off. With a positive interval, the first PING is due one interval after a stream opens on an idle connection. A PING without a matching ACK by the next interval ends the connection with `Timeout`. When the last stream closes, the timer stops and the connection forgets any outstanding PING. |
| `min_peer_ping_ns` | `0` | Server interval enforcement is off. With a positive minimum, each peer PING that follows the previous one too soon adds a strike. The first peer PING starts the interval measurement. |
| `peer_ping_strikes` | `2` | The server tolerates two strikes and closes on the third with `GOAWAY(ENHANCE_YOUR_CALM, "too_many_pings")`. Sending response HEADERS or DATA clears the strikes. |
| `handler_timeout_ns` | `0` | Server streams have no initial deadline. A handler can still set one after reading the request head. |
| `handler_timeout_expiry` | `Reset(Cancel)` | The response to the configured deadline, and to a handler deadline that does not beat it. |
| `on_handler_failure` | `Reset(Cancel)` | The response when a handler fails. `Trailers` here is checked when the server starts, as a deadline's is when it is set. |

The engine ACKs inbound PINGs and reports `PeerPing`. Its existing frame and reaction
budgets also apply, regardless of the interval policy.

TLS offers only ALPN `h2`. If the peer does not select it, the result is `NoAlpn`, before any
preface byte. `h2_server.serve` with identities uses `std.https` to match the client's server name.
Exact names take precedence over wildcards, which match one leftmost label. The first
identity is the default. With no identities it serves cleartext with prior knowledge.

### Budgets

The server sets `SETTINGS_MAX_CONCURRENT_STREAMS` to the number of handlers that fit in
`Options.task_bytes` after paying for the engine, I/O tasks, and connection buffers.
Each stream also needs driver storage and a handler task with a `handler_bytes` allowance.
The server refuses excess streams with `REFUSED_STREAM` (RFC 9113 §5.1.2). If the budget
funds zero handlers, `h2_server.serve` and `serve_connection` fail the task before driving a
connection. The client disables push and advertises zero peer-initiated streams.

A client may fill the window of every stream it has open before a handler reads, so the server
counts that window against its budget when a request with a body arrives. `task_bytes` has room
for about 12 such streams with the default options, and for the rest each unit lends up to an
eighth of `unit_bytes`, or more while widened handlers leave it room, and takes the room back
once they have ended. The connection window covers every advertised stream (and
`connection_window`, if that is larger), so a handler that does not read holds up no other
stream. When the server has nothing to lend, that one request gets `REFUSED_STREAM`, which
tells the client that it can be sent again, and the connection goes on. `serve_connection` has
nothing to borrow from, so it advertises only the streams whose windows `task_bytes` holds;
give it more `task_bytes` for more of them.

By default `h2_server.serve` advertises 26 streams and `serve_connection` 12. That suits a server with
many connections. For one with few, busy connections, such as a proxy's or a backend's, set
`task_bytes` to 8 MiB: `h2_server.serve` then advertises 120 and `serve_connection` 56. Every connection
reserves that much from the start, so lower `connections_per_unit` to match.

`Options.max_concurrent_streams` defaults to `None`. Set `Some(n)` to advertise exactly
`n` streams. The server requires that all `n` handlers fit the same budget. Each unit
reserves `task_bytes + 4 * io_bytes` per connection. When calling `serve_connection`
directly, give the calling task at least `task_bytes` of its own allowance.

`handler_bytes` bounds what a handler holds, not the size of its reply. `write` copies the
body into the handler's allowance; when the whole copy does not fit, it sends the body in
smaller parts, each copied after the one before has left. Other streams can send
between the parts. Keep a large body in the shared state, or build and write it piece by
piece. If not even 1 KiB fits, `write` returns `NoRoom` with the bytes asked for and left.

A handler that needs more than `handler_bytes` for one request calls `widen(s, n)`, which adds
`n` bytes to its budget until it ends. Under `h2_server.serve` the unit lends this room.
Under `serve_socket` or `serve_connection` it is what the calling task has beyond
`task_bytes`. The handlers of one connection can hold 8 MiB of it at once, and all connections
of one unit together half of `unit_bytes`, so widened handlers alone never keep a new
connection out. Body bytes from `next` count against the handler's budget, and `next` widens it
by itself when they do not fit. If there is no room, `next` returns `Stream(id, EnhanceYourCalm)`;
those bytes are lost, and the handler can still answer.

When other handlers of the connection hold the room, `widen` waits its turn, until the stream's
deadline, and flow control holds the peer back meanwhile. As many can wait as the server
advertises streams, and requests that fit `handler_bytes` go on beside them. A handler that
already holds such room never waits, so ask for all of it at once. `widen` returns `NoRoom` at
once, and changes nothing, for more than a connection can ever hold and when other connections
hold the server's room.

Each unit lends at most five eighths of `unit_bytes`. Up to half can go to handlers.
The extra eighth is for windows. Leave the rest for the connections themselves.

A peer cannot keep room that others want by standing still or by trickling. While handlers wait
for room, or for 30 seconds after the server had none left for a request, a peer has to send or
read on each stream that keeps such room as many bytes as it keeps in half an hour:

| Room a stream keeps | Bytes a second |
|---|---|
| 64 KiB | 37 |
| 4 MiB | 2,330 |
| 8 MiB, the most of one connection | 4,660 |

So a phone that gets 8 KiB a second through, with round trips of half a second, keeps its
upload or download on a full server. Streams of a connection share its link, so bytes of the
others count for a stream too, up to three times its own and 1 MiB more. Once a peer is 20
seconds behind, which one that stands still is after 20 seconds:

- If it owes the request, `next` returns `NoRoom` to a widened handler, and its unused room goes
  to the next in line. If the handler still holds room 20 seconds later, the stream is reset.
- If it does not read the response, the stream is reset.
- If only the stream's window takes room the server lent, the stream is reset, but no more of
  them than the connection's own `task_bytes` cannot hold.

The reset is `ENHANCE_YOUR_CALM`. Time that a handler spends at work never counts against its
peer, and while nobody wants the room a stream can stay idle for as long as it likes.

A peer that sends just enough can therefore keep 8 MiB from others for half an hour, or for up
to two when other streams of its connection send most of the bytes, and for longer if its
handler reads on without end. A connection's own line comes before other connections. Bound
these with `handler_timeout_ns`: the deadline of a stream ends its handler and its waiting.

## Laws

`hirsel test . --all --frozen --package-store vendor --grant Tasks --grant Net --grant Clock --test-timeout 300` runs them all:

- RFC 7541 Appendix C.4 and C.6 request and response vectors.
- HPACK refusals and the bomb bound.
- Frame bytes written by hand.
- A twin of h2spec's 147 cases at `af83a65f`, run against the engine without a socket.
- Fragmentation invariance over that corpus.
- A `std.model` reference of the RFC 9113 §5.1 stream states. It includes the rule that
  frames on a stream we reset are ignored, not treated as a connection error.
- Client and server message completion across SETTINGS window changes.
- Shadow accounting of both flow-control directions.
- The closed-stream cancel race.
- Requests an HTTP/1.1 hop would read as another request line, host or body length, sent
  whole and cut at every byte.
- Flood counts, exact funding, send-side validation and GOAWAY.
- Single-connection drivers over `std.sim` sockets:
  - Every advertised stream can keep its handler allowance live at once. The next
    stream gets `REFUSED_STREAM`.
  - A missed SETTINGS ACK closes the connection with `SETTINGS_TIMEOUT` at exactly 10 s.
  - A peer that stops reading while a handler writes 8 MiB is calmed inside the
    connection's budget.
  - A shared body up to sixteen times `handler_bytes` arrives whole through the default
    options, and resumes each time the peer reopens its windows.
  - On the host's clock and real loopback TCP, an 8 MiB body that is one write arrives
    whole although the peer starts to read late.
  - A reply leaves while its handler sleeps on the next message and another stream is busy,
    and 16 MB of small replies reach a peer that reads late, slowly or never within a fixed
    budget and in order. Both run over cleartext and TLS on the host's clock.
  - A server-side cancel racing the client's in-flight DATA and trailers leaves the
    connection serving its next stream.
  - A handler that fails gets the configured `on_handler_failure` response at once, as
    trailers-only or trailers, without its failure text, and its slot serves the next
    stream. A full or closed report queue does not hold the connection up.
  - A reply made without a task waits for its window while other streams go on, and frees its
    slot when it is done or reset. One that fails, breaks HTTP/2 or misses its deadline ends as
    a failed or late handler does. None goes out after the deadline of a stop.

The `consumer` CI job packs the package, binds it from `examples/consumer`, runs it and checks
the authority card from `hirsel audit --json` with `hirsel-lang/testing` `tools/consumer`. Every state-model export must reach nothing, each
`conn` export must reach exactly the kinds listed above, and the verdict must equal the
binding row. The consumer serves through `serve_connection` with a state
value whose clock and `Tasks` the handler uses to answer.

`tools/interop` builds `examples/interop` and runs these checks:

- TLS certificate selection for single-label wildcards and ALPN selection or refusal.
- h2spec at `af83a65f` in strict mode (all 147 cases) against `h2_server.serve` over TLS and over
  cleartext, printed case by case.
- h2load over both transports, counting requests that succeeded with the whole body: 2000 on
  10 connections of 10 streams, 2000 on one connection of 32 streams, and 400 uploads of
  100,000 bytes. It measures no speed.
- The client against nghttpd, over cleartext and TLS.

It needs Python 3, `h2spec`, `nghttpd`, `h2load` and `openssl` (`H2SPEC` and `NGHTTP2_BIN` override the
paths). CI runs it after the package laws.
