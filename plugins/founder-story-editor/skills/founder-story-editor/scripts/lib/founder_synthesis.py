"""Small offline instruments for original underscore and picture-synced Foley."""

import hashlib
import math
import random
import sys
import wave
from array import array
from functools import lru_cache

RATE = 24000
TAU = math.tau
# Minor colour through tension and vulnerability, opening the same harmony up in the rebuild.
VOICINGS = ((45, 52, 59, 60), (41, 48, 55, 57), (48, 55, 59, 64), (43, 50, 57, 59))


def write(stream, samples):
    if sys.byteorder != "little":
        samples.byteswap()
    stream.writeframesraw(samples.tobytes())


@lru_cache(maxsize=64)
def note(midi, ticks, pluck):
    freq = 440 * 2 ** ((midi - 69) / 12)
    length = max(1, round(ticks * RATE / 100))
    samples = array("h")
    for i in range(length):
        t = i / RATE
        attack = 1 - math.exp(-t * (90 if pluck else 5))
        release = min(1, (length - 1 - i) / (RATE * (.18 if pluck else .35)))
        env = attack * release * (math.exp(-t * (2 if pluck else .35)))
        phase = TAU * freq * t
        tone = math.sin(phase) + .25 * math.sin(2 * phase + .11) + .10 * math.sin(3 * phase)
        samples.append(round(3200 * tone * env))
    return samples


def compose(path, score):
    beats, duration = score["beats"], score["duration"]
    seed = int.from_bytes(hashlib.sha256(" ".join(b["quote"] for b in beats).encode()).digest()[:4], "big")
    tempo = 74 + (seed % 8) if any(b["mood"] == "momentum" for b in beats) else 66 + seed % 7
    bar = 4 * 60 / tempo
    transpose = (0, 2, -2, 3)[seed % 4]
    with wave.open(str(path), "wb") as stream:
        stream.setparams((2, 2, RATE, 0, "NONE", ""))
        for index in range(math.ceil(duration / bar)):
            start = index * bar
            count = min(round((index + 1) * bar * RATE), round(duration * RATE)) - round(start * RATE)
            if count <= 0:
                break
            channels = [array("i", [0]) * count for _ in range(2)]
            mood = next((b["mood"] for b in reversed(beats) if b["at"] <= start), beats[0]["mood"])
            chord = VOICINGS[index % 4]
            events = [(j * .018, pitch, bar - j * .018, False, .8) for j, pitch in enumerate(chord[:3])]
            if mood != "vulnerability":
                notes = (2, 3, 1, 2) if mood in {"momentum", "resolve"} else (2, 1)
                for j, degree in enumerate(notes):
                    at = j * bar / len(notes)
                    events.append((at, chord[degree] + 12, min(1.7, bar - at), True, .95))
            for j, (at, pitch, length, pluck, gain) in enumerate(events):
                data = note(pitch + transpose, round(length * 100), pluck)
                for channel in range(2):
                    pos = round(at * RATE) + (round(.013 * RATE) if (j + channel) % 2 else 0)
                    volume = gain * (.78 if (j + channel) % 2 else 1)
                    for k in range(min(len(data), count - pos)):
                        channels[channel][pos+k] += round(data[k] * volume)
            out = array("h")
            for left, right in zip(*channels):
                out.extend((max(-32767, min(32767, left)), max(-32767, min(32767, right))))
            write(stream, out)


def effect_sound(kind):
    rng = random.Random({"keys": 29, "air": 15, "lift": 71}[kind])
    seconds = {"keys": .52, "air": 1.65, "lift": .65}[kind]
    sample = array("h")
    smooth, last = 0.0, 0.0
    for i in range(round(seconds * RATE)):
        t = i / RATE
        noise = rng.uniform(-1, 1)
        smooth += (.038 if kind == "air" else .13) * (noise - smooth)
        if kind == "keys":
            signal = 0
            for hit, pitch in ((.015, 570), (.145, 470), (.36, 620)):
                age = t - hit
                if 0 <= age < .085:
                    env = min(1, age / .002) * math.exp(-age * 85)
                    signal += env * (.6 * (noise - last) + .45 * math.sin(TAU*pitch*age))
            value = 2500 * signal
        else:
            env = math.sin(math.pi * t / seconds) ** 2
            value = (920 if kind == "air" else 1400) * env * (smooth + .24 * math.sin(TAU*(80*t+18*t*t)))
        last = noise
        sample.append(round(value))
    return sample


def effects(path, score):
    cues = [(b["at"], b["effect"]) for b in score["beats"] if b.get("effect")]
    with wave.open(str(path), "wb") as stream:
        stream.setparams((1, 2, RATE, 0, "NONE", ""))
        events = [(round(at * RATE), effect_sound(kind)) for at, kind in cues]
        total = round(score["duration"] * RATE)
        for start in range(0, total, RATE):
            count = min(RATE, total - start)
            block = array("h", [0]) * count
            for position, event in events:
                lo, hi = max(start, position), min(start + count, position + len(event))
                for i in range(lo, hi):
                    block[i-start] = max(-32767, min(32767, block[i-start] + event[i-position]))
            write(stream, block)
