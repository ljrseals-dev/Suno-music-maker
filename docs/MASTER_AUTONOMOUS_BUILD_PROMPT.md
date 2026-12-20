# MASTER AUTONOMOUS ENGINEERING PROMPT
# SUNO MUSIC MAKER — SMM-02
## Full Offline-First Music Creation Workbench, Multi-Repository Integration, Audio Intelligence, Vocal Workflows, Provenance, Validation and Release

**Primary repository:** https://github.com/ljrseals-dev/Suno-music-maker  
**Current integration branch:** suno-music-maker/ecosystem-integration-01  
**Required implementation branch for the next milestone:** suno-music-maker/smm-02-complete-workbench  
**Author:** Lewis James Seals Jr.  
**Execution mode:** autonomous engineering with evidence-first review  
**Primary rule:** implement working software; do not substitute plans, placeholder classes, mock success, or documentation-only changes for required functionality.

---

# 0. Mission and authority

Build Suno Music Maker into a complete, maintainable, offline-first music-production workbench. It must help a creator move from a song concept to structured lyrics, musical specifications, a provider-neutral generation brief, optional audio analysis, vocal practice/calibration workflows, project history and reproducible exports.

The integration target is Suno-music-maker. The eleven related repositories listed below are independent source projects and research references. Do not rewrite, merge, push to, or open implementation PRs against those source repositories as part of this task. Do not make them submodules by default. Do not copy entire repositories into the target.

Use source components only after file-level inspection, license and NOTICE review, dependency analysis, interface compatibility checks, and a documented attribution decision. Prefer clean adapters that call separately installed packages or local user-supplied tools. When rights are ambiguous, implement an independently authored adapter contract and leave the source disconnected.

This prompt is an implementation specification, not evidence that any source system is already integrated or production-ready.

# 1. Repositories in scope

Treat these as the exact research inventory:

1. https://github.com/ljrseals-dev/generative-systems
2. https://github.com/ljrseals-dev/Vocal-Calibration
3. https://github.com/ljrseals-dev/business-plan
4. https://github.com/ljrseals-dev/upgraded-waffle
5. https://github.com/ljrseals-dev/oracle
6. https://github.com/ljrseals-dev/StackAlign-Music-Research
7. https://github.com/ljrseals-dev/the-versifier
8. https://github.com/ljrseals-dev/blowtorch
9. https://github.com/ljrseals-dev/BiggieFlow
10. https://github.com/ljrseals-dev/singerflow
11. https://github.com/ljrseals-dev/MSD_musicnn_optimized

Target: https://github.com/ljrseals-dev/Suno-music-maker

## 1.1 Source-role hypotheses to verify

- generative-systems: constrained generation research, Markov/quantization, vocal placement and provenance research. Its README explicitly reserves BSAA and seeded-humanisation protocols. Do not reproduce those named protocols, papers, text, or implementation absent written clearance, notwithstanding the repository-level MIT file.
- Vocal-Calibration: offline DSP post-processing for singing and rap. Inspect VCL/MVCP, CLI, adapters, tests, NOTICE and patent draft. Do not imply it synthesizes a voice or grants rights to a voice identity.
- business-plan: Local-First Signal code/design, semantic prompt compiler, DSP, banks, schemas and business documentation. Review Apache-2.0 obligations for code. Do not represent business projections, funding requests, placeholder contact details or market claims as verified facts.
- upgraded-waffle: ElevenX TTS baseline and codec interfaces. Its README says HarmoniaCodec is a reserved fallback slot, not production-enabled. XTTS or other external models require their own licenses and weights.
- oracle: MagneticOracle renderer and neural-control experiments. Preserve the README's negative findings and open gates. Do not claim full render, physical isolation, musical quality or generalization is accepted.
- StackAlign-Music-Research: defensive architecture manual. README says static review only and runtime clearance pending. Do not assert runtime clearance.
- the-versifier: deterministic offline verse engine. Its README describes estimated syllable counts and templated output; do not call its meter a complete prosody engine.
- blowtorch: browser lyric craft, consonant timing, gospel-run guide and formant estimation. Respect stated high-pitch limitations and consent/style boundaries.
- BiggieFlow: cadence controls, consent gate and cost-capped search. README says no TTS model, tokenizer, vocoder or pretrained voice weights are included. Do not build an identity-cloning workflow by inference.
- singerflow: browser singer-practice tools for pitch/formants/consonant timing/runs. Respect documented estimation limitations; no voice identity synthesis.
- MSD_musicnn_optimized: MSD musicnn FP16 state-dict and loader. README reports structural key verification only; forward-pass equivalence and task-level evaluation remain unverified. Checkpoint hash is documented as 17f79e34e075c2b9b94d394b5f1d82819db28e8887a7e2a6d0618e33540d81db. Verify actual bytes before loading.

