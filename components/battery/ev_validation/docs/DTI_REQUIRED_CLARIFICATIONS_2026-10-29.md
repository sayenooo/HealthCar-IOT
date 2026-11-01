# DTI clarification checklist after numeric source audit — not sent

Project: HealthCar, academic battery anomaly screening. Source: Zenodo 10656500.
We inspected only vehicle0 for schema discovery; we have not scored any DTI vehicle.
We seek to map stored tensors to a documented physical input contract before testing.

Please clarify the following concrete observations:

1. **Pack layout.** DTI/0/vin_2.pkl has shape(74,175), and vin_3.pkl has
   shape(74,176). The published combined-tensor layout implies85 cells,
   while the released Test_/Train_ examples slice110 cells. Is the intended DTI
   layout 2+85+85+3 for voltage and 2+85+85+4 for the second state?
   Please supply the exact variable name and unit of every block and context column.
2. **Voltage scale.** Under that inferred layout, the observed-voltage block of
   vin_2 has stored values 3326–3706 for vehicle0, while the example voltage decoder
   activation outputs 2.5–4.3. Are the observed values in millivolts, with an omitted
   conversion to volts? Which other blocks require conversion, and at which step?
   We will not silently insert a guessed conversion into a final evaluation.
3. **Normalization and state scales.** Vehicle0/vin_1 is a74×1×7 tensor; each of
   its seven columns attains 0 and 1 in that vehicle. The paper describes training-set
   standardization, but the exact released preprocessing and scaler parameters are
   not included in the inspected code release. Please provide column order,
   training-fitted scalers, sequence construction and any per-vehicle transformations.
   The candidate observed-state block in vin_3 contains 0.452 and 45.2; please confirm
   whether initial and subsequent rows use fraction/percentage SOC conventions.
4. **Ground truth and independence.** Labels.xls covers80 EVs, with77 label-0 and
   three label-1 records. Please confirm the meaning and verification of the binary
   labels, any fault intervals, and whether these physical EVs overlap the releases
   at Figshare23659323 or23301881. Additional independently labeled faulty EVs would
   improve the precision of recall estimates, if available.

Requested deliverable: a data dictionary, preprocessing/export script and scaler
parameters, plus clarification of cross-release physical vehicle identity.
If these processed tensors cannot be used that way, compatible raw timestamped
pack/cell voltage, current, SOC and temperature records would also be useful.

A response will determine a future frozen protocol. No DTI acceptance result exists
yet. We will retain the same original AUC/recall/FPR/AP criteria and report limited
sample sizes. No event-time forecast will be claimed without event-time ground truth.

Sources reviewed:
- https://doi.org/10.5281/zenodo.10656500
- https://doi.org/10.5281/zenodo.14555916
- https://doi.org/10.1038/s41467-025-56832-8 and supplementary NoteS2
- https://github.com/crcaorui/Model-Constrained-Deep-Learning-for-Online-Fault-Diagnosis

This checklist has not been sent or posted anywhere.
