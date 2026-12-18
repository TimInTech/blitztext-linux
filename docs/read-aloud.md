# Read aloud: player, export and audio cache

How the **Read aloud…** window works, where its audio is stored, and what to expect when several windows are open.

## Using the window

- Paste or type text, then press **Read aloud**. Provider (Piper locally, or OpenAI Cloud TTS), voice, and model are behind the collapsed **Read-aloud settings** toggle; speed is chosen next to the player.
- The player shows play/pause, ±10 s, a seekable progress bar, and highlights the paragraph being read.
- Shortcuts: <kbd>Ctrl</kbd>+<kbd>Space</kbd> play/pause, <kbd>Alt</kbd>+<kbd>←</kbd>/<kbd>→</kbd> skip, <kbd>Ctrl</kbd>+<kbd>E</kbd> export.
- **Export** saves WAV directly; MP3 and Ogg Opus need `ffmpeg` (otherwise those entries are disabled).
- Export does not synthesize a second time: it uses the paragraphs already generated for playback. If you export first, playback afterwards reuses the exported audio. If playback is still generating, export waits for the running synthesis.
- Jumping (seek bar, skip) only moves within audio that already exists. If the target paragraph is not generated yet, the player waits for it; seeking itself never starts a synthesis.

## Audio cache

This cache holds generated speech only. It is separate from the dictation cache (see [dictation-cache.md](dictation-cache.md)).

| Aspect | Behaviour |
| :--- | :--- |
| Unit | One WAV file per paragraph (long paragraphs are split at sentence boundaries, at most 1200 characters per piece). |
| Key | Normalized text plus provider, voice, speed, model, and engine version. Changing any of these produces new audio; whitespace-only edits keep the key. Editing one paragraph regenerates only that paragraph. A replaced Piper model file invalidates its audio. |
| Location | `/run/user/<uid>/blitztext-linux/tts-cache/` (the per-user runtime tmpfs). Fallback (only if that directory is missing or not private to you): `<system temp dir>/blitztext-linux-<uid>/blitztext-linux/tts-cache/`, usually `/tmp/...`. |
| Permissions | Directory `0700`, files `0600`. |
| Lifetime | In the normal case (`/run/user/<uid>`) the tmpfs is cleared at logout or reboot. The temp-directory fallback is **not guaranteed** to be cleared at logout (it may live on disk and survive until reboot or the system's temp cleanup), so clear it yourself if the text is sensitive. Nothing is written to your home directory by the cache. |
| Size limit | **256 MiB**. When a new paragraph pushes the total over the limit, the least recently used files are deleted first (by modification time; playing or exporting a paragraph refreshes it). |

### Clearing the cache

There is no button. Delete the files while no Read aloud window is generating audio:

```bash
rm -f "/run/user/$(id -u)/blitztext-linux/tts-cache/"*.wav
# only if the temp-directory fallback is in use:
rm -f "${TMPDIR:-/tmp}/blitztext-linux-$(id -u)/blitztext-linux/tts-cache/"*.wav
```

Logging out or rebooting also clears the `/run/user` location.

Open windows notice missing files and regenerate only those paragraphs the next time you play or export.

### Several windows and open documents

Audio belonging to the text currently open in a Read aloud window is **protected from eviction** (reference counted per paragraph). Two windows with the same text protect the same files; the protection ends only when both are closed. It is also released when a window is closed with the close button or <kbd>Esc</kbd>, or when you edit the text so that paragraphs are no longer part of the playlist. A paragraph that is still being synthesized is never evicted either.

## Known limits

- Protected audio can temporarily push the cache above 256 MiB; very long texts in open windows are not evicted to make room.
- Because the default cache is cleared at logout and reboot, previously read texts are generated again in the next session. For Cloud TTS this means the text is sent to the provider again (see [privacy](privacy.md)).
- A synthesis that finishes after you pressed stop is still stored (the audio is valid and a cloud request was already made).
- The cache is private to each user and not cleaned up by the app on exit; leftovers are removed by the tmpfs lifecycle (`/run/user` case) or by the commands above.
