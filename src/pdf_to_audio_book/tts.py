"""Text-to-speech with Microsoft Edge neural voices (edge-tts): cached, resumable, concurrent."""
from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path
from typing import List


async def synth_chunk(text, voice, rate, volume, out_path: Path, sem, retries: int = 6) -> None:
    import edge_tts

    async with sem:
        for attempt in range(1, retries + 1):
            try:
                tmp = out_path.with_suffix(".part")
                await edge_tts.Communicate(text, voice, rate=rate, volume=volume).save(str(tmp))
                if tmp.stat().st_size == 0:
                    raise RuntimeError("empty audio")
                tmp.rename(out_path)
                return
            except Exception as exc:  # network hiccups / throttling
                if attempt == retries:
                    raise RuntimeError(f"TTS failed for chunk {out_path.name}: {exc}") from exc
                await asyncio.sleep(min(60, 5 * 2 ** (attempt - 1)))


async def synth_all(chunks, voice, rate, volume, cache_dir: Path, concurrency: int) -> List[Path]:
    """Synthesize chunks into `cache_dir` (skipping ones already there); returns paths in order."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    sem = asyncio.Semaphore(concurrency)
    paths, tasks = [], []
    for text in chunks:
        key = hashlib.sha1(f"{voice}|{rate}|{volume}|{text}".encode()).hexdigest()[:20]
        path = cache_dir / f"{key}.mp3"
        paths.append(path)
        if not path.exists():
            tasks.append(synth_chunk(text, voice, rate, volume, path, sem))
    total = len(tasks)
    print(f"  {len(chunks)} chunks ({len(chunks) - total} cached, {total} to synthesize)")
    done = 0
    for coro in asyncio.as_completed(tasks):
        await coro
        done += 1
        print(f"\r  synthesized {done}/{total}", end="", flush=True)
    if total:
        print()
    return paths


def concat_mp3(paths, out_file: Path) -> None:
    # edge-tts emits constant-bitrate MP3, so byte concatenation is valid (no ffmpeg needed).
    out_file.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_file.with_suffix(".mp3.part")
    with open(tmp, "wb") as out:
        for p in paths:
            out.write(p.read_bytes())
    tmp.rename(out_file)


async def _voices(prefix: str):
    import edge_tts

    return [v for v in await edge_tts.list_voices() if v["Locale"].lower().startswith(prefix.lower())]


def list_voices(prefix: str) -> None:
    for v in asyncio.run(_voices(prefix)):
        print(f'{v["ShortName"]}\t{v["Gender"]}\t{v["Locale"]}')
