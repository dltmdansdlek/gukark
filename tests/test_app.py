import io
import wave
import unittest

import numpy as np

from app import BASE_PATTERN, changed_positions, make_practice_wav, small_beat_interval


class AppLogicTests(unittest.TestCase):
    def test_base_pattern_has_nine_small_beats_and_three_large_beats(self):
        self.assertEqual(len(BASE_PATTERN), 9)
        self.assertEqual([BASE_PATTERN[i : i + 3] for i in (0, 3, 6)], [
            ["덩", "·", "·"],
            ["덩", "·", "덕"],
            ["쿵", "덕", "·"],
        ])

    def test_small_beat_interval_is_one_third_of_large_beat(self):
        self.assertAlmostEqual(small_beat_interval(90), 60 / 90 / 3)
        with self.assertRaises(ValueError):
            small_beat_interval(59)

    def test_audio_symbols_generate_valid_distinct_wav_data(self):
        generated = {}
        for symbol in ("덩", "쿵", "덕", "·"):
            content = make_practice_wav(symbol)
            with wave.open(io.BytesIO(content), "rb") as wav:
                self.assertEqual(wav.getnchannels(), 1)
                self.assertEqual(wav.getsampwidth(), 2)
                self.assertEqual(wav.getframerate(), 22050)
                self.assertGreater(wav.getnframes(), 0)
                frames = wav.readframes(wav.getnframes())
            if symbol == "·":
                self.assertEqual(np.count_nonzero(np.frombuffer(frames, dtype="<i2")), 0)
            else:
                self.assertGreater(np.max(np.abs(np.frombuffer(frames, dtype="<i2"))), 0)
            generated[symbol] = content
        self.assertNotEqual(generated["·"], generated["쿵"])
        self.assertEqual(len({generated[s] for s in ("덩", "쿵", "덕")}), 3)

    def test_synthetic_hits_have_a_transient_and_a_resonant_tail(self):
        for symbol in ("덩", "쿵", "덕"):
            content = make_practice_wav(symbol)
            with wave.open(io.BytesIO(content), "rb") as wav:
                samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").astype(float)
                rate = wav.getframerate()
            transient = samples[: int(rate * 0.015)]
            resonance = samples[int(rate * 0.06) : int(rate * 0.12)]
            self.assertGreater(np.sqrt(np.mean(transient**2)), np.sqrt(np.mean(resonance**2)))
            self.assertGreater(np.sqrt(np.mean(resonance**2)), 1)

    def test_changed_positions_are_zero_based(self):
        made = BASE_PATTERN.copy()
        made[4] = "쿵"
        self.assertEqual(changed_positions(made), [4])


if __name__ == "__main__":
    unittest.main()