## 1.2 License and rights rules

- The target's existing pack/ directory is explicitly personal-use, non-commercial and non-redistributable. Do not copy its files, JSON banks, examples, prompts, prose, or modified derivatives into application source, generated artifacts, public docs, packages, tests, fixtures or release bundles. Do not change its terms.
- The target repository's MIT LICENSE applies to code covered by that license; it does not cancel the pack's separate conditions.
- Review each source repository's LICENSE, NOTICE, file headers, README-specific restrictions, model cards, data terms, patent notices and third-party dependency/model licenses.
- generative-systems README has express reservations for BSAA and seeded-humanisation protocols. Treat the protected protocol material as excluded. A repo LICENSE file alone is not a substitute for resolving a conflicting, more specific rights notice.
- MSD_musicnn_optimized's MIT file does not automatically license upstream musicnn code, training data, or third-party model weights. Verify upstream terms independently.
- Preserve attribution and license notices for every copied MIT/Apache file. Maintain THIRD_PARTY_NOTICES.md with source URL, exact file, commit SHA, license, modifications and date.
- No third-party lyrics, recordings, voice embeddings, proprietary datasets, model weights or personal data in git history.
- Do not claim legal clearance. Mark unresolved rights as BLOCKED and keep the adapter disabled.

# 2. Operating rules

1. Main is the ground truth. Never commit directly to main.
2. Fetch current main SHA immediately before branching. Create a new branch. Never force-push.
3. Inspect the complete repository tree, source, tests, CI, open PRs and commit history before edits.
4. Record base SHA, branch, head SHA, PR URL/number and every CI run ID.
5. No invented tests, results, commits, files, approvals or CI status.
6. Label code written but not executed as WRITTEN / NOT RUN.
7. Do not merge. Do not close unrelated PRs. Do not overwrite existing work.
8. Do not call a feature complete merely because its interface exists.
9. No live Suno scraping, reverse engineering, unauthorized API, browser/account automation or credential handling. The product exports user-controlled prompt fields for manual use unless an officially documented and authorized integration is separately approved.
10. No telemetry, background uploads, hidden analytics, remote model downloads or external requests by default. Network actions require explicit user initiation and clear disclosure.
11. Work offline after installation. Optional external integrations must be disabled by default and visibly identify what leaves the device.
12. Do not use ChatGPT Data Analysis for repository work. Use Git/GitHub, shell/container and project CI.
13. Keep dependencies minimal and pinned. No dependency is added without a reason, license check and lockfile update.
14. Use safe paths, bounded file sizes, atomic writes, structured errors and no shell interpolation of user input.
15. Preserve original project files. Never overwrite user projects without versioned backup and explicit confirmation.

# 3. Product definition

Build a coherent application, not a loose collection of unrelated demos. Use a stable internal project schema and explicit adapter interfaces. Separate creative intent, composition data, musical theory, audio evidence, vocal settings, external model execution, exports and provenance.

Required operating modes:
- Offline core: no network, no external account, no cloud key.
- Optional local models: explicit model path, hash, license, hardware and memory checks.
- Optional external generation: manual prompt export by default; only authorized integrations can be enabled.
- Research mode: experiments and uncertain outputs visibly marked as experimental.

# 4. Required architecture

Keep the architecture modular and testable. A suggested Python package is acceptable if repository inspection supports it; do not migrate frameworks without evidence.

Suggested structure:

