# HealthCar research playback

Saved results only: no new model inference or EV validation.
Sources have separate identities and clocks. Playback order is not a shared vehicle timeline.

## battery_01

Identity: `{"asset_id": "BMW_I3_SOURCE_VEHICLE_UNVERIFIED_ID", "asset_type": "road_ev", "component": "battery", "evidence_domain": "retrospective_8_trip_voltage_pattern_screening", "source_id": "BMW_PRIMARY_TripA01"}`

Clock: trip_elapsed_seconds

Counts: `{"unavailable": 1, "records": 2, "notifications": 0, "available": 1}`

```json
{
  "task": "voltage_monitoring",
  "status": "unavailable",
  "unavailable_reason": "warmup",
  "timing": {
    "as_of": 10.0,
    "time_basis": "trip_elapsed_seconds",
    "forecast_issued_at": 10.0,
    "expected_snapshot_at": null,
    "history_latest_end": null
  },
  "observation": {
    "value": 391.2145,
    "unit": "V",
    "role": "current_measurement",
    "measured_at": 10.0
  },
  "prediction": {
    "value": null,
    "kind": "current_expectation",
    "target": "mean_pack_voltage_completed_10s",
    "unit": "V",
    "horizon": 0,
    "horizon_unit": "seconds",
    "interval": null
  },
  "decision": {
    "review": false,
    "notification": false,
    "recommendation": "Wait for sufficient valid measurements."
  }
}
```

```json
{
  "task": "voltage_monitoring",
  "status": "available",
  "unavailable_reason": null,
  "timing": {
    "as_of": 20.0,
    "time_basis": "trip_elapsed_seconds",
    "forecast_issued_at": 20.0,
    "expected_snapshot_at": null,
    "history_latest_end": null
  },
  "observation": {
    "value": 391.2559,
    "unit": "V",
    "role": "current_measurement",
    "measured_at": 20.0
  },
  "prediction": {
    "value": 392.0909847838999,
    "kind": "current_expectation",
    "target": "mean_pack_voltage_completed_10s",
    "unit": "V",
    "horizon": 0,
    "horizon_unit": "seconds",
    "interval": {
      "interpretation": "empirical residual band, no coverage guarantee",
      "lower": 390.0959813170826,
      "upper": 394.0859882507172
    }
  },
  "decision": {
    "review": false,
    "notification": false,
    "recommendation": "No new review notification; this does not establish battery health."
  }
}
```

## battery_02

Identity: `{"asset_id": "NASA_LAB_B0005", "asset_type": "laboratory_cell", "component": "battery", "evidence_domain": "heldout_laboratory_capacity_research", "source_id": "NASA_SECONDARY_CAPACITY"}`

Clock: recorded_discharge_cycle

Counts: `{"available": 1, "records": 1, "notifications": 0}`

```json
{
  "task": "lab_soh_forecast",
  "status": "available",
  "unavailable_reason": null,
  "timing": {
    "as_of": 6,
    "time_basis": "recorded_discharge_cycle",
    "forecast_issued_at": 6,
    "expected_snapshot_at": null,
    "history_latest_end": null
  },
  "observation": {
    "value": 98.8782576985457,
    "unit": "SOH_percent",
    "role": "measurement_at_forecast_origin",
    "measured_at": 6
  },
  "prediction": {
    "value": 98.65390923825484,
    "kind": "future_indicator",
    "target": "relative_capacity_soh",
    "unit": "SOH_percent",
    "horizon": 1,
    "horizon_unit": "recorded_cycles",
    "interval": {
      "interpretation": "source-calibrated empirical interval, no coverage guarantee",
      "lower": 97.3539740122505,
      "upper": 99.95384446425918
    }
  },
  "decision": {
    "review": false,
    "notification": false,
    "recommendation": "Laboratory capacity forecast available; continue measurements. No vehicle-specific conclusion."
  }
}
```

## charging_03

