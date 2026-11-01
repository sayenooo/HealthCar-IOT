# DTI input-contract clarification — prepared, not sent

We are evaluating EV-level battery anomaly screening for the HealthCar academic project.
The public Zenodo record 10656500 includes DTI/Labels.xls, covering vehicle IDs 0–79
(77 label-0 and three label-1 vehicles). The complete DTI ZIP directory and two selected
members were inspected using public HTTP ranges; no DTI model predictions were made.

Before using these records as a new source-group test, we need:

1. The exact channel names, physical units, tensor layout and time sampling for
   vin_1.pkl, vin_2.pkl and vin_3.pkl, including the meaning of all reconstructed
   and observed quantities. The example vin_1.pkl uses serialized Torch storage.
2. Scaling/normalization parameters and whether they were fitted using the entire
   vehicle history, future observations, fault labels or the held-out vehicles.
   Prefer original pack voltage, current, SOC, minimum/maximum cell voltage and
   minimum/maximum temperature, with timestamps and stable vehicle IDs.
3. Confirmation of Labels.xls label meanings, engineer verification procedure,
   whether a label refers to the entire vehicle or a particular interval, and
   event timestamps if available. Do not infer failure timing from vehicle labels.
4. Whether these physical vehicles overlap with the releases at Figshare 23659323
   and 23301881. Different anonymized ID namespaces do not establish independence.
5. Additional labeled faulty vehicles, if available. Three positives provide very
   imprecise recall estimates even if all three are detected.

Next evaluation must lock the supported input contract, model, normal-only calibration
policy, vehicle roles and original acceptance gates before any test predictions.
The NC2023 model must not be fed fabricated missing channels or unexplained normalized
values. A DTI-specific new model would be a separate development task and would require
its own independent test evidence.

Sources: https://doi.org/10.5281/zenodo.10656500 and the authors' repository
https://github.com/crcaorui/Model-Constrained-Deep-Learning-for-Online-Fault-Diagnosis .