src/suno_music_maker/
  __init__.py
  cli.py
  models.py
  project_store.py
  compiler.py
  lyrics/
    __init__.py
    structure.py
    rhyme.py
    meter.py
    cadence.py
  theory/
    __init__.py
    keys.py
    scales.py
    chords.py
    progression.py
    transposition.py
  arrangement/
    __init__.py
    sections.py
    dynamics.py
    instrumentation.py
  audio/
    __init__.py
    inspect.py
    features.py
    musicnn.py
    loudness.py
  vocals/
    __init__.py
    consent.py
    calibration.py
    formants.py
    practice.py
  adapters/
    __init__.py
    versifier.py
    vocal_calibration.py
    blowtorch.py
    singerflow.py
    biggieflow.py
    tts.py
    oracle.py
    musicnn.py
  provenance/
    __init__.py
    audit.py
  export/
    __init__.py
    markdown.py
    json_export.py
    suno_fields.py
  ui/                     # only if chosen stack is justified
tests/
docs/
schemas/
.github/workflows/

Do not create empty placeholders for every suggested file. Implement modules only when they have meaningful behavior and tests.

# 5. Functional work packages

## SMM-02-A — Project data and persistence

Implement:
- Project create/open/rename/archive and version history.
- A versioned JSON schema with schema_version, project_id, title, timestamps, seed, concept, genre, mood, tempo, meter, key, vocal setup, instrumentation, arrangement, lyrics, exclusions, prompt exports, analysis references and provenance.
- Strict validation, migration path and forward-compatibility policy.
- Atomic writes: write temp file, fsync, replace; maintain recoverable prior version.
- SQLite or JSON persistence decision supported by a documented comparison. Never silently switch storage engines.
- Import/export size caps and path traversal protection.
- Project lock or safe concurrency behavior.

## SMM-02-B — Prompt compiler

Implement a deterministic compiler with distinct fields:
- Style / description
- Lyrics
- Exclude / negative constraints
- Optional arrangement notes
- Optional production brief

Rules:
- Preserve user lyrics exactly unless an explicit edit operation is requested.
- Distinguish hard constraints from stylistic suggestions.
- Deduplicate semantically identical instructions without dropping meaningful distinctions.
- Detect contradictions, invalid tempo ranges, incompatible meter/key syntax and empty required values.
- Do not invent hidden Suno parameters, undocumented syntax or claims about the generation model.
- Support concise, standard and expanded outputs with reproducible formatting.
- Explain each transformation and provide source-field provenance.
- Unit tests for determinism, Unicode, empty fields, long input, punctuation, duplicate constraints and conflict reporting.

## SMM-02-C — Lyrics and versification

Implement independently or through a licensed adapter:
- Song sections: intro, verse, pre-chorus, chorus, post-chorus, bridge, breakdown, outro.
- Rhyme families and rhyme-scheme annotations.
- Syllable estimates with confidence and dialect/word exceptions.
- Meter/stress estimates; never claim perfect scansion.
- Line length and singability diagnostics.
- Call-and-response, repetition, variation and hook placement.
- Rap bar, syllable, stress and timing annotations.
- Sung phrase length, vowel sustain and consonant onset guidance.
- User-controlled revision; never replace lyrics silently.
- Originality guardrails: do not generate requested copyrighted lyrics or close imitations of living artists. Offer high-level musical attributes rather than named-artist cloning.

## SMM-02-D — Music theory

Implement and test:
- Pitch-class and note parsing with enharmonic spellings.
- Major/minor scales and selected modes.
- Key signatures and transposition.
- Triads, seventh chords, inversions and roman numeral labels.
- Common progression templates with clear labels as suggestions, not rules.
- Time signatures, bar counts and tempo math.
- Chord-to-section mapping.
- Validation for malformed note names and unsupported scales.
- Property-based or table-driven tests for transposition round trips.

## SMM-02-E — Arrangement and production planning

Implement:
- Section map and bar counts.
- Energy curve and dynamic contour.
- Instrument role map (rhythm, bass, harmony, melody, texture, transition).
- Register and density checks.
- Intro/outro and transition notes.
- Production brief that separates recording, performance, arrangement and mix instructions.
- Explicitly label creative suggestions; do not claim generated audio has those properties until analyzed.