Identity: `{"asset_id": "OSF94gkc_trial_00341f8fda126945", "asset_type": "controlled_charging_test_recording", "component": "charging", "evidence_domain": "controlled_PQ_charging_response", "source_id": "OSF94gkc:664e1b3f6465499c02c34e6c974bf6fdfb7b797c6a0839813e425bc85e03e74d"}`

Clock: seconds_since_individual_recording_start

Counts: `{"unavailable": 1, "records": 1, "notifications": 0}`

```json
{
  "task": "charging_current_response_monitoring",
  "status": "unavailable",
  "unavailable_reason": "warmup",
  "timing": {
    "as_of": 0.8,
    "time_basis": "seconds_since_individual_recording_start",
    "forecast_issued_at": 0.8,
    "expected_snapshot_at": null,
    "history_latest_end": null
  },
  "observation": {
    "value": null,
    "unit": "A",
    "role": "current_measurement",
    "measured_at": null
  },
  "prediction": {
    "value": null,
    "kind": "current_expectation",
    "target": "signed_battery_current",
    "unit": "A",
    "horizon": 0,
    "horizon_unit": "seconds",
    "interval": null
  },
  "decision": {
    "review": false,
    "notification": false,
    "recommendation": "Недостаточно свежих данных или истории; результат модели недоступен."
  }
}
```

## charging_04

Identity: `{"asset_id": "OSF94gkc_trial_00341f8fda126945", "asset_type": "controlled_charging_test_recording", "component": "charging", "evidence_domain": "controlled_PQ_charging_response_main_subset_no_physical_EV_holdout", "source_id": "OSF94gkc:664e1b3f6465499c02c34e6c974bf6fdfb7b797c6a0839813e425bc85e03e74d"}`

Clock: seconds_since_individual_recording_start

Counts: `{"available": 2, "records": 2, "notifications": 0}`

```json
{
  "task": "charging_current_response_expectation",
  "status": "available",
  "unavailable_reason": null,
  "timing": {
    "as_of": 1.3,
    "time_basis": "seconds_since_individual_recording_start",
    "forecast_issued_at": 1.3,
    "expected_snapshot_at": 1.4,
    "history_latest_end": null
  },
  "observation": {
    "value": null,
    "unit": "A",
    "role": "not_provided",
    "measured_at": null
  },
  "prediction": {
    "value": -0.03364475565991584,
    "kind": "future_indicator",
    "target": "signed_battery_current",
    "unit": "A",
    "horizon": 0.1,
    "horizon_unit": "seconds",
    "interval": {
      "interpretation": "empirical residual interval; numerical equality tolerance 1e-12 A; no coverage guarantee",
      "lower": -0.1945282256840147,
      "nominal": 0.9,
      "upper": 0.12723871436418302
    }
  },
  "decision": {
    "review": false,
    "notification": false,
    "recommendation": "Сохранить ожидаемый ток для последующей оценки отклонения; это не прогноз поломки."
  }
}
```

```json
{
  "task": "charging_current_response_monitoring",
  "status": "available",
  "unavailable_reason": null,
  "timing": {
    "as_of": 1.4,
    "time_basis": "seconds_since_individual_recording_start",
    "forecast_issued_at": 1.3,
    "expected_snapshot_at": null,
    "history_latest_end": null
  },
  "observation": {
    "value": 0.0,
    "unit": "A",
    "role": "current_measurement",
    "measured_at": 1.4
  },
  "prediction": {
    "value": -0.03364475565991584,
    "kind": "current_expectation",
    "target": "signed_battery_current",
    "unit": "A",
    "horizon": 0,
    "horizon_unit": "seconds",
    "interval": {
      "interpretation": "empirical residual interval; no guaranteed coverage",
      "lower": -0.1945282256840147,
      "nominal": 0.9,
      "upper": 0.12723871436418302
    }
  },
  "decision": {
    "review": false,
    "notification": false,
    "recommendation": "Нового уведомления нет; исправность оборудования этим не подтверждена."
  }
}
```

## charging_05

