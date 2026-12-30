from pathlib import Path
import wave
import numpy as np


class MusicAnalyzer:
    """Lightweight quality checks for rendered PCM WAV audio."""

    def analyze(self, audio_path):
        path = Path(audio_path)
        if not path.is_file():
            raise FileNotFoundError(f"Audio file not found: {path}")

        with wave.open(str(path), "rb") as audio:
            channels = audio.getnchannels()
            sample_rate = audio.getframerate()
            sample_width = audio.getsampwidth()
            frame_count = audio.getnframes()

            if sample_width != 2:
                raise ValueError("Only 16-bit PCM WAV files are supported")

            if channels < 1 or sample_rate < 1:
                raise ValueError("Invalid WAV audio format")

            total_samples = 0
            sum_squares = 0.0
            peak = 0
            clipped_samples = 0
            silent_samples = 0

            while True:
                raw = audio.readframes(sample_rate)
                if not raw:
                    break

                samples = np.frombuffer(raw, dtype="<i2").astype(np.int32)
                if samples.size == 0:
                    continue

                total_samples += samples.size
                absolute = np.abs(samples)
                peak = max(peak, int(absolute.max()))
                clipped_samples += int(np.count_nonzero(absolute >= 32760))
                silent_samples += int(np.count_nonzero(absolute <= 32))
                sum_squares += float(np.sum(samples.astype(np.float64) ** 2))

        duration = frame_count / sample_rate
        rms = (sum_squares / total_samples) ** 0.5 if total_samples else 0.0

        return {
            "file": str(path.resolve()),
            "duration_seconds": round(duration, 3),
            "sample_rate": sample_rate,
            "channels": channels,
            "bit_depth": sample_width * 8,
            "peak": peak,
            "peak_dbfs": round(20 * np.log10(max(peak, 1) / 32768), 2),
            "rms": round(rms, 2),
            "rms_dbfs": round(20 * np.log10(max(rms, 1) / 32768), 2),
            "clipped_samples": clipped_samples,
            "silent_sample_percent": round(
                100 * silent_samples / max(total_samples, 1), 2
            ),
            "valid_audio": total_samples > 0 and peak > 0,
        }
