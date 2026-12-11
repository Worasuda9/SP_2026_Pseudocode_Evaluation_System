
## Q3: Calculate the Weather Index

Write a program in **Python** that reads three values:

1. Temperature (°C): $t$
2. Relative humidity (%): $h$
3. Wind speed (km/h): $w$

Then calculate a simple weather index using the following formula:

$$
\text{index} = t + \frac{h}{10} - \frac{w}{5}
$$

---

### Output

- First line: Display the weather index rounded to 1 decimal place using `round(index, 1)`.
- Second line: Display the weather category according to the criteria below.

| Index Range | Weather Category |
|:-----------:|:----------------:|
| index < 20 | COLD |
| 20 ≤ index < 25 | COOL |
| 25 ≤ index < 30 | WARM |
| 30 ≤ index < 35 | HOT |
| index ≥ 35 | EXTREME HEAT |

---

### Input

Read three real numbers in the following order:

- $t$
- $h$
- $w$

### Output

Display two lines:

1. The index value rounded to 1 decimal place using `round(index, 1)`.
2. The weather category (`COLD`, `COOL`, `WARM`, `HOT`, or `EXTREME HEAT`).

---

### Sample Input/Output

| Input | Output |
|---|---|
| `15`<br/>`20`<br/>`10` | `15.0`<br/>`COLD` |
| `22`<br/>`30`<br/>`5` | `24.0`<br/>`COOL` |
| `35`<br/>`0`<br/>`0` | `35.0`<br/>`EXTREME HEAT` |
| `28`<br/>`80`<br/>`20` | `32.0`<br/>`HOT` |
| `18`<br/>`90`<br/>`0` | `27.0`<br/>`WARM` |

---
