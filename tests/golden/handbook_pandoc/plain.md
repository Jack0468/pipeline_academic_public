



# ABCD1003 handbook

*† = textbook formula, not on the lecture slides.*

## Lookup
| Asked for | Go to |
|---|---|
| settling time of a second-order system | 2. Second-order response |
| gain margin from a Bode plot | 3. Frequency response |

## 1. Root locus (L3)

**Use when:** a gain varies and you need the closed-loop poles.
- Start at the open-loop poles, end at the zeros recall L3.

\fitmath{K = -\frac{1}{G(s)H(s)}}   *(unitless)*
> **Trap:** The locus is symmetric about the real axis; don't draw it on one side only.


## 2. Second-order response (L5)
1. Find $\zeta$ and $\omega_n$ from the characteristic equation.
2. $t_s \approx 4/(\zeta\omega_n)$ with $\mathrm{}\mu\mathrm{s}$ resolution ($\mu$)
| Quantity | Formula |
|---|---|
| Overshoot | $e^{-\zeta\pi/\sqrt{1-\zeta^2}}$ |

## 3. Frequency response (L8) †

**Steps:** read the phase crossover, then the gain there.

## Concepts
- **Phase margin:** the extra phase lag before instability.