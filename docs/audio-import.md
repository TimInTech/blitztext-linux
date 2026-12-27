# Audio import

Drop audio files (`.ogg`, `.opus`, `.m4a`, `.mp3`, `.wav`) onto the main window
or the read-aloud window, or choose them there with **Import audio …**. They are transcribed locally, one after another, and joined into one text
without AI processing. Up to 50 files of at most 100 MiB each. The list can be
reordered before transcription starts.

The default order below applies to dropped files. The command line option
`--transcribe` keeps the order of its arguments, so a shell pattern such as
`*.ogg` is transcribed in the shell's order.

## Default order

1. Recognised WhatsApp names, by date, then time, then running number.
2. All other names, after every recognised one, in natural order (`2` before
   `10`). This order is alphabetical, so an unrecognised `WhatsApp Audio …`
   comes before an unrecognised `WhatsApp Ptt …` whatever their dates say.
3. The modification time only decides between otherwise equal names.

A recognised name may continue after a space, `_`, `(`, `.` or `-`, for example
`name (1)`, `name (Kopie)`, `name 2` or `name_d29343aa`. Such a rest only decides
between files with the same date, time and number. A name with an impossible
date or time is treated as an other name.

For iOS names the time counts before the leading sequence number. The number
belongs to one export, so numbers from different exports cannot be compared,
while times can. The drawback: in the repeated hour of an autumn clock change,
files of one export can end up in the wrong order, assuming that the names carry
local time.

## WhatsApp file names

No official WhatsApp description of these file names was found, so the patterns
rest on third-party examples (accessed 2026-12-19). They can change with any app
version.

| Origin | Example | Evidence |
|---|---|---|
| Android media folder and chat export | `PTT-20230515-WA0001.opus` | [Flavio Copes, export on Mac](https://flaviocopes.com/apps/tutorials/open-whatsapp-chat-export-mac/) (export), [FileExt WAPTT](https://filext.com/file-extension/WAPTT) (media folder, with an extra `.waptt` suffix) |
| iOS chat export | `00000015-AUDIO-2023-05-15-07-45-00.opus` | [Flavio Copes, export on Mac](https://flaviocopes.com/apps/tutorials/open-whatsapp-chat-export-mac/) |
| Web/desktop download, voice message | `WhatsApp Ptt 2026-12-02 at 13.49.13.ogg` | [transcritor-whisper-ptBR-plus README](https://github.com/poliveiram/transcritor-whisper-ptBR-plus); [ANY.RUN report](https://any.run/report/a14e6d736e59521f63a279c994c19aa52d918d005e6ceedfa2143d5e558aa68b/5c5692c1-e779-4f53-ac8e-7d1d575c3874) (only the search result title was seen) |
| Web/desktop download, 12 hour clock | `WhatsApp Ptt 2024-11-01 at 5.32.47 AM` | [audio.com upload](https://audio.com/osama-1814393951693628/audio/whatsapp-ptt-2024-11-01-at-53247-am) (only the search result title was seen) |
| Web/desktop download, audio | `WhatsApp Audio 2020-07-15 at 06.24.54.ogg` | [Audacity forum](https://forum.audacityteam.org/t/cant-import-whatsapp-ogg-file/57987) |
| Web/desktop download, **image**: French word, hash suffix | `WhatsApp Image 2024-02-01 à 11.52.13_32fced1a.jpg` | [vinafix.com](https://vinafix.com/media/whatsapp-image-2024-02-01-at-4-22-06-pm-jpeg.13260/) |

Assumptions, not verified:

- `AUD-YYYYMMDD-WAnnnn` (audio attachments on Android): no source found. It is
  treated like `PTT-`, and both are assumed to share one counter. No source for
  that was found either; with one counter per type, mixed files would be ordered
  wrongly.
- Audio downloads are assumed to use translated words and hash suffixes like
  image downloads. German `um` and Spanish `a las` were not seen in any source.
  Any one or two words between date and time are accepted.
- Only `AM` and `PM` are read as a 12 hour clock. Other spellings such as
  `p. m.` are ignored, so afternoon files would sort as morning files.
- The date in a name is assumed to be the day of the message. It may instead be
  the day of the download: a message sent at 23:58 and downloaded at 00:05 would
  then sort under the next day.
- It is open whether the time in iOS and desktop names is that of recording,
  sending or downloading.
- The ` (1)` suffix is the usual browser and file manager convention, not a
  documented WhatsApp name.

## Limits

- Android names contain no time of day. Within one day the order follows the
  `WAnnnn` counter, assumed to match the order of the messages. A message
  downloaded late might get a higher number.
- If Android names and names with a time of day share a date, the Android files
  come first. Their real order cannot be derived from the names.
- No test with real exports was done. Before relying on the order, compare it
  for ten real voice messages, including one downloaded late.

Check the list before starting the transcription when files come from
different sources.
