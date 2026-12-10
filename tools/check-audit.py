"""The h2 authority law: exact reached kinds for every export of the packed package.

The state-model modules (h2, frame, hpack, engine) reach nothing. The drivers in conn reach
Net, Clock and Tasks; only serve, which holds the server identities, reaches Secret
(H2-DESIGN §1, §4.5).
"""

import json
import sys

PURE_MODULES = {"h2", "absprio", "frame", "hpack", "engine"}

conn_expected = {
    "conn/cancel": set(),
    "conn/close": {"Tasks"},
    "conn/connect": {"Net", "Clock", "Tasks"},
    "conn/connect_cleartext": {"Net", "Clock", "Tasks"},
    "conn/finish": set(),
    "conn/next": set(),
    "conn/open": set(),
    "conn/options": set(),
    "conn/respond": set(),
    "conn/serve": {"Net", "Clock", "Tasks", "Secret"},
    "conn/serve_connection": {"Net", "Clock", "Tasks"},
    "conn/serve_connection_with_stop": {"Net", "Clock", "Tasks"},
    "conn/set_deadline": set(),
    "conn/set_priority": set(),
    "conn/share": set(),
    "conn/stream_deadline": set(),
    "conn/stream_id": set(),
    "conn/stream_priority": set(),
    "conn/write": set(),
}

with open(sys.argv[1], encoding="utf-8") as source:
    packages = json.load(source)["result"]["packages"]

package = next((row for row in packages if row["id"] == "hirsel.ai/h2@4"), None)
if package is None:
    raise SystemExit("expected the packed h2 binding in the audited closure")

card = package["card"]
reached = card["reached"]
pure = {name for name in reached if name.split("/", 1)[0] in PURE_MODULES}
if not pure:
    raise SystemExit("no state-model exports were reached")
if reached.keys() - pure != conn_expected.keys():
    raise SystemExit(f"unexpected conn exports: {(reached.keys() - pure) ^ conn_expected.keys()}")

for name, observed in reached.items():
    kinds = conn_expected.get(name, set())
    if set(observed["kinds"]) != kinds or observed["unresolved"] is not None:
        raise SystemExit(f"{name}: expected {sorted(kinds)}, observed {observed}")
    if observed["contained"] or observed["provided"]:
        raise SystemExit(f"{name}: unexpected contained or provided authority: {observed}")

carried_pure = sorted(name for name in card["carried"] if name.split("/", 1)[0] in PURE_MODULES)
if carried_pure:
    raise SystemExit(f"state-model exports carry authority: {carried_pure}")

allowed = set().union(*conn_expected.values())
if set(card["verdict"]) != allowed:
    raise SystemExit(f"unexpected package verdict: {card['verdict']}")
binding, = package["bindings"]
if set(binding["authority"]) != allowed:
    raise SystemExit(f"consumer authority differs from the package verdict: {binding}")
