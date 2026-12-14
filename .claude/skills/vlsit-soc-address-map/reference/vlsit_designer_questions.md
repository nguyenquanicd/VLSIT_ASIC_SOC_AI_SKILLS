# Questions for the designer

Ask only what the material does not answer, in one short message per round. Group by topic and give your proposal with each question, so the designer can answer "yes".

| Gap | Why it matters | Example question |
|---|---|---|
| Window size of a block or a memory | sets the NAPOT window and the cut width | "DRAM: 2 channels of 1.5 GiB (non-NAPOT, range decode)?" |
| Protocol and decoder IP of each BUS | sets how the cut is made (R-013) | "PERIPBUS: APB4 from axi_to_apb?" |
| Local managers on a local BUS | decides slice or keep (R-012) | "Does the HSI DMA sit on HSISBUS? If yes, HSISBUS keeps the full address." |
| Access of non-CPU masters | global map cells (R-009) | "NPU: memory only, no peripheral access?" |
| Security restrictions | `-` cells and decisions (R-010) | "Must CPU0/CPU1 be blocked from the secure block?" |
| Unmatched address response | BUS sheet line (R-015) | "Default DECERR, or a default port?" |
| File prefix and output folder | file name (R-016) | "VLSIT_<project>_Address_Map_All_Views.xlsx in the project folder?" |
