from pathlib import Path
import random
import subprocess
import pretty_midi


class MusicEmployee:
    """Lightweight local instrumental music generator."""

    def __init__(self, project_root=None):
        self.root = Path(project_root or Path(__file__).resolve().parent.parent)
        self.exports = self.root / "exports"
        self.soundfont = self.exports / "tools" / "soundfonts" / "GeneralUser-GS-v1.471.sf2"
        self.fluidsynth = (
            self.exports / "tools" / "fluidsynth" /
            "fluidsynth-v2.6.4-win10-x64-cpp11" / "bin" / "fluidsynth.exe"
        )

    @staticmethod
    def build_arrangement(duration_seconds, bpm):
        """Build a repeatable intro/verse/chorus/bridge/outro arrangement."""
        if not 30 <= duration_seconds <= 600:
            raise ValueError("Duration must be between 30 and 600 seconds")
        if not 50 <= bpm <= 180:
            raise ValueError("BPM must be between 50 and 180")

        bar_seconds = 240.0 / bpm
        total_bars = max(1, int(duration_seconds / bar_seconds))
        templates = [
            ("intro", 0.5),
            ("verse", 1.0),
            ("chorus", 1.0),
            ("verse", 1.0),
            ("chorus", 1.0),
            ("bridge", 0.5),
            ("final_chorus", 1.0),
            ("outro", 0.5),
        ]
        weights = [weight for _, weight in templates]
        total_weight = sum(weights)
        raw = [total_bars * weight / total_weight for weight in weights]
        lengths = [int(value) for value in raw]

        for index in sorted(
            range(len(raw)), key=lambda i: raw[i] - lengths[i], reverse=True
        )[:total_bars - sum(lengths)]:
            lengths[index] += 1

        sections = []
        cursor = 0
        for (name, _), bars in zip(templates, lengths):
            if bars <= 0:
                continue
            sections.append({
                "name": name,
                "start_bar": cursor,
                "bars": bars,
                "start_seconds": round(cursor * bar_seconds, 3),
                "duration_seconds": round(bars * bar_seconds, 3),
            })
            cursor += bars

        return sections

    def generate_instrumental(
        self,
        output_name="music_employee_test",
        duration_seconds=90,
        bpm=100,
        key="D",
        mood="energetic",
        seed=42,
    ):
        if not self.soundfont.is_file():
            raise FileNotFoundError(f"SoundFont missing: {self.soundfont}")
        if not self.fluidsynth.is_file():
            raise FileNotFoundError(f"FluidSynth missing: {self.fluidsynth}")
        if not output_name.replace("_", "").isalnum():
            raise ValueError("Invalid output name")
        if not 30 <= duration_seconds <= 600:
            raise ValueError("Duration must be between 30 and 600 seconds")
        if not 50 <= bpm <= 180:
            raise ValueError("BPM must be between 50 and 180")

        rng = random.Random(seed)
        key_offsets = {"C": 0, "D": 2, "E": 4, "F": 5,
                       "G": 7, "A": 9, "B": 11}
        if key not in key_offsets:
            raise ValueError("Key must be C, D, E, F, G, A or B")

        root = 48 + key_offsets[key]
        beat = 60.0 / bpm
        bar = beat * 4
        sections = self.build_arrangement(duration_seconds, bpm)
        midi = pretty_midi.PrettyMIDI(initial_tempo=bpm)

        # Chords: a simple original four-chord progression.
        progression = [0, 7, 9, 5] if mood == "energetic" else [0, 5, 7, 0]
        chords = pretty_midi.Instrument(program=0, name="Chords")
        for index, start in enumerate(range(0, int(duration_seconds / bar) + 1)):
            start_time = start * bar
            if start_time >= duration_seconds:
                break
            chord_root = root + progression[index % len(progression)]
            for interval in (0, 3, 7, 12):
                end = min(start_time + bar * 0.9, duration_seconds)
                chords.notes.append(pretty_midi.Note(
                    velocity=72, pitch=chord_root + interval,
                    start=start_time, end=end
                ))
        midi.instruments.append(chords)

        # Bass line.
        bass = pretty_midi.Instrument(program=38, name="Bass")
        for step in range(int(duration_seconds / beat)):
            start = step * beat
            pitch = root - 12 + progression[(step // 4) % 4]
            bass.notes.append(pretty_midi.Note(
                velocity=88, pitch=pitch, start=start,
                end=min(start + beat * 0.8, duration_seconds)
            ))
        midi.instruments.append(bass)

        # Original melodic phrase.
        melody = pretty_midi.Instrument(program=10, name="Melody")
        scale = [0, 2, 3, 5, 7, 9, 10, 12, 14]
        step_length = beat / 2
        for step in range(int(duration_seconds / step_length)):
            if rng.random() < 0.22:
                continue
            start = step * step_length
            pitch = root + 12 + rng.choice(scale)
            melody.notes.append(pretty_midi.Note(
                velocity=rng.randint(65, 95),
                pitch=pitch,
                start=start,
                end=min(start + step_length * 0.8, duration_seconds)
            ))
        midi.instruments.append(melody)

        # Basic drum groove.
        drums = pretty_midi.Instrument(program=0, is_drum=True, name="Drums")
        for step in range(int(duration_seconds / beat)):
            start = step * beat
            for pitch, velocity in (
                (36, 105), (38, 85) if step % 4 in (1, 3) else (42, 65)
            ):
                drums.notes.append(pretty_midi.Note(
                    velocity=velocity, pitch=pitch,
                    start=start, end=min(start + 0.12, duration_seconds)
                ))
        midi.instruments.append(drums)

        midi_path = self.exports / f"{output_name}.mid"
        wav_path = self.exports / f"{output_name}.wav"
        midi.write(str(midi_path))

        result = subprocess.run(
            [
                str(self.fluidsynth), "-ni", "-F", str(wav_path),
                "-r", "44100", "-T", "wav", "-O", "s16",
                str(self.soundfont), str(midi_path)
            ],
            capture_output=True, text=True, timeout=300
        )
        if result.returncode != 0 or not wav_path.is_file():
            raise RuntimeError(f"FluidSynth render failed: {result.stderr[-1500:]}")

        return {
            "midi": str(midi_path),
            "wav": str(wav_path),
            "duration_seconds": duration_seconds,
            "bpm": bpm,
            "key": key,
            "tracks": len(midi.instruments),
            "rendered": True,
        }
