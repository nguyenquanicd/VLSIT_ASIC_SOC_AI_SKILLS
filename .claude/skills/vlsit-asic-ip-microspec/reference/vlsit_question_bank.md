# Question bank

<!-- VLSIT_TERMINOLOGY_START -->
Terminology: Register-Transfer Level (RTL); Intellectual Property (hardware IP) (IP); Clock-Domain Crossing (CDC). See the [skill glossary](vlsit_glossary.md) for context and other abbreviations. Preserve identifiers and use the exact specification/tool revision.
<!-- VLSIT_TERMINOLOGY_END -->

Guidance only; the mandatory requirements are in [rule.md](../rule.md) (R-003, R-004, R-024, R-025). Each question has at least two options with explanations and an example, and ends with an open choice. At most four questions per message. Adapt the wording to the IP.

## Format

```
Q. <the question>
Why it matters: <one sentence>
A. <option> (recommended: <reason>)
   Meaning / example: <concrete example>
   Advantage: <...>   Disadvantage: <...>
B. <option>
   ...
C. Other: write your own idea.
```

## Scope and function

1. What is the main function, and what must it not do? (Example: "convert an APB write into a TL-UL write; must not decode addresses".)
2. Which interfaces and roles? (Example: APB subordinate and TL-UL host; options: add an interrupt, a debug port, a test port.)
3. How many transactions in flight? (A: one, simple and small; B: several with a FIFO, hides latency but costs area; C: other.)
3a. Which real product or system uses each main feature, and what measurable need does it have? (rules R-041 and R-046 to R-048. Example for a PWM generator: "dead-time insertion is for the three-phase inverter of a brushless motor drive in an e-bike; shoot-through must never happen; dead time 0.5 to 2 us"; options: A, you name the application and numbers; B, I propose from a reference IP or a standard and you confirm, recorded as an assumption; C, other.)

## Protocol

4. Which revision and optional signals? (Example for APB: APB3 without PSTRB or PPROT; APB4 with PSTRB, PPROT and PSLVERR; APB5 with extra user signals.)
5. What happens on an unsupported or illegal request? (A: error response; B: ignore; C: split into legal requests.)
6. What is the timeout policy for a peer that does not answer? (A: no timeout, simplest; B: counter with an error and a drain state; C: other.)

## Clock, reset, power

7. One clock domain or several? (A: one, no CDC; B: two with a handshake or FIFO crossing; state which structure.)
8. Reset style? (A: asynchronous assertion with synchronized release; B: synchronous reset; follow the project policy.)

## Verification, DFT, physical

9. Which protocol checkers and coverage? (A: vendor checker plus formal proofs; B: simulation only.)
10. Which DFT methods apply? (Scan always; MBIST and LBIST only with memories or logic BIST.)
11. Who owns timing constraints? (A: IP delivers an SDC; B: integrator writes all constraints.)
12. What are the target frequency of each clock domain and the maximum combinational logic depth per register-to-register stage (rules R-079, R-080)? Explain the reason to the user first: the depth target sizes the architecture before RTL, so that a wide adder, comparator chain, priority encoder or mux tree is pipelined or restructured in the specification instead of failing timing after synthesis, when a new pipeline stage changes RTL, verification, latency and software. (A: the user gives the frequency and the library corner with its FO4 delay, and the depth follows from the usable logic time, recommended; B: the user gives the frequency only, and the skill proposes a technology-independent FO4 depth recorded as an assumption in section 20; C: the user gives a depth budget directly, for example 20 FO4 per stage for a high-frequency block or 40 FO4 for a low-power block; D: other. Example: 500 MHz is a 2.0 ns period; with 0.3 ns of clock-to-Q, setup and uncertainty and a 25 ps FO4 delay, about 68 FO4 of logic fit in one stage, so a 64-bit ripple adder does not fit and needs a prefix adder or a pipeline stage.)

## Functional safety (rule R-087)

12a. Does the IP have a functional safety requirement? Explain first that this decides on extra hardware such as error codes, a second copy or monitors, so it changes the architecture. (A: none, recorded with the reason in section 18; example: a debug bridge that is off in normal operation. B: ASIL A to D given by the customer or the system; example: ASIL B for a sensor interface of a driver assistance system. C: no value given, but the application is safety related; the skill proposes an ASIL as an assumption for a safety element out of context, and the integrator confirms it. D: other, for example a level of IEC 61508.)
12b. Which failure is dangerous at the boundary of the IP, how fast must it be detected, and what is the safe state? (Example: "wrong read data without an error response; 10 ms; error response and alarm".)

## Naming rule (ask first, rule R-026)

