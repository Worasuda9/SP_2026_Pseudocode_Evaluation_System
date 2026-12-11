
# Q4: ICTxDST Programming Competition

During the annual ICT faculty sports event, the faculty's Dev Club organizes a programming competition called the ICTxDST Programming Competition. Participating teams solve problems and submit their solutions for evaluation. Once a team passes all test cases for a problem, it receives one balloon for that problem. At the end of the competition, the winners are announced in the following order:

- Second Runner-up
- First Runner-up
- Champion

## Instructions

Write a program to process the number of balloons earned by each team and announce the balloon counts of the winning teams in the order listed above.

Assume that no two winning teams have the same number of balloons and that there are always more than four teams.

### Input

Read the integer number of balloons earned by each team until the value `-1` is entered to stop the input.

### Output

Display the balloon counts of the three winning teams in the following format:

```plaintext
- X
- Y
- Z
```

where X, Y, and Z are the numbers of balloons earned by the teams that finish as second runner-up, first runner-up, and champion, respectively.

## Hint

You can use `.sort()`.

## Examples

### Case 1

Input

```plaintext
1
2
3
4
5
6
-1
```

Output

```plaintext
- 4
- 5
- 6
```

### Case 2

Input

```plaintext
43
24
12
67
0
54
2
5
-1
```

Output

```plaintext
- 43
- 54
- 67
```