Identity: `{"asset_id": "CN_figshare28182251_post_81", "asset_type": "reported_charging_post_identifier", "component": "charging", "evidence_domain": "China_released_completed_sessions_temporal_test_known_charging_posts", "source_id": "Figshare28182251v3:row_392845"}`

Clock: source_local_timestamp_timezone_unconfirmed

Counts: `{"available": 1, "records": 1, "notifications": 0}`

```json
{
  "task": "session_technical_termination_risk",
  "status": "available",
  "unavailable_reason": null,
  "timing": {
    "as_of": "2021-07-01T00:00:32",
    "time_basis": "source_local_timestamp_timezone_unconfirmed",
    "forecast_issued_at": "2021-07-01T00:00:32",
    "expected_snapshot_at": null,
    "history_latest_end": "2021-06-30T23:54:55"
  },
  "observation": {
    "value": null,
    "unit": "probability",
    "role": "not_provided",
    "measured_at": null
  },
  "prediction": {
    "value": 0.12686798673165436,
    "kind": "event_probability",
    "target": "reported_technical_fault_coded_session_termination",
    "unit": "probability",
    "horizon": 30,
    "horizon_unit": "minutes",
    "interval": null
  },
  "decision": {
    "review": false,
    "notification": false,
    "recommendation": "Прогноз риска сохранён; низкая оценка не гарантирует успешную зарядку."
  }
}
```

## inverter_06

Identity: `{"asset_id": "NASA_IGBT_Device2", "asset_type": "laboratory_power_semiconductor", "component": "inverter", "evidence_domain": "NASA accelerated thermally overstressed IGBT; not EV inverter validation", "source_id": "IGBTAgingData_04022009/Data/Thermal Overstress Aging with Square Signal at gate and SMU data/Aging Data/Device 2/Device2  1.mat"}`

Clock: session_elapsed_seconds

Counts: `{"available": 2, "records": 3, "notifications": 0, "unavailable": 1}`

```json
{
  "task": "conditional_vce_monitoring",
  "status": "available",
  "unavailable_reason": null,
  "timing": {
    "as_of": 0.0,
    "time_basis": "session_elapsed_seconds",
    "forecast_issued_at": 0.0,
    "expected_snapshot_at": null,
    "history_latest_end": null
  },
  "observation": {
    "value": 1.0546874112000002,
    "unit": "V_source_recorded",
    "role": "current_measurement",
    "measured_at": 0.0
  },
  "prediction": {
    "value": 1.4883600037010036,
    "kind": "current_expectation",
    "target": "on_region_vce_median",
    "unit": "V_source_recorded",
    "horizon": 0,
    "horizon_unit": "seconds",
    "interval": {
      "guaranteed": false,
      "lower": 1.3118523504632358,
      "method": "heldout_device_empirical_absolute_residual_quantile",
      "nominal_coverage": 0.9,
      "upper": 1.6648676569387715
    }
  },
  "decision": {
    "review": true,
    "notification": false,
    "recommendation": "Стендовое отклонение Vce: проверить режим и измерительную цепь; при повторении исследовать элемент. Диагноз EV не установлен."
  }
}
```

```json
{
  "task": "future_vce_indicator",
  "status": "unavailable",
  "unavailable_reason": "insufficient_valid_history",
  "timing": {
    "as_of": 0.0,
    "time_basis": "session_elapsed_seconds",
    "forecast_issued_at": 0.0,
    "expected_snapshot_at": null,
    "history_latest_end": null
  },
  "observation": {
    "value": null,
    "unit": "V_source_recorded",
    "role": "not_provided",
    "measured_at": null
  },
  "prediction": {
    "value": null,
    "kind": "future_indicator",
    "target": "on_region_vce_median",
    "unit": "V_source_recorded",
    "horizon": 60,
    "horizon_unit": "seconds",
    "interval": null
  },
  "decision": {
    "review": false,
    "notification": false,
    "recommendation": "Недостаточно данных: дождаться корректных измерений и истории."
  }
}
```

