# A replication in numbers

**Did a higher minimum wage raise employment?** Card and Krueger surveyed fast-food restaurants in New Jersey and eastern Pennsylvania before and after the 1992 increase. [Table 3, row 3](https://davidcard.berkeley.edu/papers/min-wage-ff-nj.pdf#page=10) reports a relative gain of **2.76 full-time equivalents (FTEs) per store**.

Using the [public survey archive](https://davidcard.berkeley.edu/data_sets.html), the project's [replication script](../tools/dev/card_krueger.py) reconstructs the calculation from the available stores in each wave.

| Mean FTEs per store | Before | After | Change |
|:--|--:|--:|--:|
| New Jersey | 20.4394 | 21.0274 | +0.5880 |
| Eastern Pennsylvania | 23.3312 | 21.1656 | −2.1656 |
| **Difference in changes** | | | **+2.7536** |

The estimate is close to the printed number. **Most of the gap comes from the fall in Pennsylvania.** That makes the choice of comparison group central to the interpretation.

- **Magnitude.** Across eight sample and employment definitions, estimates range from **+2.33 to +3.01** FTEs per store. Two of the eight approximate 95% intervals clustered by store include zero.
- **Identification.** Suppose New Jersey would have outgrown Pennsylvania by δ FTEs per store even without the policy. The adjusted estimate is `2.7536 − δ`. A gap above **1.7536** takes it below one FTE. Above **2.7536**, the sign flips.
- **Next test.** Earlier payroll records could help estimate that trend gap. Two survey waves cannot establish it, and clustering by store misses shocks shared across a state.

<details>
<summary><strong>Reproduce the calculation without a model</strong></summary>

After installing from source, run this from the repository root.

```bash
python tools/dev/card_krueger.py
```

The first run downloads the [survey ZIP](https://davidcard.berkeley.edu/data_sets/njmin.zip). Later runs can use the cached archive. See `dist/real-audit/card/RESULT.md` and `summary.json` in the same directory.

The main calculation uses 794 store observations from 410 stores. The balanced panel has 384 stores. The archive's README refers to Chapter 2 of *Myth and Measurement*. We could not establish whether the published table used this exact release. The one-FTE cutoff is illustrative. This is a deterministic calculation. It does not measure a model's ability to detect misconduct.

</details>
