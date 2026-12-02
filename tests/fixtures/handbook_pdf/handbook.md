---
unit: ABCD1003
type: handbook
---
# ABCD1003 handbook

## Lookup
| Asked for | Go to |
|---|---|
| settling time of a second-order system | 2. Second-order response |
| gain margin from a Bode plot | 3. Frequency response |

## 1. Root locus (L3)
**Use when:** a gain varies; closed-loop poles.
- Start at the open-loop poles, end at the zeros (L3 p.2).
- Breakaway points lie on the real axis (L3 p.3).
$$K = -\frac{1}{G(s)H(s)}$$ (unitless)
> [!trap] The locus is symmetric about the real axis; draw both halves.

## 2. Second-order response (L5)
1. Find $\zeta$ and $\omega_n$ from the characteristic equation (L5 p.2).
2. $t_s \approx 4/(\zeta\omega_n)$ for the 2% band.

| Quantity | Formula |
|---|---|
| Overshoot | $e^{-\zeta\pi/\sqrt{1-\zeta^2}}$ |

## 3. Frequency response (L8)
**Steps:** read the phase crossover, then the gain there. The Nyquist criterion counts encirclements.

## Concepts
| Term | Meaning |
|---|---|
| Phase margin ($\phi_m$) | extra phase lag before instability |
| Damping ratio | how quickly oscillation dies out |

## Index phrases
| Phrase | Go to |
|---|---|
| poles moving with gain | 1. Root locus |
