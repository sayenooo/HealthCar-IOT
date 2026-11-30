"""Provisional local contract configuration; not the instructor's official contract."""
import json
import os
import re
from functools import lru_cache
from pathlib import Path

SCHEMAS = Path(__file__).resolve().parent / "schemas"
PREFIX = re.compile(r"[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*")

def namespace(env=None):
    env = os.environ if env is None else env
    value = env.get("HEALTHCAR_COURSE_MQTT_PREFIX", "healthcar/course/v1")
    if not isinstance(value, str) or len(value) > 160 or not PREFIX.fullmatch(value):
        raise ValueError("invalid MQTT prefix; no wildcard, empty segment or trailing slash")
    return value

def broker_settings(host, port, env=None):
    env = os.environ if env is None else env
    if not isinstance(host, str) or not host or type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("invalid broker endpoint")
    local = host in {"localhost", "127.0.0.1", "::1"}
    tls_value = env.get("HEALTHCAR_COURSE_MQTT_TLS", "0")
    if tls_value not in {"0", "1"}:
        raise ValueError("TLS setting must be 0 or 1")
    tls = tls_value == "1"
    username = env.get("HEALTHCAR_COURSE_MQTT_USERNAME")
    password = env.get("HEALTHCAR_COURSE_MQTT_PASSWORD")
    ca_file = env.get("HEALTHCAR_COURSE_MQTT_CA_FILE") or None
    if (username is None) != (password is None) or username == "" or password == "":
        raise ValueError("provide both nonempty broker credentials or neither")
    if username is not None and not tls:
        raise ValueError("credentials require TLS")
    if ca_file and not tls:
        raise ValueError("CA file requires TLS")
    if ca_file and not Path(ca_file).is_file():
        raise ValueError("CA file missing")
    if not local:
        if not tls or username is None or env.get("HEALTHCAR_COURSE_ALLOW_SHARED") != "1":
            raise ValueError("shared broker requires explicit opt-in, TLS and credentials")
        if namespace(env) == "healthcar/course/v1":
            raise ValueError("shared broker requires a dedicated namespace")
    return dict(tls=tls, username=username, password=password, ca_file=ca_file)

@lru_cache(maxsize=2)
def validator(name):
    from jsonschema import Draft202012Validator
    schema = json.loads((SCHEMAS / name).read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)

def validate_envelope(value):
    from jsonschema.exceptions import ValidationError
    try:
        validator("course_message.schema.json").validate(value)
    except ValidationError as exc:
        raise ValueError("course schema violation: " + exc.message) from exc
