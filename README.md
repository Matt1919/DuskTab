# DuskTab · 暮弦

DuskTab makes a first draft of a guitar tab or chord chart from a recording. You can listen to the arrangement, change the fingering and loop a few bars while you practise.

[Transcribe a recording](https://matt1919.github.io/DuskTab/transcribe/) · [Listen to the studies](https://matt1919.github.io/DuskTab/) · [中文使用指南](QUICKSTART.zh.md) · [v1.0 release](https://github.com/Matt1919/DuskTab/releases/tag/v1.0)

## Transcribe in the browser

[Choose a recording](https://matt1919.github.io/DuskTab/transcribe/) or drop it on the page. Start with a clear solo guitar. The page downloads the model and the selected guitar samples. Audio stays in your browser. Try MP3, WAV or FLAC, up to six minutes and 120 MB.

The tab and the guitar playback use the same notes. Click a fret to seek. Compare the original and the fitted performance, play both together, or listen with the original on the left and guitar on the right. The strength slider adjusts dynamics and sustain. You can save the fitted guitar as WAV and print the tab to PDF.

The browser runs the small guitar model without stem separation. On three solo recordings, note F1 ranged from 72.6% to 81.3%. Exact fingering is harder. On eight synthetic band excerpts the score fell from 77.6% for isolated guitar to 40.0% for the full mix. [Test conditions and counts](evaluation/WEB.md).

## Listen in the browser

| Study | Starting arrangement | Guitar |
| --- | --- | --- |
| [Red River Valley](https://matt1919.github.io/DuskTab/play/#red-river) | Steady strumming | Steel string |
| [送别 · Farewell](https://matt1919.github.io/DuskTab/play/#farewell) | Alternating bass and melody | Classical nylon |
| [Greensleeves](https://matt1919.github.io/DuskTab/play/#greensleeves) | Fingerstyle in 3/4 | Steel string |

Choose a study and press play. Switch between the input and the arrangement, or try a clean electric guitar while the music plays. The player works in Chinese and English.

The [three inputs](docs/STUDIES.md) are short synthesized performances. Their transcriptions were computed in advance. The [upload page](https://matt1919.github.io/DuskTab/transcribe/) can also transcribe the first study again from its audio.

[![Red River Valley with chord changes and strumming directions](docs/player.png)](https://matt1919.github.io/DuskTab/play/#red-river)

## Local app for microphone input, chord charts and full mixes

The local app accepts MP3, WAV and FLAC files. For solo guitar, try **Note tab**. For a song with vocals, start with the chord chart. You can specify the chords you know, whether you play barre chords and how much time you need to change positions.

Analysis runs on your computer. The first run downloads model files. You don't need a ChatGPT account or an API key. Saved HTML charts include the input recording and any lyrics you supplied. Check their contents before sharing.

### Windows setup

Use Python 3.11 and Git. In PowerShell, run the following commands from a short path. The second install command supplies the Basic Pitch ONNX model.

```powershell
git clone --branch v1.0 https://github.com/Matt1919/DuskTab.git
cd DuskTab
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install ".[chart]"
.\.venv\Scripts\python.exe -m pip install --no-deps basic-pitch==0.4.0
```

Replace `song.wav` with a recording you can use. Run the first command once for each input type you need. Use `solo` for a single guitar or `mix` for a full song. Choose a new output folder each time.

```powershell
.\.venv\Scripts\guitar-poc.exe chart song.wav --scene solo --models output/sources --out output/first-song
.\.venv\Scripts\dusktab.exe --models output/sources
```

The second command starts the local app. Use it again to reopen your song library. [Installation and recording guide in Chinese](QUICKSTART.zh.md#install).

## What to check by ear

The same pitch can be played on several strings. The suggested positions are estimates. Fast repeated notes can be merged, and a strong vocal or a second guitar can affect the chords. For a band recording, the app combines guitar parts for one player.

Legato is the default. The optional ornaments on solo and Drop D tabs are experimental, particularly slides and vibrato. The [playback checks](evaluation/V10.md) cover 57 excerpts. [Note transcription results](evaluation/V09.md) are reported separately.

## License

New DuskTab code in v1.0 and the browser transcription page is available for **noncommercial use** under the [PolyForm Noncommercial License 1.0.0](LICENSE). See the [scope and previous MIT terms](NOTICE.md). The [sound banks](src/guitar_poc/sounds/README.md), [third-party components](THIRD_PARTY.md) and [stem editor examples](ATTRIBUTION.md) have their own licenses.
