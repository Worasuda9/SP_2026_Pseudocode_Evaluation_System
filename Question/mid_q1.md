
# Q1: Food Delivery Fee Calculator

Write a Python program to calculate food delivery fees based on the following conditions:

1. Base fee = **20 baht**
2. Distance-based fee (in kilometers):
   - 0–3 km → 8 baht/km
   - More than 3 km → 8 × 3 + 10 baht/km (only for the distance exceeding 3 km)
3. If the order value (`order_value`) is less than 150 baht, add **12 baht**.
4. During peak hours (11:00–13:00 and 17:00–20:00), add **10%** of the calculated delivery fee.
5. If the weather is rainy (`weather = "rain"`), add another **10 baht**.

---

## Input

- `distance_km` (distance in kilometers, as a decimal number)
- `order_value` (food order value as an integer, in baht)
- `hour` (hour of the day, from 0–23)
- `weather` (string: `"normal"` or `"rain"`)

## Output

- The delivery fee (with 2 decimal places)

---

## Expected Input/Output

| Input | Output |
|-------|--------|
| 6.4<br>120<br>18<br>rain | 110.0 |
| 2.5<br>200<br>10<br>normal | 40.0 |
| 5.0<br>200<br>12<br>normal | 70.4 |
| 1.0<br>100<br>21<br>rain | 50.0 |
