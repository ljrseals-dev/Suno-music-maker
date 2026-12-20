# State and checkpoint migration (C12)

C11 uses smm.composition-state.v1 JSON checkpoints. C12 preserves the top-level v1 schema and adds two optional model-fingerprint keys inside arrangement_state: rhythm_model_sha256 and duration_model_sha256.

migrate_c11_checkpoint performs the explicit additive migration by inserting null fingerprint values when those keys are absent. Existing C11 checkpoints remain readable. The config digest remains byte-for-byte compatible when no learned models are supplied. When models are supplied, their fingerprints become part of the digest and restore fails closed on mismatch.

The RNG state remains JSON data reconstructed through random.Random.setstate; pickle is not used. The current C12 regression suite includes a C11 checkpoint compatibility test, learned-model restore tests and a 128-bar three-stage continuation comparison.

The 128-bar comparison passed in Actions run 50673080238 on the corrected test commit; later commits must pass the latest-head workflow before final acceptance.
