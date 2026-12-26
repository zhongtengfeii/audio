from ..workflow import ENGINE

# Workflow files select a known action, never an arbitrary HTTP endpoint.
WRITES = {
    name: "create_" + flow["action"]
    for name, flow in ENGINE.flows.items()
    if flow["action"] in ("refund", "ticket")
}
