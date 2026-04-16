def factorial(n):
    if not isinstance(n, int) or n < 0:
        raise ValueError("Input must be a non-negative integer")
    if n == 0:
        return 1
    result = 1
    for i in range(1, n + 1):
        result *= i
    return result


if __name__ == "__main__":
    test_cases = [0, 1, 5, 10, 12]
    for n in test_cases:
        print(f"factorial({n}) = {factorial(n)}")
