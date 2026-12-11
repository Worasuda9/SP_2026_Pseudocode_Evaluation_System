
# Sliding Dot-Product

Write a program to calculate the sliding dot-product between two 1D NumPy arrays.

## Step 1: Read Input from the User

The program reads two lines of integers, where each line represents one 1D array:

- Line 1: The elements of the first array (`arr1`).
- Line 2: The elements of the second array (`arr2`).

For example:

```text
3 1 2 4
2 5
```

**Hint:** Students can use `np.array(<list_of_num_str>, np.int64)` to convert a list of strings into a NumPy array of integers.

## Step 2: Check the Sizes of Both Arrays

After receiving the values of `arr1` and `arr2`, the program must check the sizes of both NumPy arrays:

- If `arr1` has a size greater than or equal to `arr2`, proceed directly with the sliding dot-product calculation.
- If `arr1` has a size smaller than `arr2`:
  - The program must perform right zero padding on `arr1` to make its length equal to `arr2` before calculating the dot-product.
  - Students must complete the function `zero_pad_1d(arr, pad_size)` and use it to add zeros to the right of `arr1`. The parameter `pad_size` represents the number of zeros to add.
  - Example:

    ```text
    arr1 → [1 4]
    arr2 → [307 2 -7 99]

    → zero pad arr1 → [1 4 0 0]
    ```

## Step 3: Create an Array `out` to Store the Results

Once `arr1` has a length greater than or equal to `arr2`, create a new 1D NumPy array named `out` to store the results of the sliding dot-product between `arr1` and `arr2`. Its size must be calculated using the following formula:

```text
output_size = size_arr1 - size_arr2 + 1
```

**Important Notes:**

- You must create the array and store the calculation results in the variable `out`. Otherwise, you will receive zero points.
- Students can use `np.zeros(size)` to create a NumPy array of the specified size, initialized with zeros.

## Step 4: Calculate the Sliding Dot-Product and Display the Results

Calculate the sliding dot-product by shifting `arr2` one position to the right at a time and computing the dot-product with the corresponding elements of `arr1` at each position. Store each result in `out`.

**Important Notes:**

- You must perform the calculations using only the NumPy functions taught in class, such as `np.sum()`, `np.multiply()`, or the `*` operator between NumPy arrays.
- Do not use built-in functions that calculate convolution or sliding dot-products.
- Using any unauthorized built-in functions will be considered a violation of the exam requirements, and you will receive no points for this question.

### Example: When `arr1` Has a Size Greater Than or Equal to `arr2`

The following example calculates the sliding dot-product between an array of size 5 and an array of size 2:

```text
5 3 1 -7 11
2 1
```

The size of `out` will be `5 - 2 + 1 = 4`.

The shifting and dot-product calculations are performed as follows:

```text
 5   3   1  -7   11
 *   *
 2   1               --> out[0] = (5*2) + (3*1) = 10 + 3 = 13
```

```text
 5   3   1  -7   11
     *   *
     2   1           --> out[1] = (3*2) + (1*1) = 6 + 1 = 7
```

```text
 5   3   1  -7   11
         *   *
         2   1       --> out[2] = (1*2) + (-7*1) = 2 + (-7) = -5
```

```text
 5   3   1  -7   11
             *   *
             2   1   --> out[3] = (-7*2) + (11*1) = -14 + 11 = -3
```

The program then displays the results stored in `out`:

```text
13 7 -5 -3
```

### Example: When `arr1` Has a Size Smaller Than `arr2`

The following example calculates the sliding dot-product between an array of size 2 and an array of size 4:

```text
7 9
1 8 2 -4
```

After adding zeros to the right of `arr1`, the result is:

```text
zero pad arr1 → [7 9 0 0]
```

The size of `out` will be `4 - 4 + 1 = 1`.

The dot-product is calculated as follows:

```text
 7   9   0   0
 *   *   *   *
 1   8   2  -4   --> out[0] = (7*1) + (9*8) + (0*2) + (0*-4) = 7 + 72 + 0 + 0 = 79
```

The program then displays the results stored in `out`:

```text
79
```

---

**Example 1:**

Input:

```text
-6 4 0 -3 5
1 -1 4
```

Expected Output:

```text
-10 -8 23
```

**Example 2:**

Input:

```text
6 -3 2 -4 8
3 -4
```

Expected Output:

```text
30 -17 22 -44
```

**Example 3:**

Input:

```text
9 -4 0
2 0 -2 -2 1 0
```

Expected Output:

```text
18
```

**Example 4:**

Input:

```text
8 2 -9
-3 3 0
```

Expected Output:

```text
-18
```
