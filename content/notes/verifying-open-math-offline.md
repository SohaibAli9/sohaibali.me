---
title: Verifying open math and quantum bounds offline
date: 2026-12-17
slug: verifying-open-math-offline
tags: [research, lean4, qaoa]
summary: Why every proof or benchmark I publish ships a one-command offline verifier and malicious-input controls.
---

When an argument mixes computer search with analytic bounds, prose alone is not enough to earn trust. The fastest way to make a result useful to someone else is to make it cheap to try to break.

Across my recent math and quantum work, I settled on three rules:

1. **Zero trusted black boxes in the core check.** For [Open Quantum Problems A59](https://github.com/SohaibAli9/a59-qaoa-finite-size), the finite-size certificates run on 320-bit outward-rounded rational interval arithmetic using only the Python standard library. For [Kourovka 20.52 and Lillo-Rosas 6.9](https://github.com/SohaibAli9/math-research), the full proofs compile in the Lean 4 kernel with zero `sorry`, zero `native_decide`, and standard axioms only.
2. **Test the verifier against deliberate lies.** The A59 repository includes 1,092 malicious-certificate controls (flipped signs, widened brackets, broken endpoints) that the verifier must reject before passing.
3. **State the exact boundary of what is proved.** Partial progress is still progress when its boundary is crisp: A59 covers depth `p = 1` for `q = 3..20` (all `n >= 1`) and `n >= 622080 q^3` for every `q >= 3`, leaving `q >= 21` below the tail and all `p >= 2` open.

The same discipline carries straight over from production AI work: if a verifier cannot catch a planted error, you do not have a verifier.
