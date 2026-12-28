# -*- coding: utf-8 -*-
# הבנתי (Hevanti) - lectures, transcribed live or from a recording
# Copyright (c) 2026 Hevanti. MIT License, see LICENSE.txt
"""A part of live_transcribe.py (the rules for a part: docs/internals.md): the sound between the computer's speakers and the model (one channel at 16 kHz,
cut in a pause, waiting in a queue with a ceiling), and whether something is playing in Windows. MEDIA_STATUS and MEDIA_PROC change while the program runs:
read them as hevanti_sound.MEDIA_STATUS. Opening the speakers themselves (AudioInput, DefaultSpeakers) is in live_transcribe.py."""
import os
import queue

try:
    import numpy as np
except Exception:  # lets "uninstall" run even if the install never finished
    np = None

from hevanti_base import (
    CPU_MAX_CHUNK_S, CPU_MIN_CHUNK_S, GPU_MAX_CHUNK_S, GPU_MIN_CHUNK_S, MAC, MAX_CHUNK_S, MIN_CHUNK_S, TARGET_SR, WHISPER_WINDOW_S)


# ---------- audio helpers (pure numpy) ----------
def to_mono(raw_bytes, channels):
    a = np.frombuffer(raw_bytes, dtype=np.int16).astype(np.float32) / 32768.0
    if channels > 1:
        a = a[: len(a) - len(a) % channels].reshape(-1, channels).mean(axis=1)
    return a


def resample(x, sr_in, sr_out=TARGET_SR):
    if sr_in == sr_out:
        return x.astype(np.float32)
    if sr_in % sr_out == 0:  # e.g. 48000 -> 16000: average then decimate
        k = sr_in // sr_out
        n = len(x) - len(x) % k
        return x[:n].reshape(-1, k).mean(axis=1).astype(np.float32)
    n_out = int(len(x) * sr_out / sr_in)
    return np.interp(np.linspace(0, len(x) - 1, n_out),
                     np.arange(len(x)), x).astype(np.float32)


# Windows keeps "now playing" info for media in browsers/apps (the media flyout).
# The live mode only asks whether something is playing: if it is, but no sound reaches
# the tool, the sound probably goes to other speakers - worth telling the user.
# A small PowerShell loop (signed by Microsoft, so Smart App Control allows it) prints it every 2 s.
MEDIA_PS = r"""
$ErrorActionPreference = 'SilentlyContinue'
$parent = __PARENT__
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, $type) { $t = $asTaskGeneric.MakeGenericMethod($type).Invoke($null, @($op)); $t.Wait(-1) | Out-Null; $t.Result }
[Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager, Windows.Media.Control, ContentType = WindowsRuntime] | Out-Null
$mgr = Await ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager]::RequestAsync()) ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager])
if (-not $mgr) { [Console]::Out.WriteLine('error|nomanager'); [Console]::Out.Flush(); exit }
while ($true) {
  if (-not (Get-Process -Id $parent -ErrorAction SilentlyContinue)) { exit }
  $s = $mgr.GetCurrentSession()
  if ($s) {
    $pi = $s.GetPlaybackInfo()
    [Console]::Out.WriteLine(('session|{0}|{1}' -f $s.SourceAppUserModelId, $pi.PlaybackStatus))
  } else {
    [Console]::Out.WriteLine('none')
  }
  [Console]::Out.Flush()
  Start-Sleep -Milliseconds 2000
}
"""


def parse_media_line(line):
    """'session|app|Playing' -> ('session', app, 'Playing')."""
    parts = line.strip().split("|")
    if not parts or parts[0] != "session" or len(parts) < 3:
        return (parts[0] if parts else "", None, None)
    return ("session", parts[1], parts[2])


MEDIA_PROC = None
MEDIA_STATUS = None  # "Playing" / "Paused" ... of the current media in Windows, if known


def media_status_loop():
    global MEDIA_PROC, MEDIA_STATUS
    while MAC:
        import time
        MEDIA_STATUS = MAC.media_status()
        time.sleep(2)
    if os.name != "nt":
        return
    import base64
    import subprocess
    script = MEDIA_PS.replace("__PARENT__", str(os.getpid()))
    enc = base64.b64encode(script.encode("utf-16-le")).decode()
    try:
        MEDIA_PROC = subprocess.Popen(
            ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand", enc],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
            text=True, encoding="utf-8", errors="replace", creationflags=0x08000000)  # no window
    except Exception:
        return  # only the "no sound reaches the tool" hint is lost
    for line in MEDIA_PROC.stdout:
        kind, app, status = parse_media_line(line)
        MEDIA_STATUS = status if kind == "session" else None
        if kind == "error":
            return


