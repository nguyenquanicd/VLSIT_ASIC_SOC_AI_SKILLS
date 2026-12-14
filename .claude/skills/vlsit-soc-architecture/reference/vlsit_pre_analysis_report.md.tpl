# {{SOC}} - Pre-analysis report

| Item | Value |
|---|---|
| SoC | {{SOC}} |
| Document | Architecture pre-analysis and proposal |
| Version | 0.1 |
| Date | {{DATE}} |
| Author | {{AUTHOR}} |
| Language | {{LANG}} |
| Status | Draft - for approval gate 2 |
| Input | TODO: Input I1, I2, ... and the research report research/{{SOC}}_research_report.md |
| Architecture data | spec/src/{{SOC}}_arch.json |

> Write the headings and the prose in the report language above; keep identifiers, part numbers and units as they are.

## Abbreviations

| Abbreviation | Full name |
|---|---|
| SoC | System-on-Chip |
| CRM | Clock and Reset Manager |
| CSR | Control and Status Registers |
| TODO | Add every abbreviation used below, in alphabetical order |

## Open items to decide

Each row is one decision or one missing piece of information. "IP / Block" names the IP and the physical block it belongs to. The row stays open until "Confirmed" holds the name of the person who decided and the date.

| # | Issue | IP / Block | Section | Proposal | Confirmed | By / date |
|---|---|---|---|---|---|---|
| I1 | | | 2.1 | | | |

## 1. Input summary

| # | Input | Kind (spec / intention / existing spec / reference spec) | Key content | Gaps |
|---|---|---|---|---|
| I1 | | | | |

User design rules recorded for this SoC (they override the skill defaults):

| # | Rule from the user | Replaces |
|---|---|---|
| U1 | | |

## 2. Requirements and assumptions

### 2.1 Requirements taken from the input

### 2.2 Assumptions (used where the input is silent)

| # | Assumption | Reason / source | Impact if wrong | Open item |
|---|---|---|---|---|
| A1 | | | | I? |

## 3. Architecture proposal

### 3.1 Physical blocks

| Block | Full name | Content | Clock source (CRM / PLL) | Bus ports | Estimate (mm2) |
|---|---|---|---|---|---|

### 3.2 Bus structure and bandwidth

### 3.3 CPU, interrupt controllers and interrupt allocation

### 3.4 Memory system and memory map

### 3.5 Clock and reset

### 3.6 Boot and security

### 3.7 IO and package

## 4. Area estimate and floorplan

Method, parameters with sources, total and the risk on each number.

## 5. Risks and alternatives

| # | Risk | Probability | Impact | Mitigation |
|---|---|---|---|---|

## 6. Deliverables

| File | Content | Status |
|---|---|---|
| spec/{{SOC}}_Architecture.drawio | Draft Floorplan, TOP, one tab per block, Booting Flow, Clock Reset Network | |
| spec/{{SOC}}_Address_Map.xlsx | Memory map | |
| spec/{{SOC}}_Gate_Size_Collection.xlsx | Gate size collection | |
| spec/{{SOC}}_Interrupt_Map.xlsx | Interrupt map | |
| spec/{{SOC}}_Clock_Reset_Info.xlsx | Clock and reset information | |
