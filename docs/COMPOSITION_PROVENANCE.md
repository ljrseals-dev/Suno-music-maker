# Integration provenance and license decisions

Repository reconnaissance was performed against the following default-branch
heads on 2026-12-20:

| Repository | Observed head | License / rights finding | Decision |
|---|---|---|---|
| ljrseals-dev/Markov | 66a3fa39adcaa3a396159b1a0461907ac3056c56 | LICENSE is MIT for software; README identifies the manuscript as all-rights-reserved | Research framing only; manuscript text is not copied |
| ljrseals-dev/midi-markov | 3d1f24fb047ee53899e660e318370836bd207037 | MIT | Macro/micro hierarchy treated as research concept; service dependencies not imported |
| ljrseals-dev/R-B-Neo-Soul-Markov-Generator | 282a72b276c9cd56de2a64aefafd1bebd0bf2da8 | MIT | Style concepts reviewed; synthetic seed and scorer are not treated as evidence of trained style quality |
| ljrseals-dev/endless-engine | 9984f041fe3341102871755c278a0ff5ff435ee2 | MIT (repository LICENSE; copyright notice retained) | MIT permits reuse subject to retaining the copyright and permission notice; this tranche independently implements Tick/seed concepts and does not vendor upstream source |
| ljrseals-dev/markov-music | dc2d6eab28c619297279c5713903757a87dbd538 | MIT | Mathematical concepts reviewed; this package uses an independently authored interface |
| ljrseals-dev/gm-helpers | 9ed099326b4d9950cd3d9d09a422412e08279ad8 | MIT | Theory/rhythm/MIDI catalogue reviewed; no wholesale vendoring |

The primary repository's existing production pack remains subject to its own
personal-use, non-commercial and non-redistribution terms and is not touched.

This is an initial source, manifest and license reconnaissance, not a claim
that every file, historical commit, embedded asset, or third-party dependency
in all six repositories has received a complete legal audit. The source-code
reuse decision is conservative: this implementation is independently authored
and uses only generalized engineering concepts.
