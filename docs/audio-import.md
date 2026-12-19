# Audio import

Drop audio files (`.ogg`, `.opus`, `.m4a`, `.mp3`, `.wav`) onto the main window.
They are transcribed locally, one after another, and joined into one text
without AI processing. Up to 50 files of at most 100 MiB each. The list can be
reordered before transcription starts.

## Default order

1. Recognised WhatsApp names, by date, then time or running number.
2. All other names, in natural order (`2` before `10`).
3. The modification time only decides between otherwise equal names.

A copy such as `name (1).opus` follows its original.

## WhatsApp file names

No official WhatsApp description of these file names was found, so the patterns
rest on third-party examples (accessed 2026-12-19). They can change with any app
version.

| Origin | Example | Evidence |
|---|---|---|
| Android media folder and chat export | `PTT-20230515-WA0001.opus` | [Flavio Copes, export on Mac](https://flaviocopes.com/apps/tutorials/open-whatsapp-chat-export-mac/) (export), [FileExt WAPTT](https://filext.com/file-extension/WAPTT) (media folder, with an extra `.waptt` suffix) |
| iOS chat export | `00000015-AUDIO-2023-05-15-07-45-00.opus` | [Flavio Copes, export on Mac](https://flaviocopes.com/apps/tutorials/open-whatsapp-chat-export-mac/) |
| Web/desktop download, voice message | `WhatsApp Ptt 2024-06-17 at 16.21.38.ogg` | [ANY.RUN report](https://any.run/report/a14e6d736e59521f63a279c994c19aa52d918d005e6ceedfa2143d5e558aa68b/5c5692c1-e779-4f53-ac8e-7d1d575c3874) (only the search result title was seen) |
| Web/desktop download, 12 hour clock | `WhatsApp Ptt 2024-11-01 at 5.32.47 AM` | [audio.com upload](https://audio.com/osama-1814393951693628/audio/whatsapp-ptt-2024-11-01-at-53247-am) (only the search result title was seen) |
| Web/desktop download, audio | `WhatsApp Audio 2020-07-15 at 06.24.54.ogg` | [Audacity forum](https://forum.audacityteam.org/t/cant-import-whatsapp-ogg-file/57987) (only the search result summary was seen) |

Not verified:

- `AUD-YYYYMMDD-WAnnnn` (audio attachments on Android): no source found. It is
  treated like `PTT-`.
- The ` (1)` suffix is the usual browser and file manager convention, not a
  documented WhatsApp name.
- Download names with a translated word instead of `at` are not recognised;
  they are sorted as unknown names.

## Limits

- Android names contain no time of day. Within one day the order follows the
  `WAnnnn` counter, assumed to match the order of the messages. A message
  downloaded late might get a higher number.
- If Android names and names with a time of day share a date, the Android files
  come first. Their real order cannot be derived from the names.

Check the list before starting the transcription when files come from
different sources.