## SMM-02-F — Audio intake and analysis

Implement:
- File type and size validation; support PCM WAV first.
- Metadata: sample rate, channels, bit depth, duration, sample count, hash.
- Optional decoder adapters for other formats only when dependency and license are reviewed.
- Feature extraction with explicit version, parameters and confidence.
- Loudness/peak metrics with documented algorithms and test vectors.
- No audio upload, cloud transcription or remote inference by default.
- Avoid identifying performers, authors, rights holders or personal attributes from audio.

### MusicNN integration gate

The MSD MusicNN repository documents:
- 50 independent MSD tag logits;
- 96-bin log-mel input;
- 16 kHz mono preprocessing target;
- approximately 3-second patches;
- a documented checkpoint SHA-256 above.

Implement these gates in order:
1. Verify checkpoint bytes against the expected SHA-256.
2. Inspect the checkpoint as an untrusted artifact; never use unrestricted pickle.
3. Load only with a supported tensor-only/weights-only API. If the installed framework cannot enforce safe loading, fail closed.
4. Validate exact expected state-dict key count, names and tensor shapes against the selected architecture source.
5. Confirm the model implementation license and upstream weight license.
6. Implement the exact preprocessing contract with pinned parameters and deterministic test fixtures.
7. Run a forward pass on fixed known input.
8. Compare intermediate tensors and logits against an upstream reference using a documented tolerance.
9. Evaluate on a legally usable labelled holdout set; report macro ROC-AUC and PR-AUC across all 50 labels.
10. Measure FP32/FP16 drift and per-tag calibration. Do not claim the paper's reported metrics without reproducing the evaluation.

If checkpoint bytes are unavailable, mark runtime loading NOT RUN and keep the model adapter disabled. A hash in a README is not a checkpoint.

## SMM-02-G — Vocal practice and calibration

Implement safe, user-controlled workflows:
- Microphone/audio input only after explicit permission.
- Local-only pitch and formant analysis.
- Visual confidence and known failure ranges.
- Practice notes, vowel chart and phrase timing.
- DSP calibration only when an explicit input file and output path are selected.
- Preserve F0/onset timing where the selected algorithm claims to do so; test numerically.
- Do not perform voice identity cloning, impersonation, enrollment or generation of a real person's voice.
- Any future voice model workflow requires documented informed consent, liveness/anti-replay, revocation, permitted-use checks and a separate security review. This PR does not implement cloning.

## SMM-02-H — TTS and synthesis adapters

- Baseline synthetic voice is clearly labelled synthetic and must not impersonate a real person.
- XTTS and all external models remain optional with separate license and weights checks.
- HarmoniaCodec stays disabled until trained weights, hash, interface compatibility, objective quality report and end-to-end tests pass.
- Do not represent Oracle/MagneticOracle experiments as production-grade synthesis.
- Keep model execution isolated from project persistence and prompt compilation.
- Provide timeouts, memory caps, cancellation and safe temp-file cleanup.

## SMM-02-I — Consent, provenance and audit

- Consent is an explicit state machine, not a checkbox buried in UI.
- Deny by default when consent is absent, expired, revoked or does not cover the requested use.
- Never store raw audio or lyrics in the audit log by default.
- Hash inputs, model identity, model-weight digest, configuration, seed, code version and output artifact.
- Record timestamps and adapter version.
- Tamper-evidence must be tested. Do not borrow protected BSAA or seeded-humanisation protocols from generative-systems.
- Provide export/delete controls and explain what cannot be deleted from third-party backups.

## SMM-02-J — User interface

If a UI is built, include:
- Dashboard and recent projects
- Song brief / New Project
- Lyrics Studio
- Cadence and vocal practice
- Music Theory
- Arrangement timeline
- Audio Analysis
- Model & Adapter Manager
- Prompt Studio
- Project Library
- Export Center
- Settings, licensing and privacy

UI rules:
- No deceptive online indicators.
- Display offline/online state accurately.
- Show model license, hash and readiness state.
- Show unsupported or unverified features as disabled, not silently simulated.
- Preserve unsaved work and support undo/version restore.
- Keyboard navigation and accessible labels.

