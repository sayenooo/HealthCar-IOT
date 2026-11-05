# v11 as-run dependency

`conditional_response_v10.as_run.py` is the exact dependency used for the registered v11 run. It differs from `scripts/conditional_response_v10.py` only by one trailing LF. SHA256: c39a71f15a3948b2455dec63cb792f19664cecb7bd3b614e2f477e30c5eab1ed.

Use `scripts/reproduce_feature_augmentation_v11.py` for exact reproduction. The snapshot preserves the original frozen protocol and source-audit hashes without changing historical v10 evidence.
