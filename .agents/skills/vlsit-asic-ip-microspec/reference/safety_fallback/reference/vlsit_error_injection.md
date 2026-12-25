# Error injection for software tests in silicon

Guidance only; the mandatory requirements are in [rule.md](../rule.md).

Two different things carry this name. A **fault injection campaign** (`fault_injection` in the model) forces faults in simulation to measure a coverage. **Error injection** (`injection` of a mechanism) is hardware in the chip: software makes a controlled error and checks that the mechanism reports it. This file is about the second one.

## Where the error enters

| Scope | Point of injection | What it proves |
|---|---|---|
| `detector` | before the check, for example a flipped code bit or one inverted input of a comparator | generation or comparison, detector, alarm, status and interrupt |
| `alarm` | the alarm or status bit is set directly | only the path after the detector; the entry stays `partial` |

## By mechanism

| Mechanism | Injection | Expected reaction |
|---|---|---|
| SECDED ECC | flip one, then two selectable bits of the code word on the write or read path | one bit: corrected and counted; two bits: uncorrectable alarm |
| Parity, EDC, CRC | invert one check bit after generation | error alarm |
| Lockstep | invert one input of the comparator, or one state bit of the copy | mismatch alarm; test each group of compared signals |
| Majority voter | corrupt one of the three copies | correct output and minority alarm |
| Shadow copy of registers | invert one bit of the copy | compare alarm |
| Timeout, watchdog | hold back the expected event, or load a short limit | timeout alarm within the limit |
| State machine check | present an illegal code to the detector, not to the state register | illegal state alarm |
| Alarm collector | inject through each mechanism, one after the other | one status bit and one interrupt for each |
| LBIST, MBIST | normally not applicable: it is a test itself; use a wrong signature when the controller supports it | fail status |

## Guard

- Reset value off; one-shot controls that clear themselves are preferred.
- A write key or lock, and protection of the control register like any other safety-relevant register.
- Accepted only in a defined state, for example no functional transfer, or with an address or data word reserved for the test.
- A status bit shows that an injection is armed, so that a forgotten or unintended one is visible.
- Say what happens to the safe-state reaction during the test. Prefer that the system fault manager expects the alarm; when the reaction is masked inside the IP, the mask needs a timeout and its own protection.
- Unintended injection is a failure mode: give it a row in the FMEDA, or explain in `guard` why it is always detected.

## Software sequence

1. Bring the IP into the state that the guard requires, and tell the fault manager that a test starts.
2. Clear status and counters, and check that no alarm is active.
3. Unlock, activate one injection, and start the access that carries the error when one is needed.
4. Wait at most FDTI + FRTI, then check status bit, counter, interrupt and error output.
5. Switch the injection off, clear the status, check that a normal access gives no alarm, and lock again.
6. Repeat for each mechanism. A missing reaction means that the mechanism is lost: report it to the fault manager.

Run it at every power-up; when the latent fault interval demands it, also periodically. Only a mechanism whose detector is reached this way supports a latent coverage claimed for the software test.

## Register sketch

| Register | Field | Access | Meaning |
|---|---|---|---|
| `ERR_INJ_KEY` | `key` | WO | unlock value; any other write locks |
| `ERR_INJ` | one bit for each mechanism | RW, self-clearing | inject one error |
| `ERR_INJ_CFG` | `bits`, `position` | RW | number and position of the wrong bits |
| `ERR_INJ_STAT` | `armed`, `unlocked` | RO | state of the injection logic |
