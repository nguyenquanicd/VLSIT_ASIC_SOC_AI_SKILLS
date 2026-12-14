# Brief for a spec-reading subagent

Split the IPs into groups of related blocks (for example CPU and security; multimedia; NPU and DRAM; high-speed and peripheral IO; CRM conventions), one subagent per group, all started in one message so they run in parallel. Give each the brief below with the group filled in. Each returns JSON only; you merge it into the data file.

## Brief

> Read the specifications and RTL listed below for the IPs of group `<group>` of SoC `<soc>`. Do not edit any file.
> For each IP return:
> - every clock input pin: exact name, what it clocks, the frequency the document states (min, typical, max) with the section, and any ratio constraint to another clock (for example PCLK = ACLK, core >= 2 x bus);
> - every reset input pin: exact name, polarity, synchronous or asynchronous, required order or minimum width;
> - throughput requirements that set Fmax: data width, pixels or bytes per clock, target resolution and frame rate, bandwidth, latency;
> - interfaces to other IPs: protocol, width, which clock each side uses, burst or outstanding limits;
> - conflicts between documents, quoted with both sources.
> Use the names exactly as written in the document or RTL. When a fact is missing, write null and say what is missing; never estimate silently.
>
> Output JSON: `{"ips": [{"ip": "", "docs": [""], "clocks": [{"pin": "", "function": "", "fmin": null, "ftyp": null, "fmax": null, "constraint": "", "evidence": ""}], "resets": [{"pin": "", "polarity": "", "kind": "", "constraint": "", "evidence": ""}], "throughput": [{"item": "", "value": "", "evidence": ""}], "interfaces": [{"name": "", "peer": "", "protocol": "", "width": "", "clock": "", "evidence": ""}], "conflicts": [{"topic": "", "a": "", "b": ""}]}]}`

## After the subagents return

1. Check that each JSON parses and that every IP of the group is present; re-ask for what is missing.
2. Run `vlsit_clock_reset_extract.py` on the RTL of each IP and compare the pin lists with the subagent result.
3. Merge into the data file: one CRM output per clock net, consumers listing every pin, Fmax with its reason, conflicts into `open_issues`.
