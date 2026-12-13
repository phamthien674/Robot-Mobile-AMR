import math


def wheel_targets(vx, wz, track, max_speed):
    left, right = vx - wz * track / 2, vx + wz * track / 2
    scale = max(1, abs(left) / max_speed, abs(right) / max_speed)
    return left / scale, right / scale


def approach(value, goal, step):
    return value + math.copysign(min(abs(goal - value), step), goal - value)


def caster_step(yaw, roll, distance, turn, geometry):
    """Integrate an ideal passive caster from an encoder displacement."""
    pivot_x, pivot_y, offset_x, offset_y, radius = geometry
    dx, dy = distance - pivot_y * turn, pivot_x * turn
    steps = max(1, math.ceil(math.hypot(dx, dy) / (abs(offset_x) * 0.1)))
    for _ in range(steps):
        cos_yaw, sin_yaw = math.cos(yaw), math.sin(yaw)
        longitudinal = (dx * cos_yaw + dy * sin_yaw) / steps
        lateral = (-dx * sin_yaw + dy * cos_yaw) / steps
        swivel_world = -lateral / offset_x
        yaw = math.remainder(yaw + swivel_world - turn / steps, math.tau)
        roll = math.remainder(roll + (longitudinal - offset_y * swivel_world) / radius, math.tau)
    return yaw, roll