def chunk_limits(on_gpu, lang, yt=False, quick_draft=True, env=None):
    """(shortest, longest) piece of sound for a live lecture, in seconds. On a GPU: as always. On the CPU, a Hebrew lecture with the quick draft
    (it covers what was said since the last piece): the long pieces. Anything else - English, a YouTube video, no quick draft on this computer -
    keeps the short ones, because a longer piece means a longer stretch with no text for a question (English and YouTube have no quick draft).
    A piece never passes WHISPER_WINDOW_S, and the shortest is always shorter than the longest."""
    if on_gpu:
        return GPU_MIN_CHUNK_S, GPU_MAX_CHUNK_S
    if lang != "he" or yt or not quick_draft:
        return MIN_CHUNK_S, MAX_CHUNK_S
    e = os.environ if env is None else env

    def num(name, default):
        try:
            return float(e.get(name) or default)
        except ValueError:
            return default
    hi = min(max(num("LT_CPU_MAX_CHUNK_S", CPU_MAX_CHUNK_S), 1.0), WHISPER_WINDOW_S)
    lo = min(max(num("LT_CPU_MIN_CHUNK_S", CPU_MIN_CHUNK_S), 0.5), hi - 0.5)
    return lo, hi


def find_cut(buf, sr, min_s=MIN_CHUNK_S, max_s=MAX_CHUNK_S):
    """Index of the quietest 0.3 s window between min_s and max_s,
    so chunks are cut in a pause and not in the middle of a word."""
    win = int(0.3 * sr)
    lo, hi = int(min_s * sr), min(len(buf), int(max_s * sr))
    best_i, best_e = hi, None
    for i in range(lo, hi - win, win // 2):
        e = float(np.mean(buf[i:i + win] ** 2))
        if best_e is None or e < best_e:
            best_i, best_e = i + win // 2, e
    return best_i


# ---------- audio capture ----------
# The sound waiting to be transcribed has a ceiling. A computer too slow for the lecture would otherwise keep every second it
# could not keep up with in memory (about 11 MB for every minute of delay, stereo at 48 kHz) and fall further behind until the end.
AUDIO_QUEUE_MAX = 7000    # buffers of 2048 frames: about 5 minutes of sound. Past it, the oldest waiting sound is skipped...
AUDIO_QUEUE_KEEP = 1400   # ...down to the newest about minute, so the transcript goes on from nearly "now"


class AudioQueue(queue.Queue):
    """The queue between the sound card and the transcription, with a ceiling: when it is full the oldest waiting sound is dropped
    (all but the newest AUDIO_QUEUE_KEEP buffers). The reader finds out through gap_seen (how many buffers were dropped before the
    buffer it just took), so it can say so and give the words after the gap their own times."""

    def __init__(self, max_chunks=None, keep_chunks=None):
        super().__init__()
        self.max = AUDIO_QUEUE_MAX if max_chunks is None else max_chunks
        self.keep = AUDIO_QUEUE_KEEP if keep_chunks is None else keep_chunks
        self.gap_chunks = 0     # dropped, and the next buffer to be taken is the first one after them
        self.gap_seen = 0       # dropped before the buffer the reader just took (the reader sets it back to 0)
        self.dropped_total = 0
        self.spill = False      # keep what is dropped for the reader (a live lecture keeps it to transcribe after the lecture: KeptAudio)
        self.spilled = []

    def put(self, item, block=True, timeout=None):
        with self.mutex:
            if len(self.queue) >= self.max:
                drop = max(1, len(self.queue) - self.keep)
                for _ in range(drop):
                    gone = self.queue.popleft()
                    if self.spill:
                        self.spilled.append(gone)
                self.gap_chunks += drop
                self.dropped_total += drop
        super().put(item, block, timeout)

    def take_spilled(self):
        """The dropped buffers kept since the last call (spill on), oldest first."""
        with self.mutex:
            out, self.spilled = self.spilled, []
        return out

    def _get(self):   # (under the queue's lock: no buffer is dropped between taking one and marking the gap before it)
        item = self.queue.popleft()
        if self.gap_chunks:
            self.gap_seen += self.gap_chunks
            self.gap_chunks = 0
        return item
