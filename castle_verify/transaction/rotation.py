import math


def rotation_matrix(degrees: float) -> tuple:
    rad = degrees * math.pi / 180
    c, s = math.cos(rad), math.sin(rad)
    return (c, -s, s, c)
