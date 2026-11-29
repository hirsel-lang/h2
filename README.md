# hirsel.ai/h2

HTTP/2 (RFC 9113) and HPACK (RFC 7541) for Hirsel `std@1`, as a sans-IO engine with no
authority: every module audits `pure`.

- `h2`: error codes, roles, settings, and the `Limits` a connection is built from.
- `frame`: the stateless codec, the 9-byte header and an encoder for each of the ten frame types.
- `hpack`: `Fields`, the static table, a bounded dynamic table, one `Decoder` and one
  `Encoder` over `std.field_coding`.
- `engine`: the connection state machine for either role. It handles the preface, header-block
  reassembly, stream states, flow control in both directions, settings, PING, GOAWAY and
  message validation.

`engine.new(role, limits)` reserves every byte the connection will ever hold. After that, no
input from the peer can make the engine allocate. Floods end in `ENHANCE_YOUR_CALM` after
counts taken from `Limits`. The engine has one function per input (`receive`, `open`,
`send_headers`, `send_data`, `consumed`, `reset`, `ping`, `goaway`, `drained`, `tick`).
Each one appends wire bytes to a caller-owned `out`. `receive` returns one `Event`, and DATA
comes back as a range of the caller's input, never copied.

Not included, by design: h2c upgrade, server push, the priority tree, extended CONNECT and
padding on send. Sockets, TLS and tasks belong to the driver, not this package.

## Laws

`hirsel test . --locked --test-timeout 300` runs them all:

- RFC 7541 Appendix C, transcribed.
- HPACK refusals and the bomb bound.
- Frame bytes written by hand.
- A twin of h2spec's 147 cases at `af83a65f`, run against the engine without a socket.
- Fragmentation invariance over that corpus.
- A `std.model` reference of the RFC 9113 §5.1 stream states.
- Shadow accounting of both flow-control directions.
- The closed-stream cancel race.
- Flood counts, exact funding, send-side validation and GOAWAY.

`tools/check-packed` packs the package, binds it from `examples/pure` with `authority: []`
and checks that `hirsel audit --json` reports `pure` for every reached export.
