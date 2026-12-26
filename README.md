# DuskTab · 暮弦

DuskTab makes a first draft of a guitar tab or chord chart from a recording. You can listen to the arrangement, change the fingering and loop a few bars while you practise.

[Try the player](https://matt1919.github.io/DuskTab/) · [中文使用指南](QUICKSTART.zh.md) · [v1.0 release](https://github.com/Matt1919/DuskTab/releases/tag/v1.0)

## Listen in the browser

| Study | Starting arrangement | Guitar |
| --- | --- | --- |
| [Red River Valley](https://matt1919.github.io/DuskTab/play/#red-river) | Steady strumming | Steel string |
| [送别 · Farewell](https://matt1919.github.io/DuskTab/play/#farewell) | Alternating bass and melody | Classical nylon |
| [Greensleeves](https://matt1919.github.io/DuskTab/play/#greensleeves) | Fingerstyle in 3/4 | Steel string |

Choose a study and press play. Switch between the input and the arrangement, or try a clean electric guitar while the music plays. The player works in Chinese and English.

The [three inputs](docs/STUDIES.md) are short synthesized performances. Their transcriptions were computed in advance. Upload and microphone recording are available in the local app.

[![Red River Valley with chord changes and strumming directions](docs/player.png)](https://matt1919.github.io/DuskTab/play/#red-river)

## Use your own music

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

New DuskTab code in v1.0 is available for **noncommercial use** under the [PolyForm Noncommercial License 1.0.0](LICENSE). See the [scope and previous MIT terms](NOTICE.md). The [sound banks](src/guitar_poc/sounds/README.md), [third-party components](THIRD_PARTY.md) and [stem editor examples](ATTRIBUTION.md) have their own licenses.
