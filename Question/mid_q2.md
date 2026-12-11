
# Q2: Noey's Algorithm and the Tao Bin Vending Machine

At the ICTxDST Club event in the year 2142, a competition called "Blindfolded Mountain Climbing" is being held. The organizers randomly place contestants somewhere in a mountain range, where they cannot open their eyes. The contestant who can find the highest point above sea level before time runs out will be the winner.

A student named Noey has developed an algorithm to find the highest point. It works as follows:

1. Check the heights of the surrounding areas in all four directions (north, south, east, and west).
2. Compare the current height with the heights of the surrounding areas:
   1. If the current point is the highest, stop searching.
   2. If any surrounding area is higher than the current point, move to the highest surrounding area.

After developing this algorithm, Noey wants to test its performance. However, computers have been banned since 2139 due to the war between humans and AI (the Machine War), which began in Machine City 01. Noey therefore sends a message back in time through a Tao Bin vending machine at the Innovative Space, Faculty of Information and Communication Technology, Mahidol University, asking DST students to help write this program.

Every time the program finishes running, it must order a secret code from the Tao Bin vending machine:

- If the highest point is found **successfully**, order `"Iced Americano, no sugar"`.
- If the highest point is found **unsuccessfully**, order `"Hot Latte 300% sweetness"`.

## Instructions

Write a program to simulate Noey's algorithm and check whether the algorithm can find the highest point.

Assume that no two areas have the same height.

### Input

The program receives the following inputs:

1. `N`: The number of rows in the area.
2. `M`: The number of columns in the area.
3. The height of each area, provided one value at a time, row by row, until all values have been entered.
4. The starting row position `{0, 1, ..., N-1}`.
5. The starting column position `{0, 1, ..., M-1}`.

### Output

The program displays the following:

1. The position where the algorithm stops.
2. The height at that position.
3. The Tao Bin menu item ordered.

## Examples

### Case 1

Input

```plaintext
3
3
1
2
3
4
9
5
7
6
8
0
0
```

Output

```plaintext
1 1
9
Iced Americano, no sugar
```

Explanation

```plaintext
1 2 3
4 9 5
7 6 8
```

- Start at (0,0), where the height is 1.
- The surrounding heights are 2 and 4. Move to (1,0), where the height is 4.
- The surrounding heights are 1, 7, and 9. Move to (1,1), where the height is 9.
- The surrounding heights are 2, 5, 6, and 4. None is higher than 9, so stop searching.
- 9 is the highest point in the table. The search is successful.

### Case 2

Input

```plaintext
3
3
1
2
10
9
3
4
8
7
6
1
1
```

Output

```plaintext
1 0
9
Hot Latte 300% sweetness
```

Explanation

```plaintext
1 2 10
9 3 4
8 7 6
```

- Start at (1,1), where the height is 3.
- The surrounding heights are 2, 4, 7, and 9. Move to (1,0), where the height is 9.
- The surrounding heights are 1, 3, and 8. None is higher than the current height, so the algorithm stops at 9.
- However, the actual highest point is 10 at (0,2). Therefore, the search is unsuccessful.

### Case 3

Input

```plaintext
5
7
1
2
3
4
5
6
7
20
19
18
17
16
15
14
21
22
23
24
25
26
13
40
39
38
37
36
27
12
41
42
43
44
45
46
47
0
0
```

Output

```plaintext
4 6
47
Iced Americano, no sugar
```

### Case 4

Input

```plaintext
4
8
5
4
3
2
1
0
-1
-2
6
10
9
8
7
2
1
0
7
11
13
12
20
3
2
1
1
2
3
4
19
4
3
2
0
7
```

Output

```plaintext
3 5
4
Hot Latte 300% sweetness
```
