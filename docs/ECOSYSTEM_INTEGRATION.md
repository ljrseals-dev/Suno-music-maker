# Music Maker Ecosystem Integration Map

Status: static repository inspection on 2026-12-20. This is an inventory, not evidence that the upstream projects were built or runtime-tested together.

## Integration boundary

Suno-music-maker is the only repository changed in this milestone. All source repositories remain independent. No submodules, source vendoring, model copying, generated-audio copying, or upstream repository changes are included.

## Repositories and verified boundaries

| Repository | Observed capability from README/tree | Integration treatment |
|---|---|---|
| [generative-systems](https://github.com/ljrseals-dev/generative-systems) | Constrained generation research, Markov/quantization papers, vocal placement and seeded-humanisation research | Research reference only. README explicitly reserves BSAA and seeded-humanisation protocols; do not reproduce protected protocols or text. |
| [Vocal-Calibration](https://github.com/ljrseals-dev/Vocal-Calibration) | Offline DSP post-processing for singing/rap; VCL/MVCP, adapters and smoke tests | Optional external DSP adapter candidate. MIT and NOTICE must accompany any later copied code; patent draft and third-party model terms need separate review. |
| [business-plan](https://github.com/ljrseals-dev/business-plan) | Local-first signal design, deterministic DSP and semantic prompt compiler, business/financial docs | Architecture reference. Apache-2.0 applies to licensed code; do not import business-plan text, financial material or assumptions as product facts. |
| [upgraded-waffle](https://github.com/ljrseals-dev/upgraded-waffle) | ElevenX drop-in TTS baseline, codec interface and reserved Harmonia slot | Optional TTS adapter candidate. Harmonia is explicitly not production-ready; baseline/fallback only after independent tests. |
| [oracle](https://github.com/ljrseals-dev/oracle) | Magnetic clavichord renderer and neural-control experiments | Research/renderer candidate only. README says full rendering, musical quality and generalization remain open. |
| [StackAlign-Music-Research](https://github.com/ljrseals-dev/StackAlign-Music-Research) | Defensive architecture manual for local audio/AI systems | Design reference only; README says static review and runtime clearance pending. |
| [the-versifier](https://github.com/ljrseals-dev/the-versifier) | Deterministic offline verse engine with rhyme/register/form modes | Optional lyrics adapter candidate. MIT license; preserve attribution if ever vendored. |
| [blowtorch](https://github.com/ljrseals-dev/blowtorch) | Browser-based lyric craft, consonant timing, gospel-run and formant tools | Optional browser integration candidate. MIT license; retain consent, style-reference and accuracy limitations. |
| [BiggieFlow](https://github.com/ljrseals-dev/BiggieFlow) | Rap cadence vector, consent gate, cost-capped search | Optional cadence/consent adapter candidate. MIT license; no TTS model, tokenizer, vocoder or pretrained weights are present. |
| [singerflow](https://github.com/ljrseals-dev/singerflow) | Browser singing practice, formant and pitch tools, run guide | Optional browser integration candidate. MIT license; respect high-pitch estimation limits and no-identity-synthesis boundary. |
| [MSD_musicnn_optimized](https://github.com/ljrseals-dev/MSD_musicnn_optimized) | FP16 MusicNN MSD checkpoint, loader and structural key checker | Optional audio-tagging model. Checkpoint hash is documented; forward-pass parity and task-level evaluation are unverified. Upstream musicnn code/weights terms need separate verification. |

## Implemented in this milestone

The src/suno_music_maker package adds a dependency-free core: validated ProjectSpec data; deterministic Style/Lyrics/Exclude compilation; spelling-based lyric diagnostics marked low-confidence; note, scale, triad and transposition helpers; section/bar/energy arrangement validation; atomic JSON project save/load; PCM WAV metadata inspection without upload; SHA-256 checkpoint verification and weights-only PyTorch loading; append-only local hash audit records that do not persist lyrics, prompts or audio; and CLI commands for compilation, WAV inspection and checkpoint verification.

The checkpoint helper checks the README's expected digest before calling torch.load(weights_only=True). It deliberately refuses unrestricted pickle fallback. A matching checksum proves file identity only, not architecture correctness, output parity or tag accuracy.

## Licensing and provenance gate

The production pack in pack/ is explicitly personal/non-commercial and non-redistributable. It remains untouched and is not imported by the new package. The new compiler is independently authored and does not read or bundle that pack.

MIT/Apache license files do not automatically clear third-party model weights, data, trademarks, patent claims, documentation, or README-specific restrictions. The generative-systems README specifically reserves named protocols despite its repository license file; treat those protocols as excluded pending written clarification. Do not redistribute the MSD upstream model implementation or checkpoint until upstream code/weight terms are verified.

## NOT RUN / not integrated

No cross-repository runtime imports or vendored source; no live Suno API, browser automation, scraping or account automation; no voice identity cloning/enrollment; no TTS weights or production Harmonia codec; no MusicNN forward pass, upstream parity, labelled MSD benchmark or FP16 drift evaluation; no GPU, browser microphone, full audio rendering or platform installer validation. No upstream repository has been executed in the target environment.
