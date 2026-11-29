# Working on hirsel.ai/h2

- Write "Hirsel" in prose. Commits use the maintainer's identity only and carry no AI
  attribution or trailers.
- Check every change with `hirsel test . --test-timeout 300`, `hirsel laws check .` and
  `tools/check-packed`. CI (`.github/workflows/laws.yml`) runs the same steps on the pinned
  toolchain, checked against the release's SHA256SUMS.
- The design is H2-DESIGN.md (one engine for both roles, one field-list representation, one
  refusal taxonomy). Do not add a step sum type, a frame-payload buffer, h2c, a priority
  tree, push or a second HPACK decode path.
- `engine.new` is the only admission. A change that makes any later call grow engine-owned
  storage breaks the funding law (`engine_reservation_is_exact`). Size it in `reservation`
  instead.
- Every module must stay `pure`: no capability, handle or function value in any exported
  signature.
- Laws: a new law must catch a real bug that no existing law catches, and must take its
  expected values from the RFC, h2spec's source or a hand derivation. Never from this code.
  Add cases to the six harnesses (`laws/vectors`, `hpack_laws`, `frame_laws`, `engine_laws`,
  `model`, `h2spec_twin`) and do not start new files. Show each one red on a broken engine
  before it lands. After changing laws, refresh `hirsel.laws` with `hirsel laws write .`.
- The h2spec twin (`laws/h2spec_twin.hirsel`) transcribes h2spec at `af83a65f`, one row
  per case, 147 rows. Its expectations follow h2spec's verifiers, never the engine's output.
- Reference material (RFC text, h2spec, other implementations) is read from clones outside
  the repository and never committed.