```json
{
  "task": "future_vce_indicator",
  "status": "available",
  "unavailable_reason": null,
  "timing": {
    "as_of": 46.0,
    "time_basis": "session_elapsed_seconds",
    "forecast_issued_at": 46.0,
    "expected_snapshot_at": null,
    "history_latest_end": null
  },
  "observation": {
    "value": null,
    "unit": "V_source_recorded",
    "role": "not_provided",
    "measured_at": null
  },
  "prediction": {
    "value": 1.3752501504,
    "kind": "future_indicator",
    "target": "on_region_vce_median",
    "unit": "V_source_recorded",
    "horizon": 60,
    "horizon_unit": "seconds",
    "interval": {
      "guaranteed": false,
      "lower": 0.8752502015999999,
      "method": "heldout_device_empirical_absolute_residual_quantile",
      "nominal_coverage": 0.9,
      "upper": 1.8752500992000003
    }
  },
  "decision": {
    "review": false,
    "notification": false,
    "recommendation": "Сопоставить прогноз с последующим измерением стендового Vce; решение о ремонте EV из этого прогноза не следует."
  }
}
```

## motor_07

Identity: `{"asset_id": "PADERBORN_K001", "asset_type": "laboratory_drive_bearing", "component": "motor", "evidence_domain": "Paderborn laboratory drive-bearing condition", "source_id": "K001/N15_M07_F10_K001_1.mat"}`

Clock: source_measurement_datetime

Counts: `{"available": 1, "records": 1, "notifications": 0}`

```json
{
  "task": "bearing_condition_monitoring",
  "status": "available",
  "unavailable_reason": null,
  "timing": {
    "as_of": "2015-09-17 19:34:44",
    "time_basis": "source_measurement_datetime",
    "forecast_issued_at": "2015-09-17 19:34:44",
    "expected_snapshot_at": null,
    "history_latest_end": null
  },
  "observation": {
    "value": null,
    "unit": "state_label",
    "role": "not_provided",
    "measured_at": null
  },
  "prediction": {
    "value": "damaged_state",
    "kind": "current_classification",
    "target": "documented_bearing_state",
    "unit": "state_label",
    "horizon": 0,
    "horizon_unit": "seconds",
    "interval": null
  },
  "decision": {
    "review": true,
    "notification": false,
    "recommendation": "Review repeated evidence of bearing damage in the tested drive system."
  }
}
```

## motor_08

Identity: `{"asset_id": "PRONOSTIA_Bearing1_1", "asset_type": "laboratory_drive_bearing", "component": "motor", "evidence_domain": "PRONOSTIA laboratory future vibration indicator", "source_id": "acc_00006.csv"}`

Clock: test_elapsed_seconds

Counts: `{"available": 1, "records": 1, "notifications": 0}`

```json
{
  "task": "future_vibration_indicator",
  "status": "available",
  "unavailable_reason": null,
  "timing": {
    "as_of": 50.0,
    "time_basis": "test_elapsed_seconds",
    "forecast_issued_at": 50.0,
    "expected_snapshot_at": null,
    "history_latest_end": null
  },
  "observation": {
    "value": null,
    "unit": "source_acceleration_RMS",
    "role": "not_provided",
    "measured_at": null
  },
  "prediction": {
    "value": 0.5441824894597072,
    "kind": "future_indicator",
    "target": "horizontal_centered_vibration_rms",
    "unit": "source_acceleration_RMS",
    "horizon": 300,
    "horizon_unit": "seconds",
    "interval": {
      "interpretation": "source-calibrated empirical log interval; no guaranteed coverage",
      "lower": 0.46192873672614,
      "upper": 0.6310641557630602
    }
  },
  "decision": {
    "review": false,
    "notification": false,
    "recommendation": "Forecast of a future laboratory vibration indicator; compare with later measurements. This is not a remaining-life or EV failure prediction."
  }
}
```

## thermal_09

