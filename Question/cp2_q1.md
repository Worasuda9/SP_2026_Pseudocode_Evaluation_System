
# Q1: Sheep Counting

A student falls asleep during a Python programming class taught by an instructor. Every time the instructor says the word "code", the student dreams of one sheep. However, whenever the instructor says "F", the student wakes up, shouts out the number of sheep they have dreamed of, and gets scolded.

## Instructions

Write a program to simulate the dream of this inconsiderate student who does not know when or where it is appropriate to sleep and chooses to sleep during class. The program should follow the input and output requirements below.

### Input

The program reads one word at a time until it encounters the word `"F"`.

### Output

The program counts the number of times the exact words `"code"`, `"CODE"`, or `"Code"` appear in the input.

- If the count is zero, display `"Wake up, Neo... The Matrix has you."`
- If the count is at least one, display `"The X% is Zion."`, where `X` is the number of sheep counted.

## Examples

### Case 1

Input

```plaintext
hello
world
F
```

Output

```plaintext
Wake up, Neo... The Matrix has you.
```

### Case 2

Input

```plaintext
code
F
```

Output

```plaintext
The 1% is Zion.
```

### Case 3

Input

```plaintext
hello
Code
world
Code
F
```

Output

```plaintext
The 2% is Zion.
```

### Case 4

Input

```plaintext
cODe
coDe
CODEE
codeX
F
```

Output

```plaintext
Wake up, Neo... The Matrix has you.
```
