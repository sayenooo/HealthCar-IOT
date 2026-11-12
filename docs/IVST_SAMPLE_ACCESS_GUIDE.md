# IVST / Changan sample-access checklist and research request draft

**Status: UNSENT.** This is a template for the researcher; it is not an accepted license, authorized download, or statement of access.

- [Official sample access form](https://ivstskl.changan.com.cn/?p=2799) — requires **name, phone, email, institution, intended use**; tutor/advisor name is optional. The researcher must independently read and consent to the [IVST lithium battery dataset terms](https://ivstskl.changan.com.cn/?p=2758) to apply.
- [Official dataset description](https://ivstskl.changan.com.cn/?p=2697) — describes 100 MB sample and 72 GB full archive; the publisher states only academic research use. For support/questions: **statekeylab_ivst@changan.com.cn** (publisher contact).
- The MIT license visible on the authors' **code** repository must not be treated as proof that field-data redistribution is freely authorized. Do not download/redistribute the field sample on the assumption that MIT covers IVST telemetry.
- No user contact details or institutional affiliation are prefilled here. No form has been submitted, no checkbox selected, and no provider email sent.

## Suggested field: research purpose (English)

Academic research for the HealthCar electric-vehicle battery monitoring and predictive-maintenance project. We plan to examine the data schema and quality of time-ordered BMS telemetry, evaluate whether independent reference battery capacity / state-of-health targets can be defined, and study vehicle-level generalization without sharing raw telemetry. We will use the data only within the permissions granted by IVST. We will not represent unannotated outliers as verified battery failures.

## Suggested field: research purpose (Chinese, reference translation)

用于 HealthCar 电动汽车电池健康监测及预测性维护项目的学术研究。拟先审核真实车辆 BMS 时间序列数据的字段、质量和时间信息，再评估是否能够建立具有独立测量依据的电池容量或健康状态（SOH）目标，并在车辆级别开展泛化评估。原始遥测数据不会擅自向第三方传播，研究用途将遵守贵方许可条款。对于没有经核实故障标签的数据，不会将异常值直接视为已确认的电池故障。

## Optional email to IVST — do NOT send automatically

**To:** statekeylab_ivst@changan.com.cn  
**Subject:** Academic research questions about Changan/IVST EV battery sample and validation labels

Dear IVST Data Team,

I am conducting academic research on electric-vehicle battery health monitoring and predictive maintenance (HealthCar). Before applying for the real-world field-data sample, I would appreciate clarification on a few points:

1. Does the 100 MB sample contain actual per-vehicle BMS CSV files? How many **distinct physical vehicles and battery packs** does it represent, and are source identities stable across files?
2. Are any independently measured **capacity / SOH reference labels** available, with their measurement method, units, dates, uncertainty and OCV–SoC provenance?
3. Are there any independently confirmed, **dated battery faults or repair/service outcomes** and comparable fault-free controls? If not, we will restrict evaluation to telemetry feasibility and capacity/SOH research.
4. Could you clarify the timestamp timezone, current sign convention, voltage/probe array encodings, and whether the sample may be used for local schema/QC inspection and only **aggregate, non-identifying result publication**?
5. Does the sample-access application cover the public one-vehicle RAR files in the paper authors' GitHub repository, or are separate access terms applicable?

I will review and, if appropriate, independently accept the applicable IVST terms through your official process before using restricted field data. I would be grateful for your guidance.

Kind regards,

[Researcher's name]  
[Verified institution / department]  
[Reply email]

## After access is granted

1. Obtain the actual authorized CSV **locally** (never commit it into the GitHub repository).
2. Preserve its SHA-256 and version in a private source ledger.
3. Run `python scripts/audit_changan_field_csv.py --input /path/to/source.csv --output /path/to/new_audit.json --max-rows 25000`.
4. Fill `docs/CHANGAN_DATA_PASSPORT_TEMPLATE.md` using independent evidence. Publish only source-permitted aggregate information.
5. Do **not** run an external model evaluation or announce EV acceptance until the drafted `plans/BATTERY_G6_EXTERNAL_VALIDATION_PROTOCOL_DRAFT.md` has its source-specific details frozen, including fault labels and independent held-out packs.
