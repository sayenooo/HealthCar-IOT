"""Fail-closed comparison of two independent Charging B archived run reports."""
import json
from pathlib import Path
import sys

import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from compare_charging_b_replays import compare, SOURCE_SHA, MODEL_SHA, RAW_SHA, EXPECTED_STREAM_SHA


def report(stream=EXPECTED_STREAM_SHA):
    return {
      'schema_version':'healthcar.g5.charging_risk_original_frozen.v1',
      'status':'passed','original_zip_sha256':SOURCE_SHA,
      'original_source_dataset_zip_sha256':RAW_SHA,
      'frozen_model_sha256':MODEL_SHA,
      'original_session_rows':441077,'post_groups':92,
      'matched_frozen_events':155841,'reference_events_matched':155841,
      'notified_events':14785,'source_separated':True,
      'fully_integrated':False,'g5_full_acceptance':False,
      'g6_independent_ev_acceptance':False,'physical_ev_faults_validated':False,
      'canonical_normalized_event_bytes_identical':True,
      'model_family':'hist_gradient_boosting',
      'scope':'Historical reported charging-post technical termination, not physical EV failure',
      'normalized_event_stream_sha256':stream,
    }


def save(path,payload):
    path.write_text(json.dumps(payload,sort_keys=True))
    return path


def test_two_complete_original_runs_match(tmp_path):
    a=save(tmp_path/'a.json',report())
    b=save(tmp_path/'b.json',report())
    result=compare(a,b)
    assert result['status']=='matched'
    assert result['events_compared_per_run']==155841
    assert result['g5_full_acceptance'] is False
    assert result['g6_complete_acceptance'] is False


def test_different_stream_or_notification_detected(tmp_path):
    a=save(tmp_path/'a.json',report())
    b=save(tmp_path/'b.json',report('b'*64))
    with pytest.raises(ValueError,match='pinned original full-source replay'):
        compare(a,b)
    changed=report();changed['notified_events']+=1
    save(b,changed)
    with pytest.raises(ValueError,match='Charging B report is not'):
        compare(a,b)


def test_incomplete_or_forged_source_refused(tmp_path):
    a=save(tmp_path/'a.json',report())
    for field,value in [('status','failed'),('post_groups',91),
                        ('original_zip_sha256','f'*64),
                        ('g5_full_acceptance',True),
                        ('normalized_event_stream_sha256','not-a-real-digest'),
                        ('canonical_normalized_event_bytes_identical',False)]:
        bad=report();bad[field]=value
        b=save(tmp_path/'b.json',bad)
        with pytest.raises(ValueError):
            compare(a,b)


def test_same_file_or_symlink_alias_refused(tmp_path):
    a=save(tmp_path/'a.json',report())
    with pytest.raises(ValueError): compare(a,a)
    alias=tmp_path/'alias.json'
    try:
        alias.symlink_to(a)
    except OSError as exc:
        if getattr(exc, 'winerror', None) == 1314:
            pytest.skip('Windows requires symlink privilege; same-path guard checked')
        raise
    except NotImplementedError:
        pytest.skip('Host does not support symlink creation')
    with pytest.raises(ValueError): compare(a,alias)


def test_nonjson_untrusted_file_fails(tmp_path):
    a=save(tmp_path/'a.json',report())
    b=tmp_path/'b.json';b.write_text('garbage')
    with pytest.raises(ValueError):compare(a,b)
