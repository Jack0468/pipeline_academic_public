



# ABCD1003 handbook

**Find it:** **A-Z index \lookupnum{\figpage{3}}** · slide figures \lookupnum{\figpage{1}} · worked examples \lookupnum{\wepage{1}} · concepts \lookuppage{gl29}. "(L3 p.12)" = lecture 3, slide 12; "(Notes p.N)" = page N of the unit's reference notes.

*† = textbook formula, not on the lecture slides.*

## Lookup {#gl6}
| Asked for | Go to |
|---|---|
| settling time of a second-order system \glmark{9} | 2. Second-order response \lookuppage{gl19} |
| gain margin from a Bode plot \glmark{10} | 3. Frequency response \lookuppage{gl26} |
| Multiple-choice concepts (definitions, A to Z by topic) | Concepts \lookuppage{gl29} |
| Slide figures (every cited slide, by section) | Figures \lookupnum{\figpage{1}} |
| Index (A to Z: terms, names, symbols) | Index \lookupnum{\figpage{3}} |

## 1. Root locus (L3) {#gl12}

\glfigs{3}{4}

\glmark{13}**Use when:** a gain varies and you need the closed-loop poles.
- \glmark{14}Start at the open-loop poles, end at the zeros recall L3.

\glmark{15}\fitmath{K = -\frac{1}{G(s)H(s)}}   *(unitless)*
> \glmark{16}**Trap:** The locus is symmetric about the real axis; don't draw it on one side only.


## 2. Second-order response (L5) {#gl19}

\glwe{WE1 p.~\wepage{5}, WE2 p.~\wepage{9}}
1. \glmark{20}Find $\zeta$ and $\omega_n$ from the characteristic equation.
2. \glmark{21}$t_s \approx 4/(\zeta\omega_n)$ with $\mathrm{}\mu\mathrm{s}$ resolution ($\mu$)
| Quantity | Formula |
|---|---|
| Overshoot \glmark{24} | $e^{-\zeta\pi/\sqrt{1-\zeta^2}}$ |

## 3. Frequency response (L8) † {#gl26}

\glfigs{7}{7}

\glmark{27}**Steps:** read the phase crossover, then the gain there.

## Concepts {#gl29}
- \glmark{30}**Phase margin:** the extra phase lag before instability.