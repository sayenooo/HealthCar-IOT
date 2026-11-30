# M13 — provisional MQTT contract readiness

Status: local interface formalized. Official classroom compliance BLOCKED until the instructor supplies the actual contract and broker access. Do not claim those 10 points are verified.

## Wire interface

- Prefix: HEALTHCAR_COURSE_MQTT_PREFIX (default healthcar/course/v1). Topics: prefix/run_id/stage.
- Stages: event, decision, action, approval_request, approved_action, ack.
- QoS 1, no retained messages; receiver stores before application acknowledgement.
- [Message JSON Schema](schemas/course_message.schema.json), [ACK schema](schemas/course_ack.schema.json).
- Nested result and decision bodies retain the existing HealthCar result contract and contextual policy checks. JSON Schema alone does not prove provenance or authorize actions.

## Configuration

Host and port are CLI arguments (operator console uses HEALTHCAR_COURSE_HOST/PORT). All course sender/receiver/operator processes must share the same namespace. Use fresh run IDs and separate databases when changing environments. The original virtual sensor/inference MQTT contract is unchanged and may remain on the isolated local broker.

For a shared broker, the course sidecar requires explicit HEALTHCAR_COURSE_ALLOW_SHARED=1, HEALTHCAR_COURSE_MQTT_TLS=1, a dedicated HEALTHCAR_COURSE_MQTT_PREFIX and HEALTHCAR_COURSE_MQTT_USERNAME/PASSWORD. Optional HEALTHCAR_COURSE_MQTT_CA_FILE points to a trusted CA; certificate and hostname checks stay enabled. Never commit credentials or publish local databases. No remote connection has been tested.

The instructor must provision broker ACLs restricting who can publish events, decisions, actions and acknowledgements to the assigned namespace. TLS and hashes do not authenticate application-level messages or human identity. Local approval is a trusted-operator demo only; do not connect to an untrusted classroom broker without ACL review. No real vehicle actuation.

## Official contract information needed

Broker host/port/protocol/TLS/credentials; exact topic hierarchy and team ID; required event/action/ack payload examples and versions; QoS and retained policy; shared runtime/installation restrictions; approval semantics and expected receiver. Confirm whether a mapping adapter is allowed. Run the instructor's acceptance test against the unmodified shared environment once supplied.

## Tests

    python -m unittest discover -s iot/tests -p test_course_contract.py -v

This verifies schemas, namespace isolation and configuration rejection. Existing local real MQTT integration tests exercise the same receiver. It is not a substitute for instructor acceptance.
