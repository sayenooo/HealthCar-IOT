# M07 — reliability and full integration gates

Motor source IDs are individual file names. Preserve them in scientific result records while using the accepted measurement stream as contextual identity. Paderborn streams are now per bearing and operating condition; PRONOSTIA streams remain per bearing. Start new Motor measurement runs after this change; old Paderborn envelopes do not match the new source index. No old scientific outputs are rewritten.

The complete inference gate additionally checks that original model notifications appear exactly once in the advisory log and that every inference row has a corresponding accepted measurement. These are acceptance checks, not claimed executed full archive gates. CI covers the new motor scope regression with tracked original features and constructed policy fixtures. Archive-backed execution still requires original ZIPs, a compatible Python environment and local MQTT broker.
