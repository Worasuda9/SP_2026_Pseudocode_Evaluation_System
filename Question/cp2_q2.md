# Q2: Count Applicants Who Pass University Admission

For many years, one country has continuously tried to improve its university admission examinations. This has resulted in numerous exams and complicated admission rounds, creating an even bigger problem while trying to solve the original one.

The government, led by a political party, has decided to introduce a new system with only four examination subjects. Each subject has a different weight, and each university program can set its own weights and minimum total score for admission.

## Instructions

Write a program to select applicants who pass the admission examination for a university program according to the following input and output requirements.

### Input

**Part 1: Applicants**

The program first reads the number of applicants. Then, it reads four scores for each applicant, in the following order: Mathematics, Science, English, and Democratic Governance. Each subject has a maximum score of 100.

**Part 2: University Program**

The program then reads four decimal numbers representing the weights of the four subjects, followed by the minimum total score required to pass, out of 100.

### Output

Display a list containing the indices of only the applicants who pass the admission criteria, in the same order as the input. The indices start from 1.

## Examples

### Case 1

Input

```plaintext
4
90
80
70
60
50
50
50
50
100
90
95
85
40
60
20
30
0.4
0.3
0.2
0.1
75
```

Output

```plaintext
[1, 3]
```

Explanation

| Applicant | Mathematics (×0.4) | Science (×0.3) | English (×0.2) | Democratic Governance (×0.1) | Total Score | Pass (≥ 75) |
|---|---:|---:|---:|---:|---:|---|
| 1 | 90×0.4 = 36 | 80×0.3 = 24 | 70×0.2 = 14 | 60×0.1 = 6 | **80** | Pass |
| 2 | 50×0.4 = 20 | 50×0.3 = 15 | 50×0.2 = 10 | 50×0.1 = 5 | **50** | Fail |
| 3 | 100×0.4 = 40 | 90×0.3 = 27 | 95×0.2 = 19 | 85×0.1 = 8.5 | **94.5** | Pass |
| 4 | 40×0.4 = 16 | 60×0.3 = 18 | 20×0.2 = 4 | 30×0.1 = 3 | **41** | Fail |

### Case 2

Input

```plaintext
3
80
70
90
60
60
60
60
60
100
100
100
100
0.3
0.3
0.2
0.2
60
```

Output

```plaintext
[1, 2, 3]
```

### Case 3

Input

```plaintext
2
10
20
30
40
50
40
30
20
0.25
0.25
0.25
0.25
70
```

Output

```plaintext
NO ACCEPTABLE APPLICANT
```