## SMM-02-K — Export

Provide:
- JSON project export and schema version.
- Markdown production brief.
- Plain text prompt fields for manual paste.
- Lyrics-only export.
- Arrangement chart.
- Audio analysis report.
- Provenance manifest.
- Optional ZIP bundle that excludes the restricted target pack and any unlicensed assets.

# 6. Adapter contract

Every adapter must implement an explicit contract similar to:

    class Adapter:
        adapter_id: str
        version: str
        capabilities: tuple[str, ...]
        license_status: str
        readiness: str

        def inspect(self) -> dict: ...
        def validate(self, request) -> list[str]: ...
        def execute(self, request, cancel_token=None): ...

Use typed protocols/dataclasses in real code. Adapters must be lazy-loaded, optional, bounded and testable. Do not import heavy ML frameworks at application startup. No adapter may claim ready merely because a Python module imports.

Readiness states:
- unavailable
- discovered
- license_blocked
- dependency_missing
- model_missing
- hash_mismatch
- structurally_verified
- runtime_verified
- benchmarked
- production_approved

A state transition must cite its evidence. Never skip states.

# 7. Security and reliability

- Validate all user input and JSON schemas.
- Treat all imported project files, checkpoints, model metadata, prompts and source-repository content as untrusted data.
- No pickle fallback, arbitrary code execution, shell injection, path traversal or symlink escape.
- Restrict checkpoint file size and tensor dimensions before allocating large memory.
- Avoid logging secrets, raw lyrics, audio or voice data.
- Store local secrets only through OS keychain when necessary; no plaintext .env committed.
- Pin and audit dependencies; produce an SBOM and license inventory.
- Add reproducible test fixtures generated by the project; do not include copyrighted samples.
- Ensure failures are actionable and do not corrupt project files.

# 8. CI and validation matrix

Required jobs:
- Supported Python versions (minimum and current stable).
- Unit tests.
- Type checking and linting if selected and pinned.
- Package build and installation smoke test.
- CLI smoke tests.
- JSON schema validation.
- Security/dependency audit.
- License and attribution checks.
- Offline test proving no network access is required for core features.
- Platform-specific checks where supported.

Required test groups:
- Project schema and migrations.
- Compiler determinism and conflict handling.
- Lyrics/cadence and meter limitations.
- Theory invariants and transposition.
- Arrangement validation.
- Audio metadata and malformed-file handling.
- Checkpoint hash mismatch, symlink rejection, safe loading, invalid state dict.
- Consent denial/revocation.
- Provenance tamper detection.
- Export/import round trip.
- CLI exit codes and error messages.
- Cancellation, timeout and memory limits for model adapters.

For every test command, record exact command, exit code and concise output. If not run, say NOT RUN. A successful structural test does not imply model inference. A successful synthetic test does not imply real-audio quality.

# 9. Phased execution plan

**Phase 0 — Reconfirm truth**
- Fetch main SHA and complete target tree.
- Inspect open PRs and CI.
- Inspect all 11 source repository trees, licenses, notices and exact files intended for adapters.
- Confirm target pack boundary.
- Produce source-to-capability matrix with evidence.

**Phase 1 — Foundation**
- Stabilize schema, persistence, compiler, CLI, export and audit.
- Add clean-install tests.
- Keep core dependency-free where possible.

**Phase 2 — Lyrics and theory**
- Implement lyrics structure, rhyme/cadence/meter diagnostics and theory engine.
- Add test vectors and confidence labels.

**Phase 3 — Arrangement**
- Implement section planning, energy/density and instrumentation roles.
- Connect to compiler without losing field provenance.

**Phase 4 — Audio**
- Implement safe audio intake and metadata/features.
- Complete MusicNN verification gate or leave disabled with precise reason.
- Never substitute synthetic audio tests for real-audio benchmark.

**Phase 5 — Vocal tools**
- Integrate practice and calibration adapters only after interface/license/tests.
- Enforce consent and no-identity-cloning boundaries.

**Phase 6 — TTS/renderer**
- Evaluate baseline TTS and Oracle renderer independently.
- Keep Harmonia and all model-weight paths disabled until their gates pass.

