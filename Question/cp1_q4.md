
# Q4: Classify the Angle Between Two Vectors (Vector Angle Classification)

This program reads the coordinates of three points in a 2D plane: (x1, y1), (x2, y2), and (x3, y3).

It classifies the angle formed at point (x1, y1) between the following vectors:

- $v1 = (x2 - x1, y2 - y1) = (a, b)$
- $v2 = (x3 - x1, y3 - y1) = (c, d)$

---

## Formulas

1. **Dot Product:**

   $$
   v1 \cdot v2 = a \times c + b \times d
   $$

2. **Length of Vector:**

   $$
   ||v1|| = \sqrt{a^2 + b^2}
   $$

   $$
   ||v2|| = \sqrt{c^2 + d^2}
   $$

3. **Cosine of the Angle:**

   $$
   \cos \theta = \frac{v1 \cdot v2}{||v1|| \cdot ||v2||}
   $$

---

## Angle Classification Criteria

- If $\cos \theta > 0$, classify the angle as **ACUTE**.
- If $\cos \theta = 0$, classify the angle as **RIGHT**.
- If $\cos \theta < 0$, classify the angle as **OBTUSE**.

---

## Input Format

Read six real numbers, one per line, in the following order:

- x1
- y1
- x2
- y2
- x3
- y3

## Output Format

1. Display the value of $\cos(\theta)$ rounded to 2 decimal places using `round(c, 2)`.
2. Display the angle classification (`ACUTE`, `RIGHT`, or `OBTUSE`).

---

## Expected Input/Output

| Input | Output |
|---|---|
| `0`<br/>`0`<br/>`1`<br/>`0`<br/>`0`<br/>`1` | `0.0`<br/>`RIGHT` |
| `0`<br/>`0`<br/>`1`<br/>`0`<br/>`1`<br/>`1` | `0.71`<br/>`ACUTE` |
| `0`<br/>`0`<br/>`-1`<br/>`0`<br/>`1`<br/>`1` | `-0.71`<br/>`OBTUSE` |
| `2`<br/>`2`<br/>`5`<br/>`6`<br/>`-2`<br/>`5` | `0.0`<br/>`RIGHT` |
| `0`<br/>`0`<br/>`2`<br/>`0`<br/>`5`<br/>`0` | `1.0`<br/>`ACUTE` |

---

### Explanation of Sample 4

- The point of interest is (x1, y1) = (2, 2).
- The second point is (x2, y2) = (5, 6).
- The third point is (x3, y3) = (-2, 5).

**1. Construct the vectors**

$$
v1 = (x2 - x1, y2 - y1) = (5 - 2, 6 - 2) = (3, 4)
$$

$$
v2 = (x3 - x1, y3 - y1) = (-2 - 2, 5 - 2) = (-4, 3)
$$

**2. Calculate the dot product**

$$
\begin{aligned}
v1 \cdot v2 &= (3)(-4) + (4)(3) \\
&= -12 + 12 \\
&= 0
\end{aligned}
$$

**3. Calculate the vector lengths**

$$
||v1|| = \sqrt{3^2 + 4^2} = \sqrt{9 + 16} = 5
$$

$$
||v2|| = \sqrt{(-4)^2 + 3^2} = \sqrt{16 + 9} = 5
$$

**4. Calculate $\cos \theta$**

$$
\begin{aligned}
\cos \theta &= \frac{v1 \cdot v2}{||v1|| \cdot ||v2||} \\
&= \frac{0}{5 \times 5} \\
&= 0.0
\end{aligned}
$$
