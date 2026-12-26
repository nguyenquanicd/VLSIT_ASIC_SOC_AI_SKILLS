# Independent verification model

Guidance only; the mandatory requirements are R-320 to R-322 in [rule.md](../rule.md). When the DUT connects to an external device, the peer is preferably the model of its manufacturer: see [vlsit_official_device_model.md](vlsit_official_device_model.md) (R-323 to R-325).

## Why two designs are not enough

When a controller talks to a second instance of itself, or to another design, the test shows that the two understand each other. It does not show that either follows the standard: a wrong bit order, polynomial, timeout or reserved field that both share is invisible. The verification model is the third party that knows only the standard or the specification.

| Environment | Accepted |
|---|---|
| DUT and BFM or VIP, with the model judging the observed traffic | yes |
| DUT and second design, with the model judging the traffic of both | yes; the second design is only a source of stimulus |
| DUT and an active model that is also the peer, with comparison | yes |
| DUT and second design, checked by comparing sent and received data | no |
| DUT in loopback, checked by comparing sent and received data | no |
| DUT and official device model, with the self-written model judging the traffic | yes; the preferred environment for an external device |
| DUT and official device model or purchased VIP without a self-written model | no; add the model beside it |

A plain comparison of data sent and received may stay as an additional check. It needs the model beside it, because it does not see an error that both directions share.

## What the model has to do

- Compute the expected result from the stimulus or from the observed traffic: values, order, status, error reaction, and timing where the specification gives it.
- Cover each interface and each end-to-end function of the DUT. A function that the model does not cover is a gap in section 12.2 of the design verification specification, not a pass.
- Be written from the standard clause or specification section named in `derived_from`, before its author studies the RTL of that function.
- Use its own constants, tables and types. A shared register header is acceptable only when it is generated from the specification and not part of the RTL; otherwise write the values again.
- Be qualified with known answers of the standard, bad inputs and injected faults before it judges the DUT (R-263).

A C, C++, Python or SystemVerilog model is equally good. Coupling is described in [vlsit_large_ip_verification.md](vlsit_large_ip_verification.md).

At component level the model is the predictor of that component. At system level the block models may be reused, but the end-to-end function needs a model as well.

## The register

`sim/docs/00_plan/model_register.json`, started from `templates/vlsit_model_register.json.tpl`, lists the RTL, the models with sources, the links with the model that judges each of them, the external devices with their official models, and the differences. `vlsit_model_check.py check` reads it before gate G1, after each regression and, with `--sign-off`, before sign-off.

The check finds shared files, instances, packages and headers. It cannot see that somebody translated the RTL by hand; a reviewer has to compare the structure of the two.

## When model and RTL differ

1. Freeze both. Keep the failing run, its seed, log and waveform.
2. Find the first difference in time, not the last message. Exclude the monitor, the sample point and the testbench configuration.
3. Read the specification again, with the exact clause, and set `spec_status`.

| Specification | Verdict | Next step |
|---|---|---|
| clear, the RTL deviates | `rtl_wrong` | bug in the unified report with the decision of the engineer (R-311, R-312) |
| clear, the model deviates | `model_wrong` | triage record and approval before the model changes (R-243), then qualify it again |
| ambiguous, silent or conflicting | `undecided` | analysis for the user; both sides stay unchanged |

A clear clause that is applied to unclear facts, for example an unknown sample point, is also `undecided`.

4. For `undecided` write the arguments for both sides, the options `fix_rtl` and `fix_model`, normally also `clarify_spec`, each with change and impact, and one recommendation. Other implementations and errata may support an argument; they do not decide.
5. Print the list with `review`, show it to the user and ask for one choice for each difference. Work that does not depend on the answer goes on; the affected tests stay failed, never waived or masked.
6. Record choice, name, date and reason. After `fix_rtl` or `clarify_spec` a bug entry carries the change. After `fix_model` the model is qualified again and every result that it judged is run again.
7. Enter the evidence in `closure`: the run that failed before and passes after the change.
