# Experiment readout (M4): free night delivery vs control

Reproduce: `python scripts/build.py`, then `python scripts/m4_experiment.py`.

## Verdict

Free delivery raised night orders by 14.9% over 8 weeks, but the lift faded to zero by week 8 and night contribution per customer in the free group was 31% lower. The data does not support keeping the waiver as it is.

## Method

- **Unit:** customer, because customers were randomised. All assigned customers count, including those with no orders (intent-to-treat).
- **Window:** 8 weeks since launch (28 Sep to 22 Nov 2026). Delivered orders only; refunds excluded.
- **What was waived:** the ₹25 night delivery fee. Night orders paid ₹25 in control and ₹0 in free delivery. Day orders paid ₹15 in both.
- **Tests:** difference in means with Welch standard errors; AOV clustered by customer (delta method); Holm correction across 9 metrics; bootstrap check on contribution.

## Randomisation

| Check | free_delivery | control | p |
|---|---:|---:|---:|
| Customers | 21,098 | 20,902 | 0.34 (sample ratio) |
| Pre-launch orders per customer | 3.408 | 3.414 | 0.83 |
| Pre-launch GMV per customer (₹) | 1,961.78 | 1,972.91 | 0.53 |
| Active before launch | 86.8% | 85.8% | **0.002** |
| Days since signup | 253.6 | 256.6 | **0.009** |

City mix is balanced (all p > 0.18). Two checks differ slightly (standardised differences of about 0.03 or less). Adjusting for all pre-launch variables and city does not change the conclusions (see Sensitivity).

## Effects (per assigned customer, 8 weeks)

| Metric | free_delivery | control | Difference (95% CI) | Lift | p | p (Holm) |
|---|---:|---:|---|---:|---:|---:|
| Night conversion | 21.53% | 21.18% | +0.35 pts (−0.43 to +1.14) | +1.7% | 0.38 | 1.0 |
| Night orders | 0.747 | 0.650 | +0.097 (+0.067 to +0.126) | +14.9% | <0.001 | <0.001 |
| Day orders | 3.454 | 3.421 | +0.033 (−0.026 to +0.091) | +1.0% | 0.28 | 1.0 |
| All orders | 4.201 | 4.071 | +0.129 (+0.064 to +0.195) | +3.2% | <0.001 | <0.001 |
| Night AOV (₹) | 475.54 | 474.54 | +0.99 (−4.21 to +6.19) | +0.2% | 0.71 | 1.0 |
| AOV, all orders (₹) | 558.59 | 558.15 | +0.44 (−2.13 to +3.01) | +0.1% | 0.74 | 1.0 |
| Night contribution before store cost (₹) | 27.82 | 40.30 | −12.48 (−14.16 to −10.80) | −31.0% | <0.001 | <0.001 |
| Total contribution before store cost, night + day (₹) | 364.37 | 371.84 | −7.47 (−13.77 to −1.16) | −2.0% | 0.020 | 0.10 |
| Total contribution after store cost (₹) | 311.97 | 326.13 | −14.16 (−20.39 to −7.93) | −4.3% | <0.001 | <0.001 |

**Night margin bridge (per assigned customer).** −₹12.48 = −₹16.08 from lower margin on the night orders customers would have placed anyway (the waived fee), plus ₹3.60 from the extra orders. The night-only figure was added after the first pass; it isolates the orders the waiver applies to. The total (−₹7.47) is smaller because day contribution was about ₹5 higher in the free group, a difference that fits with the small, non-significant rise in day orders.

**Which margin to trust.** The store cost is fixed, so free delivery does not change what Zippto pays. Allocating it per order moves more of it onto the arm that orders more. The **before store cost** figures are the better estimate of the money lost: ₹12.48 per assigned customer on night orders over 8 weeks, or ₹7.47 counting day orders too. The night figure is strong evidence; the night + day figure is weak and does not pass the Holm correction (0.10).

## Novelty effect

Night orders per assigned customer, by week since launch:

| Week | free_delivery | control | Lift |
|---:|---:|---:|---:|
| 1 | 0.108 | 0.079 | +36.6% |
| 2 | 0.100 | 0.079 | +27.2% |
| 3 | 0.095 | 0.085 | +12.0% |
| 4 | 0.090 | 0.079 | +14.4% |
| 5 | 0.088 | 0.080 | +10.2% |
| 6 | 0.092 | 0.082 | +12.5% |
| 7 | 0.088 | 0.082 | +7.5% |
| 8 | 0.084 | 0.084 | 0.0% |

The extra orders per customer fell from +0.025 a week (weeks 1–2) to +0.003 (weeks 7–8), a change of −0.022 (95% CI −0.028 to −0.017). Control stayed roughly flat, so the decline is in the free group. The 8-week average of +14.9% overstates the lasting effect.

## Sensitivity (regression adjusted for pre-launch variables and city)

| Metric | Adjusted difference (95% CI) | p |
|---|---|---:|
| Night conversion | +0.35 pts (−0.43 to +1.14) | 0.38 |
| Night orders | +0.097 (+0.067 to +0.127) | <0.001 |
| Day orders | +0.036 (−0.009 to +0.082) | 0.12 |
| All orders | +0.133 (+0.079 to +0.187) | <0.001 |
| Night contribution before store cost (₹) | −12.49 (−14.17 to −10.81) | <0.001 |
| Total contribution before store cost (₹) | −7.13 (−12.30 to −1.95) | 0.007 |
| Total contribution after store cost (₹) | −14.07 (−19.15 to −8.99) | <0.001 |

## Could this result be wrong?

- **Imbalance:** the groups differ slightly in prior activity and signup age. Adjustment did not change the direction or size of the effects.
- **Short window:** 8 weeks cannot show a long-term habit. The downward trend points against one, but it is only 8 points.
- **Shared stores and riders:** both arms use the same capacity, so one group's orders could affect the other's delivery experience. Not tested.
- **Calendar effects:** festivals or paydays hit both arms, but could change how much the waiver matters in a given week.
- **Not analysed:** effects by city or customer segment.
