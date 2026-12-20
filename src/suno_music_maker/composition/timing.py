"""Exact integer/rational musical time primitives for SMM-02-R2-C11.

The canonical resolution remains 960 ticks per quarter note. Tempo is stored as
integer microseconds per quarter note; conversions use Fraction and never
accumulate binary floating-point error.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from bisect import bisect_right

TICKS_PER_QUARTER = 960
MAX_TICK = 2**53


def _nonnegative_int(value: int, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0 or value > MAX_TICK:
        raise ValueError(f"{name} must be a non-negative integer no greater than {MAX_TICK}")
    return value


@dataclass(frozen=True, order=True)
class Tick:
    value: int
    def __post_init__(self) -> None:
        _nonnegative_int(self.value, "tick")


@dataclass(frozen=True)
class BeatPosition:
    beat: Fraction
    def __post_init__(self) -> None:
        object.__setattr__(self, "beat", Fraction(self.beat))
        if self.beat < 0:
            raise ValueError("beat position cannot be negative")


@dataclass(frozen=True)
class BarPosition:
    bar: int
    beat: Fraction = Fraction(0)
    def __post_init__(self) -> None:
        _nonnegative_int(self.bar, "bar")
        object.__setattr__(self, "beat", Fraction(self.beat))
        if self.beat < 0:
            raise ValueError("beat offset cannot be negative")


@dataclass(frozen=True)
class MusicalDuration:
    ticks: int
    def __post_init__(self) -> None:
        _nonnegative_int(self.ticks, "duration")


@dataclass(frozen=True)
class TickRange:
    start: Tick
    end: Tick
    def __post_init__(self) -> None:
        if self.end.value < self.start.value:
            raise ValueError("tick range end precedes start")
    @property
    def duration(self) -> MusicalDuration:
        return MusicalDuration(self.end.value - self.start.value)


@dataclass(frozen=True)
class TempoChange:
    tick: int
    microseconds_per_quarter: int
    def __post_init__(self) -> None:
        _nonnegative_int(self.tick, "tempo tick")
        if isinstance(self.microseconds_per_quarter, bool) or not isinstance(self.microseconds_per_quarter, int):
            raise ValueError("microseconds_per_quarter must be an integer")
        if not 200_000 <= self.microseconds_per_quarter <= 3_000_000:
            raise ValueError("tempo must be between 20 and 300 BPM")


@dataclass(frozen=True)
class TempoMap:
    changes: tuple[TempoChange, ...] = (TempoChange(0, 500_000),)
    ticks_per_quarter: int = TICKS_PER_QUARTER
    def __post_init__(self) -> None:
        if isinstance(self.ticks_per_quarter, bool) or not isinstance(self.ticks_per_quarter, int) or not 24 <= self.ticks_per_quarter <= 9600:
            raise ValueError("ticks_per_quarter must be in [24, 9600]")
        ordered = tuple(sorted(self.changes, key=lambda item: item.tick))
        if not ordered or ordered[0].tick != 0:
            raise ValueError("tempo map must begin at tick zero")
        if len({item.tick for item in ordered}) != len(ordered):
            raise ValueError("tempo map contains duplicate change ticks")
        object.__setattr__(self, "changes", ordered)

    def _segment(self, tick: int) -> int:
        return bisect_right([c.tick for c in self.changes], tick) - 1

    def ticks_to_seconds(self, tick: int | Tick) -> Fraction:
        target = tick.value if isinstance(tick, Tick) else _nonnegative_int(tick, "tick")
        seconds = Fraction(0)
        for index, change in enumerate(self.changes):
            if change.tick >= target:
                break
            end = min(target, self.changes[index + 1].tick if index + 1 < len(self.changes) else target)
            seconds += Fraction((end - change.tick) * change.microseconds_per_quarter,
                                self.ticks_per_quarter * 1_000_000)
            if end == target:
                break
        return seconds

    def seconds_to_ticks(self, seconds: int | float | str | Fraction) -> Tick:
        target = Fraction(str(seconds)) if isinstance(seconds, float) else Fraction(seconds)
        if target < 0:
            raise ValueError("seconds cannot be negative")
        elapsed = Fraction(0)
        for index, change in enumerate(self.changes):
            next_change = self.changes[index + 1] if index + 1 < len(self.changes) else None
            if next_change is None:
                remaining = target - elapsed
                raw = remaining * self.ticks_per_quarter * 1_000_000 / change.microseconds_per_quarter
                return Tick(change.tick + _round_fraction(raw))
            segment_ticks = next_change.tick - change.tick
            segment_seconds = Fraction(segment_ticks * change.microseconds_per_quarter,
                                       self.ticks_per_quarter * 1_000_000)
            if target <= elapsed + segment_seconds:
                raw = (target - elapsed) * self.ticks_per_quarter * 1_000_000 / change.microseconds_per_quarter
                return Tick(change.tick + _round_fraction(raw))
            elapsed += segment_seconds
        raise AssertionError("unreachable tempo conversion")

    def beats_to_ticks(self, beats: int | Fraction) -> Tick:
        value = Fraction(beats) * self.ticks_per_quarter
        if value.denominator != 1:
            raise ValueError("beat position is not representable at the configured tick resolution")
        return Tick(value.numerator)

    def ticks_to_beats(self, tick: int | Tick) -> BeatPosition:
        value = tick.value if isinstance(tick, Tick) else _nonnegative_int(tick, "tick")
        return BeatPosition(Fraction(value, self.ticks_per_quarter))


def _round_fraction(value: Fraction) -> int:
    # Round half away from zero; all callers provide non-negative values.
    return (2 * value.numerator + value.denominator) // (2 * value.denominator)


@dataclass(frozen=True)
class TimeSignatureChange:
    tick: int
    numerator: int
    denominator: int
    def __post_init__(self) -> None:
        _nonnegative_int(self.tick, "time-signature tick")
        if isinstance(self.numerator, bool) or not isinstance(self.numerator, int) or not 1 <= self.numerator <= 32:
            raise ValueError("time-signature numerator must be in [1, 32]")
        if self.denominator not in (1, 2, 4, 8, 16, 32):
            raise ValueError("unsupported time-signature denominator")


@dataclass(frozen=True)
class TimeSignatureMap:
    changes: tuple[TimeSignatureChange, ...] = (TimeSignatureChange(0, 4, 4),)
    ticks_per_quarter: int = TICKS_PER_QUARTER
    def __post_init__(self) -> None:
        ordered = tuple(sorted(self.changes, key=lambda item: item.tick))
        if not ordered or ordered[0].tick != 0:
            raise ValueError("time-signature map must begin at tick zero")
        if len({item.tick for item in ordered}) != len(ordered):
            raise ValueError("time-signature map contains duplicate change ticks")
        if not 24 <= self.ticks_per_quarter <= 9600:
            raise ValueError("ticks_per_quarter must be in [24, 9600]")
        for previous, current in zip(ordered, ordered[1:]):
            bar_ticks = Fraction(previous.numerator * 4 * self.ticks_per_quarter,
                                 previous.denominator)
            if Fraction(current.tick - previous.tick, 1) % bar_ticks:
                raise ValueError("time-signature changes must occur on a bar boundary")
        object.__setattr__(self, "changes", ordered)

    def signature_at(self, tick: int | Tick) -> tuple[int, int]:
        value = tick.value if isinstance(tick, Tick) else _nonnegative_int(tick, "tick")
        index = bisect_right([c.tick for c in self.changes], value) - 1
        change = self.changes[index]
        return change.numerator, change.denominator

    def ticks_to_bars(self, tick: int | Tick) -> BarPosition:
        value = tick.value if isinstance(tick, Tick) else _nonnegative_int(tick, "tick")
        completed_bars = 0
        for index, change in enumerate(self.changes):
            segment_end = self.changes[index + 1].tick if index + 1 < len(self.changes) else value
            if value <= change.tick:
                break
            end = min(value, segment_end)
            bar_ticks = Fraction(change.numerator * 4 * self.ticks_per_quarter, change.denominator)
            segment_ticks = end - change.tick
            bars = Fraction(segment_ticks, 1) / bar_ticks
            if index + 1 < len(self.changes) and bars.denominator != 1:
                raise ValueError("time-signature change is not aligned to a complete bar")
            whole_bars = bars.numerator // bars.denominator
            completed_bars += whole_bars
            if end == value:
                remainder = bars - whole_bars
                beat_offset = remainder * Fraction(change.numerator * 4, change.denominator)
                return BarPosition(completed_bars, beat_offset)
        return BarPosition(completed_bars, Fraction(0))

    def bars_to_ticks(self, position: BarPosition) -> Tick:
        remaining_bars = Fraction(position.bar)
        tick = 0
        for index, change in enumerate(self.changes):
            bar_ticks = Fraction(change.numerator * 4 * self.ticks_per_quarter, change.denominator)
            next_change = self.changes[index + 1] if index + 1 < len(self.changes) else None
            if next_change is None:
                bar_beats = Fraction(change.numerator * 4, change.denominator)
                if position.beat >= bar_beats:
                    raise ValueError("beat offset exceeds the active bar length")
                value = Fraction(tick) + remaining_bars * bar_ticks + position.beat * self.ticks_per_quarter
                if value.denominator != 1:
                    raise ValueError("bar position is not representable at this tick resolution")
                return Tick(value.numerator)
            segment_bars = Fraction(next_change.tick - change.tick, 1) / bar_ticks
            if remaining_bars < segment_bars:
                bar_beats = Fraction(change.numerator * 4, change.denominator)
                if position.beat >= bar_beats:
                    raise ValueError("beat offset exceeds the active bar length")
                value = Fraction(tick) + remaining_bars * bar_ticks + position.beat * self.ticks_per_quarter
                if value.denominator != 1:
                    raise ValueError("bar position is not representable at this tick resolution")
                return Tick(value.numerator)
            if remaining_bars == segment_bars and position.beat == 0:
                return Tick(next_change.tick)
            remaining_bars -= segment_bars
            tick = next_change.tick
        raise AssertionError("unreachable bar conversion")
