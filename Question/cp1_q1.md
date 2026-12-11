
## Q1: Modular Exponentiation Encryption (Mini-RSA Encryption)

Write a program in **Python** to encrypt an integer message `m` using the modular exponentiation formula:

$$
c = (m^k) \mod{n}
$$

Use the following constants:
- $n = 77$
- $k = 13$

---

### Input

Read one integer, `m` ($0 \leq m < n$).

*Note: Assume that the input will always satisfy the given constraints.*

### Output

Display the encrypted result.

---

### Sample Input/Output

| Input | Output |
|:-----:|:------:|
|   1   |   1    |
|   2   |   30   |
|   3   |   38   |
|   4   |   53   |
|   5   |   26   |

### Explanation of Sample 2

When 2 is raised to the power of 13, the result is 8,192. When 8,192 is divided by 77, the remainder is 30.

---
