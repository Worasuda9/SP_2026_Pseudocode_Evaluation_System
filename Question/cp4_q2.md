
# Read a File and Save the Squares of Numbers

Write a program to read numerical data from a file named `input.txt`, which contains numbers arranged in a table, with each row containing numbers separated by commas (`,`).

Then, calculate **the square of every number** and save the results to a file named `output.txt`, keeping the same table format as the original file, with numbers in each row separated by commas.

After that, read the results from `output.txt` and display them.

**Hint:** Remember to convert each string to an integer before performing the calculation using `int(x)`, and convert the result back to a string using `str(x)` before writing it to the file.

**Notes:**

- The program **must** display the output on the screen using only the data read from `output.txt`.
  - If the program does not display the results by reading `output.txt`, it will receive 0 points.
- This problem tests file reading and writing using `open()`. Do not use any additional libraries.
- The file `input.txt` will be in the same directory as the program.
- All numbers are integers.

---

**Example 1:**

**Input file (`input.txt`):**

```text
1, 2, 3, 4
5, 6, 7, 8
9, 10, 11, 12
```

**Expected output file (`output.txt`):**

```text
1,4,9,16
25,36,49,64
81,100,121,144

```

> Note: The last line of `output.txt` should be a blank line.

**Expected Output (the program should display the following):**

```text
1,4,9,16
25,36,49,64
81,100,121,144

```
