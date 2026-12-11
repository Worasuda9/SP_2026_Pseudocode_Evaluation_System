
# Q3: Generate an ASCII Digital Waveform from a Binary String

## Problem

Write a Python program that reads **bits (0 or 1)** one line at a time and generates an ASCII waveform representing the logic levels of the bits in sequence.

## Requirements

1. **Input:**
   - Read bits one line at a time (`0` or `1`).
   - If the user enters `-1`, stop reading input. The program should continue looping until `-1` is entered.
   - After that, read an integer `w` (wave width) to determine the horizontal width of each bit, where `w >= 1`.

2. **Output:**
   - The waveform must be displayed in **exactly 2 lines**.
   - Each bit occupies `w` character positions.
     - `0` → Represent the low level using `_`.
     - `1` → Represent the high level using `_` on the top line.
   - Use `|` (vertical bar, typed using **Shift + \\**, near the Enter key) to represent a vertical transition when:
     - The bit value changes (0 → 1 or 1 → 0).
     - The first bit is `1`.
     - The last bit is `1`.

3. The program must display the ASCII waveform of the binary string entered by the user.

---

## Example Runs

### Input 1

```plaintext
0
1
1
0
0
0
0
1
1
-1
2
```

### Output 1

```plaintext
  ____          ____
_|    |_________|    |
```

### Input 2

```plaintext
1
0
1
-1
1
```

### Output 2

```plaintext
_   _
| |_| |
```

---

## Hints

The waveform must consist of **exactly 2 lines**:

- First line: Use consecutive `_` characters to represent **High (1)**.
- Second line: Use consecutive `_` characters to represent **Low (0)**, and place `|` at bit transitions or when the first or last bit is `1`.
