# pulp-platform/axi and the address

Facts checked in the pulp-platform/axi repository (branch master). Check again when the user uses another version or another bus IP.

| Module | What it does with the address |
|---|---|
| `axi_xbar`, `axi_lite_xbar` | route by `addr_map_i` (`rule_t` with `idx`, `start_addr`, `end_addr`); the address is passed unchanged; an unmatched address goes to the internal error slave (DECERR), or to `default_mst_port_i` when enabled |
| `axi_modify_address` (and `axi_modify_address_intf`) | replaces AW and AR addresses with `mst_aw_addr_i` and `mst_ar_addr_i`, computed outside; the `_intf` variant may narrow the address width |
| `axi_to_apb` | `paddr` is truncated to `ApbAddrWidth` |
| `axi_lite_to_apb` | forwards the full address (aligned only); slice it in the wrapper |
| AXI4-Lite | no address-modify module; assign `aw.addr` and `ar.addr` in the wrapper |

So the crossbar never cuts by itself. The cut is made at the crossbar master port, in the wrapper:

| Window | Cut | Hardware |
|---|---|---|
| NAPOT, size 2^n | keep ADDR[n-1:0], zero the rest | wiring only |
| not NAPOT (for example 1.5 GiB of DRAM) | ADDR minus base | adder on AW and AR |
| keep | none | none |

## When to keep the full address

Keep the full address only when the next level needs it (R-012), and write why in the note:

- a link between two system BUSes: both decode the same global map;
- a local BUS that also carries local managers issuing system addresses (a CPU cluster, a local DMA): one `addr_map_i` per crossbar means it must decode system addresses;
- an IP that has to see its own system address (rare; for example a component that reports its address). Check the IP first.

When a cut is needed and the protocol or IP cannot do it, mark the BUS `cut_configurable: false`; `check` then prints `ASK DESIGNER`, and the designer decides (another bridge, a wrapper, or keep with a reason).
