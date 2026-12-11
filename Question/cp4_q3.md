
# Selectively Sum Each Row and Column

Write a program to calculate **the sum of values greater than a user-specified value** in each row and column of a 2D NumPy array.

At the beginning, the program asks the user to enter the number of rows (`n_rows`) and columns (`n_cols`) for the 2D NumPy array. Then, the program asks the user to enter values according to the specified number of rows and columns, as shown in the example below.

```text
3 4
21 12 -3 4
11 -6 2 5
0 -10 -13 -12
```

The program then uses these values to create a 2D NumPy array with the data type set to `int`.

Next, the program asks the user to enter a value (`num`) and displays the 2D NumPy array after replacing all values less than or equal to `num` with `0`, as shown in the example below.

When `num = -3`:

```text
-3
```

The program displays the following result:

```text
[[21 12  0  4]
 [11  0  2  5]
 [ 0  0  0  0]]
```

After that, the program calculates the sum of values greater than `num` in each row and each column, then displays the results in that order.

```text
[37 18  0]
[32 12  2  9]
```

## Hints

- Use `input()` to read multiple numbers in each row, together with `split(' ')` to separate the numbers into individual values.
- Values received from `input()` are strings, so remember to convert them to the appropriate data type.
- You can change the data type of values in a NumPy array using `astype`, or specify the data type when creating the array using `np.array(..., dtype=np.int8)`.
- To ensure that the program's output matches the test cases, students should use `print` directly on the NumPy array.

---

**Example 1:**

**Input:** (The program receives the following values.)

```text
5 4
1 -3 11 -7
16 3 8 11
3 10 -9 4
-10 -10 -9 -11
1 2 8 6
0
```

**Expected Output:** (The program displays the following values.)

```text
[[ 1  0 11  0]
 [16  3  8 11]
 [ 3 10  0  4]
 [ 0  0  0  0]
 [ 1  2  8  6]]
[12 38 17  0 17]
[21 15 27 21]
```

---

**Example 2:**

**Input:** (The program receives the following values.)

```text
5 1
2
8
-10
-10
7
3
```

**Expected Output:** (The program displays the following values.)

```text
[[0]
 [8]
 [0]
 [0]
 [7]]
[0 8 0 0 7]
[15]
```

---

**Example 3:**

**Input:** (The program receives the following values.)

```text
1 4
11 -10 17 -7
-99
```

**Expected Output:** (The program displays the following values.)

```text
[[ 11 -10  17  -7]]
[11]
[ 11 -10  17  -7]
```
