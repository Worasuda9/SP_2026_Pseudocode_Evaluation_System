
# Extract Words That Start with a Capital Letter (Capitalized Words)

Write a program to extract capitalized words from a given text.

A word is considered a valid capitalized word if it meets the following conditions:

- It consists of letters only (no numbers or symbols).
- Its first letter is uppercase, and all following letters are lowercase.
- It may end with a period (`.`).

The output should be a **list of words that satisfy all the conditions above**.

**Note:**

- Words containing numbers or symbols in the middle are not considered valid.
- Multiple spaces between words should be ignored.

---

**Example 1:**

**Input:**

```text
What is The Capital of France?
```

**Expected Output:**

```text
['What', 'The', 'Capital']
```

Explanation: The word `"France?"` is not included because it ends with a question mark (`?`), not a period (`.`). The words `'is'` and `'of'` are not included because they do not start with an uppercase letter.

---

**Example 2:**

**Input:**

```text
 What 4,578.00 is ISssSs is it iT ItttT  12,3 the Cap14ital of 14 France That. -15 ?
```

**Expected Output:**

```text
['What', 'France', 'That.']
```

Explanation: Words containing numbers or symbols in the middle are not considered valid.

---

**Example 3:**

**Input:**

```text
hello World. this Is an Example.
```

**Expected Output:**

```text
['World.', 'Is', 'Example.']
```

---

**Example 4:**

**Input:**

```text
HELLO world! This is ME.
```

**Expected Output:**

```text
['This']
```