Identity: `{"asset_id": "CUP5", "asset_type": "road_ev", "component": "thermal", "evidence_domain": "TUM_CUPRA_Born_4_vehicle_temperature_research", "source_id": "TUM_UDS_CUP5_00000"}`

Clock: source_timestamp_timezone_unspecified

Counts: `{"unavailable": 1, "records": 1, "notifications": 0}`

```json
{
  "task": "coolant_inlet_temperature_monitoring",
  "status": "unavailable",
  "unavailable_reason": "warmup",
  "timing": {
    "as_of": "2022-11-10T17:06:20",
    "time_basis": "source_timestamp_timezone_unspecified",
    "forecast_issued_at": "2022-11-10T17:06:20",
    "expected_snapshot_at": null,
    "history_latest_end": null
  },
  "observation": {
    "value": null,
    "unit": "degC",
    "role": "current_measurement",
    "measured_at": null
  },
  "prediction": {
    "value": null,
    "kind": "current_expectation",
    "target": "coolant_temp_inverter_inlet",
    "unit": "degC",
    "horizon": 0,
    "horizon_unit": "seconds",
    "interval": null
  },
  "decision": {
    "review": false,
    "notification": false,
    "recommendation": "Недостаточно свежих данных; восстановить сигналы перед интерпретацией."
  }
}
```

## thermal_10

Identity: `{"asset_id": "CUP5", "asset_type": "road_ev", "component": "thermal", "evidence_domain": "TUM_CUPRA_Born_4_vehicle_temperature_research", "source_id": "TUM_UDS_CUP5_00001"}`

Clock: source_timestamp_timezone_unspecified

Counts: `{"available": 2, "records": 2, "notifications": 0}`

```json
{
  "task": "coolant_inlet_temperature_forecast",
  "status": "available",
  "unavailable_reason": null,
  "timing": {
    "as_of": "2022-11-10T18:43:00",
    "time_basis": "source_timestamp_timezone_unspecified",
    "forecast_issued_at": "2022-11-10T18:43:00",
    "expected_snapshot_at": "2022-11-10T18:43:30",
    "history_latest_end": null
  },
  "observation": {
    "value": null,
    "unit": "degC",
    "role": "not_provided",
    "measured_at": null
  },
  "prediction": {
    "value": 14.067826014296369,
    "kind": "future_indicator",
    "target": "coolant_temp_inverter_inlet",
    "unit": "degC",
    "horizon": 30,
    "horizon_unit": "seconds",
    "interval": {
      "interpretation": "empirical residual band on separate calibration sessions; no coverage guarantee",
      "lower": 13.252820742559768,
      "nominal": 0.9,
      "upper": 14.88283128603297
    }
  },
  "decision": {
    "review": false,
    "notification": false,
    "recommendation": "Сохранить прогноз для наблюдения за температурой; порог перегрева не установлен."
  }
}
```

```json
{
  "task": "coolant_inlet_temperature_monitoring",
  "status": "available",
  "unavailable_reason": null,
  "timing": {
    "as_of": "2022-11-10T18:43:10",
    "time_basis": "source_timestamp_timezone_unspecified",
    "forecast_issued_at": "2022-11-10T18:43:00",
    "expected_snapshot_at": "2022-11-10T18:43:10",
    "history_latest_end": null
  },
  "observation": {
    "value": 13.5,
    "unit": "degC",
    "role": "current_measurement",
    "measured_at": "2022-11-10T18:43:10"
  },
  "prediction": {
    "value": 13.65,
    "kind": "current_expectation",
    "target": "coolant_temp_inverter_inlet",
    "unit": "degC",
    "horizon": 0,
    "horizon_unit": "seconds",
    "interval": {
      "interpretation": "empirical residual band on separate calibration sessions; no coverage guarantee",
      "lower": 12.93,
      "nominal": 0.9,
      "upper": 14.370000000000001
    }
  },
  "decision": {
    "review": false,
    "notification": false,
    "recommendation": "Нового уведомления нет; исправность системы этим не подтверждается."
  }
}
```
