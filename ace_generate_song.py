import os
import sys
import time
import json
import uuid
from pathlib import Path

import requests

BASE_URL = os.getenv("ACE_API_BASE_URL", "https://api.acemusic.ai").rstrip("/")
MODEL = "acemusic1.0"
OUTPUT_DIR = Path("assets/background_music")
POLL_INTERVAL = 5
TIMEOUT_SECONDS = 900


def get_data(response):
    data = response.json()
    return data.get("data", data) if isinstance(data, dict) else data


def main():
    api_key = os.getenv("ACE_API_KEY")
    if not api_key:
        print("ERROR: ACE_API_KEY is not available.")
        sys.exit(1)

    print("\n=== ACE MUSIC GENERATOR ===")
    print("Model:", MODEL)
    print("Price: $0.12 per successfully generated song\n")

    style = input("Describe the music style: ").strip()
    if not style:
        print("A music style is required.")
        return

    instrumental_answer = input("Instrumental only? (Y/n): ").strip().lower()
    instrumental = instrumental_answer not in ("n", "no")

    lyrics = ""
    if not instrumental:
        print("\nEnter your lyrics. Type END on its own line when finished.")
        lines = []
        while True:
            line = input()
            if line.strip().upper() == "END":
                break
            lines.append(line)
        lyrics = "\n".join(lines).strip()

        if not lyrics:
            print("No lyrics entered. Cancelled.")
            return

    duration_text = input("\nTarget duration in seconds (30-360, default 180): ").strip()
    try:
        duration = int(duration_text) if duration_text else 180
    except ValueError:
        print("Please enter a valid number.")
        return

    if not 30 <= duration <= 360:
        print("Duration must be between 30 and 360 seconds.")
        return

    print("\nPlease review:")
    print("Style:", style)
    print("Instrumental:", instrumental)
    print("Duration:", duration, "seconds")
    print("Model:", MODEL)
    print("Maximum expected charge for this request: $0.12")

    approval = input("\nSubmit this paid generation request? Type YES to continue: ")
    if approval.strip() != "YES":
        print("Cancelled. No generation request was submitted.")
        return

    params = {
        "model": MODEL,
        "caption": style,
        "formats": ["mp3"],
        "duration_sec": duration,
    }

    if instrumental:
        params["instrumental"] = True
    else:
        params["lyrics"] = lyrics

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Idempotency-Key": str(uuid.uuid4()),
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("\nSubmitting one generation request...")
    try:
        response = requests.post(
            f"{BASE_URL}/v1/tasks",
            headers=headers,
            json={"capability": "song_generate", "params": params},
            timeout=60,
        )
        response.raise_for_status()
        task = get_data(response)
    except requests.RequestException as exc:
        print("Submission error:", exc)
        print("Do not automatically resubmit. Check the ACE task dashboard first.")
        return

    task_id = task.get("task_id") or task.get("id")
    if not task_id:
        print("Could not find a task ID in the response:")
        print(json.dumps(task, indent=2))
        return

    print("Task ID:", task_id)
    print("Waiting for generation to finish...")

    deadline = time.monotonic() + TIMEOUT_SECONDS
    final_task = None

    while time.monotonic() < deadline:
        try:
            poll_response = requests.get(
                f"{BASE_URL}/v1/tasks/{task_id}",
                headers={"Authorization": f"Bearer {api_key}"},
                timeout=30,
            )
            poll_response.raise_for_status()
            final_task = get_data(poll_response)
        except requests.RequestException as exc:
            print("Status check failed:", exc)
            print("Will try checking this same task again.")
            time.sleep(POLL_INTERVAL)
            continue

        status = str(final_task.get("status", "")).lower()
        print("Task status:", status or "unknown")

        if status == "succeeded":
            break
        if status == "failed":
            print("Generation failed:")
            print(json.dumps(final_task, indent=2))
            return

        time.sleep(POLL_INTERVAL)
    else:
        print("Timed out waiting. The task may still be running.")
        print("Check this task ID in ACE before doing anything else:", task_id)
        return

    result = final_task.get("result") or {}
    songs = result.get("songs") or []
    if not songs:
        print("Task succeeded, but no song information was returned:")
        print(json.dumps(final_task, indent=2))
        return

    audio_url = songs[0].get("audio_url")
    if not audio_url:
        print("No audio_url was found in the result:")
        print(json.dumps(final_task, indent=2))
        return

    mp3_path = OUTPUT_DIR / f"ace_song_{task_id}.mp3"
    json_path = OUTPUT_DIR / f"result_{task_id}.json"

    try:
        print("\nDownloading MP3...")
        with requests.get(audio_url, stream=True, timeout=120) as download:
            download.raise_for_status()
            with mp3_path.open("wb") as output:
                for chunk in download.iter_content(chunk_size=1024 * 256):
                    if chunk:
                        output.write(chunk)

        json_path.write_text(
            json.dumps(final_task, indent=2),
            encoding="utf-8",
        )
    except (requests.RequestException, OSError) as exc:
        print("Download or save error:", exc)
        print("Task ID:", task_id)
        return

    print("\nSUCCESS!")
    print("MP3:", mp3_path.resolve())
    print("Task result:", json_path.resolve())
    print("ACE reported price:", final_task.get("price_usd", "not provided"))


if __name__ == "__main__":
    main()