0. Which naming rule must the names in the specification follow? (A: the default naming rule of the skill `vlsit-rtl-generator`, section 2 of `VLSIT_RTL_Design_Rule.md` v2, recommended because the RTL generator checks the same rule; B: your own rule file or document, give the path; C: other. Example under A: a software reset input is `i_rst_n_sw`, not `i_sw_reset_n`, because the rule abbreviates "reset" to "rst" and names an active-low reset input `i_rst_n_<domain>`.)

## Registers (rule R-030; read reference/vlsit_csr_generator.md first)

17. Which settings must software write? (Example: enable, mode, threshold. Type `rw`: the design reads `o_<reg>_<field>`; reset value is the safe state.)
18. Which actions does software start and hardware finish? (Example: `start` that hardware clears, `busy`/`done` that hardware sets. Type `rwi`: a software write wins over a hardware load in the same cycle, so a hardware load can be lost; say who clears the bit and when.)
19. Which state must software read at any time? (Example: FSM state, FIFO level, version. Type `ro`: the design drives `i_<reg>_<field>` and software reads the value at the read. If the value must be coherent over several bits, the design holds a snapshot.)
20. Which events must software see and clear? (Example: error, overflow, interrupt cause. Type `w1c`: hardware loads 1 to set the bit, software writes 1 to clear it; if the load and the clearing write fall in the same cycle the hardware load wins and the new event is kept, so ask only how the event source drives the load enable: one cycle per event, or held until the event is cleared at the source.)
21. What is the reset value of each field, and what does software see before the IP is configured? (A: the safe, disabled state; B: other, say it.)
22. Is the register clock the APB clock? (A: yes, `Asynchronous` = 0, sheet `CSR`, wait state fixed; B: no, `Asynchronous` = 1, sheet `ASYNC_CSR`, handshake with two synchronizer stages each way, wait states depend on the clocks, software waits for PREADY.)
23. How are `i_protect_en` and `i_slverr_en` driven? (A: `i_slverr_en` tied to 1 and `i_protect_en` tied to 0 with the library tie cell; B: IP input ports, constant after reset; C: other. Do not toggle `i_slverr_en` after reset.)
24. What happens on an access to an address that is not a register, a partial-strobe write or a non-word-aligned address? (A: generator default, OKAY with read 0 for an unmapped address and `PSLVERR` for the other two when `i_slverr_en` is 1, recommended; B: an error for an unmapped address, a decision in section 20 because the generator cannot do it.)

25. Which keyword represents this design in register names (rule R-032)? (A: the short name of the design, 2 to 8 lower-case characters, example `axi2apb`, so registers are `axi2apb_ctrl`, `axi2apb_sts`, recommended; B: another keyword of the user; C: you decide.) The prefix also lengthens the generated port names `o_<register>_<field>`, which must stay within 30 characters, so a short prefix is better.
26. For each field: when may software program it and when is it written or cleared? (Example: before enable only, any time, only while the IP is idle; written by software, cleared by hardware at completion.) The answer goes to line 2 "Usage: " of the field description (rule R-034), then the programmable values as hexadecimal value lines (rule R-037), the unit and the limits.
27. Do you want to change the version numbers of the version register `<prefix>_version` at offset `0x0` (rule R-067)? (A: keep the default, `ver_major` = `0x0001` and `ver_minor` = `0x0000`, version 1.0, recommended for a new IP; B: change them, give the major and the minor number, for example 2 and 1 for a compatible update of version 2.0; C: other. The fields are driven by library tie cells, so a later change is a cell swap.)

## Software sequences (R-076 and R-077)

- What reset, clock, configuration and enable steps bring the IP to its ready state?
- Does the IP support interrupts and DMA? For each supported path, which components own setup, trigger, service, completion and recovery?
- What are the distinct approved operating modes, how are they selected and exited, and which configurations, prerequisites and limitations apply? If fewer than five exist, confirm and record the actual mode count and rationale.

## Signals and waveforms

12. Which waveforms must the specification show at minimum? (A: the proposed list with one waveform for every operation, the success and the error case of every interface and the special cases, recommended; B: only one success and one error per interface, smaller but key functions are not shown; C: the proposed list plus extra corner cases; D: other. Example for a FIFO: write, read, full, empty, simultaneous write and read, reset.)
13. Is this input a level or a pulse? (A: level, held until it is acknowledged or changed, example `i_enable`; B: pulse of N cycles, example `i_start` high for one cycle; the IP must not miss it, so state the minimum width; C: other. A pulse that crosses a clock domain needs a pulse synchronizer or a handshake.)
14. In which clock domain is this signal sampled or driven? (A: the core clock; B: another named clock; C: asynchronous, with the synchronizer that receives it; D: other.)
15. For a data signal, what makes it valid? (Example: `o_data` is valid only while `o_valid` is high; `i_addr` is valid from the setup cycle.)

## Closing each section

16. "Is this section needed?" Options: A: yes, fill it; B: not required, record the reason (the skill writes the dated line); C: decide later, record a TBD with its impact.