**Phase 7 — UI and usability**
- Build the selected UI only after core contracts stabilize.
- Test offline and accessibility behavior.

**Phase 8 — Security and release**
- Run full CI, dependency/license audit, SBOM and reproducibility checks.
- Produce user documentation and migration guide.
- Create PR; do not merge.

# 10. Required code deliverables

The next PR must include real, tested code for the completed phases, not merely the proposed directory tree. At minimum:
- Versioned project schema and migration tests.
- Project storage with atomic save/restore.
- Compiler with deterministic output and field-level validation.
- Lyrics/cadence and music theory implementations with tests.
- Arrangement engine with validation.
- Audio inspection and feature pipeline with documented algorithms.
- MusicNN adapter readiness state machine and fail-closed checkpoint handling.
- Vocal adapter contract and consent gate.
- Exporters and provenance manifest.
- CLI and/or UI that exercises the implemented flows.
- CI workflow, dependency lock, license inventory, SBOM and documentation.

A module is not accepted when it only contains TODOs, NotImplementedError, hard-coded fake data, mocked successful results, or placeholder return values.

# 11. Example usage contract

The current SMM-01 API is the starting point:

    from suno_music_maker import ProjectSpec, compile_prompt

    project = ProjectSpec(
        title="Midnight Train",
        concept="A hopeful late-night journey",
        genre="soul",
        mood="warm and reflective",
        bpm=92,
        key="A minor",
        time_signature="4/4",
        vocal="lead vocal",
        instruments=("piano", "bass", "live drums"),
        lyrics="[Verse 1]\nOriginal lyrics written by the user.",
        seed=42,
    )
    bundle = compile_prompt(project)
    print(bundle.style)
    print(bundle.lyrics)
    print(bundle.exclude)

Maintain backward compatibility or provide explicit schema/API migrations. The current implementation is a foundation, not a claim that SMM-02 requirements are already satisfied.

# 12. PR and delivery rules

- Branch: suno-music-maker/smm-02-complete-workbench (or a collision-safe name).
- Base: current main SHA at execution time.
- PR title: SMM-02: Complete Offline-First Music Creation Workbench.
- PR body must include scope, architecture, source repository matrix, licensing decisions, files changed, commands run, exact results, NOT RUN list, limitations, security review and rollback instructions.
- Include CI run IDs and head SHA.
- Do not merge. Do not enable auto-merge.
- Do not claim all 11 source systems are integrated unless each adapter has runtime evidence.
- If a license or technical gate fails, leave that integration disabled and continue safe independent work.

# 13. Final acceptance checklist

- [ ] Main untouched; feature branch created from recorded base SHA.
- [ ] All source repositories rechecked at pinned commit SHAs.
- [ ] Source boundaries and license/NOTICE obligations recorded.
- [ ] Target personal-use pack unchanged and not bundled.
- [ ] App installs cleanly and works offline.
- [ ] Project create/save/restore/version/export works.
- [ ] Prompt compiler deterministic and preserves user lyrics.
- [ ] Lyrics, cadence, meter and theory functions tested.
- [ ] Arrangement engine validated.
- [ ] Audio file handling safe and bounded.
- [ ] MusicNN checkpoint hash and safe loading verified; otherwise adapter disabled.
- [ ] Real-audio reference comparison and benchmark results recorded; otherwise explicitly NOT RUN.
- [ ] Vocal consent gates tested; no identity cloning is enabled.
- [ ] TTS/Harmonia/Oracle claims match actual evidence.
- [ ] Provenance hashes and tamper tests pass.
- [ ] CI green with run IDs; no missing required jobs.
- [ ] Dependencies, licenses, SBOM and security checks reviewed.
- [ ] Docs and migration guide complete.
- [ ] PR opened and left unmerged.
- [ ] Final report records branch, base/head SHA, PR URL, CI run IDs, exact commands/results and all NOT RUN items.

**End state:** a genuinely useful, auditable, offline-first music-production application with clear boundaries between lyrics, theory, arrangement, audio analysis, vocal practice, model inference and manual Suno prompt export. Do not claim more than the evidence proves.
