def float_to_hex(x: float) -> str:
    head: list[str] = []
    quotient = int(x)

    fraction = x - float(quotient)

    while quotient > 0:
        quotient = int(x / 16)
        remainder = int(x - float(quotient) * 16)
        digit = chr(remainder + 55) if remainder > 9 else chr(ord("0") + remainder)
        head.insert(0, digit)
        x = float(quotient)

    if fraction == 0:
        return "".join(head)

    out = head + ["."]
    for _ in range(32):
        if fraction <= 0:
            break
        fraction *= 16
        integer = int(fraction)
        fraction -= float(integer)
        out.append(chr(integer + 55) if integer > 9 else chr(ord("0") + integer))

    return "".join(out)
