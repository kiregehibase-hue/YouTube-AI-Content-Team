import json
import subprocess
import sys
from pathlib import Path

plan = json.loads(
    Path("exports/scene_08_shot_plan_v2.json").read_text(encoding="utf-8")
)

names = [
    "shot_01_human_creativity.png",
    "shot_02_generative_capabilities.png",
    "shot_03_everyday_creators.png",
    "shot_04_human_experience.png",
    "shot_05_pattern_recognition.png",
    "shot_06_maya_first_draft.png",
    "shot_07_maya_customer_story.png",
    "shot_08_human_ai_collaboration.png",
    "shot_09_creative_provocation.png",
    "shot_10_expression_boundary.png",
    "shot_11_ai_vs_human_art.png",
    "shot_12_tool_not_replacement.png"
]

source = Path("assets/scene_08_shots")
output = Path("exports/scene_videos/scene08_v2_shots")
output.mkdir(parents=True, exist_ok=True)

if len(plan["shots"]) != len(names):
    raise ValueError("Storyboard and image count do not match.")

total = 0.0

for i, (shot, name) in enumerate(zip(plan["shots"], names), 1):
    image = source / name
    frames = round(float(shot["duration"]) * 60)

    if not image.exists():
        raise FileNotFoundError(image)

    denominator = frames - 1
    output_file = output / f"shot_{i:02d}.mp4"

    video_filter = (
        f"zoompan=z='1+0.025*(0.5-0.5*cos(PI*on/{denominator}))':"
        "x='iw/2-(iw/zoom/2)':"
        "y='ih/2-(ih/zoom/2)':"
        f"d={frames}:s=1920x1080:fps=60,format=yuv420p"
    )

    command = [
        "ffmpeg", "-y",
        "-loop", "1",
        "-framerate", "60",
        "-i", str(image),
        "-vf", video_filter,
        "-frames:v", str(frames),
        "-an",
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        str(output_file)
    ]

    print(f"\nRendering shot {i}/12: {shot['duration']} seconds")

    result = subprocess.run(
        command,
        capture_output=True,
        text=True
    )

    if result.returncode != 0:
        print(result.stderr[-4000:])
        sys.exit(f"Rendering failed at shot {i}")

    total += float(shot["duration"])
    print("SUCCESS:", output_file)

concat = output / "concat_list.txt"
lines = [
    f"file '{(output / f'shot_{i:02d}.mp4').resolve().as_posix()}'"
    for i in range(1, 13)
]
concat.write_text("\n".join(lines) + "\n", encoding="ascii")

print("\nALL 12 SHOTS RENDERED SUCCESSFULLY")
print("Total planned duration:", round(total, 2), "seconds")
print("Output folder:", output)
print("Concat list:", concat)

assert round(total, 2) == 105.1
print("Storyboard duration check: PASSED")
