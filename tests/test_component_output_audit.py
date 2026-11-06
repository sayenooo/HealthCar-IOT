"""Malformed records must not pass the saved-stream compatibility audit."""
import copy
from pathlib import Path
import runpy

import pytest


audit = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'scripts/audit_component_outputs.py'))


def event():
    value = {key: 'test' for key in audit['REQUIRED']}
    value.update(component='battery', as_of=10, horizon=0, observed=390., estimate=None,
                 interval=None, review=False, notification=False, fault_probability=None)
    return value


def test_unavailable_estimate_with_explanation_is_valid():
    audit['validate_event'](event())


@pytest.mark.parametrize('patch', [
    {'recommendation': ''}, {'estimate': float('nan')}, {'notification': True},
    {'review': 'false'}, {'horizon': -1}, {'as_of': None},
    {'fault_probability': 0.9}, {'interval': {'lower': 1, 'upper': 2}},
])
def test_reject_invalid_record(patch):
    record = event()
    record.update(copy.deepcopy(patch))
    with pytest.raises(ValueError):
        audit['validate_event'](record)


def test_reject_missing_field():
    record = event()
    del record['source_id']
    with pytest.raises(ValueError, match='missing common'):
        audit['validate_event'](record)


def test_accept_defined_session_risk_and_preserve_extension():
    record = event()
    record.update(component='charging', task='session_technical_termination_risk',
                  observed=None, estimate=.2, fault_probability=.2,
                  probability_definition='Reported technical termination, not physical failure')
    audit['validate_event'](record)
