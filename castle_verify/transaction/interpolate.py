def interpolate(frm: list, to: list, f: float) -> list:
    if len(frm) != len(to):
        raise ValueError(f"Mismatched interpolation arguments {frm}: {to}")
    return [a * (1 - f) + b * f for a, b in zip(frm, to)]
