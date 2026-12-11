
## Q2: Check Leap Year and the Start of a New Decade

Write a program in **Python** that reads one integer, `year`, representing a calendar year (AD), and performs the following checks:

---

### 1. Leap Year (Is it a leap year?)

- If **`year` is divisible by 4 but not divisible by 100**, it is a leap year.
- Or, if **`year` is divisible by 400**, it is a leap year.

**Output:**

- If it is a leap year, display `"LEAP YEAR"`.
- Otherwise, display `"NOT LEAP YEAR"`.

---

### 2. New Decade (Is it the start of a new decade?)

- If the year ends in 0, such as 1990 or 2020, display `"NEW DECADE"`.
- Otherwise, do not display anything for this check.

---

### Input

Read one integer, `year`.

### Output

- First line: `"LEAP YEAR"` or `"NOT LEAP YEAR"`.
- Second line: `"NEW DECADE"` only if the year marks the start of a new decade.

---

### Sample Input/Output

**Case 1:**

Input:

```plaintext
2000
```

Output:

```plaintext
LEAP YEAR
NEW DECADE
```

**Case 2:**

Input:

```plaintext
2019
```

Output:

```plaintext
NOT LEAP YEAR
```
