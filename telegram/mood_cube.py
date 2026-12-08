# -*- coding: utf-8 -*-
"""Публичное ядро куба настроения.

Полный `telegram.mood` завязан на локальный config и файлы состояния.
Здесь — чистая математика: оси, границы, per-user куб и перенос в глобальный.
"""
from __future__ import annotations

AXES = ("valence", "arousal", "dominance", "curiosity", "conscience")
PER_USER_AXES = AXES + ("trust", "intimacy")
MIN, MAX = -100, 100


def clamp(value, lo=MIN, hi=MAX):
    return max(lo, min(hi, int(round(float(value)))))


class MoodCube:
    def __init__(self):
        self.global_cube = {a: 0 for a in AXES}
        self.users = {}

    def user(self, uid: int) -> dict:
        key = str(uid)
        if key not in self.users:
            cube = {a: self.global_cube.get(a, 0) for a in PER_USER_AXES}
            cube["trust"] = 0
            cube["intimacy"] = 0
            self.users[key] = cube
        return self.users[key]

    def set(self, uid: int, axis: str, value) -> None:
        if axis not in PER_USER_AXES:
            raise KeyError(axis)
        self.user(uid)[axis] = clamp(value, 0 if axis == "intimacy" else MIN)

    def shift(self, uid: int, axis: str, delta: float, bleed: float = 0.3) -> None:
        cube = self.user(uid)
        cube[axis] = clamp(cube.get(axis, 0) + delta,
                           0 if axis == "intimacy" else MIN)
        if axis in AXES:
            self.global_cube[axis] = clamp(
                self.global_cube.get(axis, 0) + delta * bleed
            )
