def _cubic_calc(a: float, b: float, m: float) -> float:
    return 3.0 * a * (1 - m) * (1 - m) * m + 3.0 * b * (1 - m) * m * m + m * m * m


class Cubic:
    def __init__(self, curves: list):
        self.curves = curves

    def value(self, t: float) -> float:
        c = self.curves
        if t <= 0.0:
            start_gradient = 0.0
            if c[0] > 0.0:
                start_gradient = c[1] / c[0]
            elif c[1] == 0.0 and c[2] > 0.0:
                start_gradient = c[3] / c[2]
            return start_gradient * t
        if t >= 1.0:
            end_gradient = 0.0
            if c[2] < 1.0:
                end_gradient = (c[3] - 1.0) / (c[2] - 1.0)
            elif c[2] == 1.0 and c[0] < 1.0:
                end_gradient = (c[1] - 1.0) / (c[0] - 1.0)
            return 1.0 + end_gradient * (t - 1.0)

        start, end, mid = 0.0, 1.0, 0.0
        while start < end:
            mid = (start + end) / 2
            x_est = _cubic_calc(c[0], c[2], mid)
            if abs(t - x_est) < 0.00001:
                return _cubic_calc(c[1], c[3], mid)
            if x_est < t:
                start = mid
            else:
                end = mid
        return _cubic_calc(c[1], c[3], mid)
