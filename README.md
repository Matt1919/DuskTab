# DuskTab · 暮弦

Turn a recording into a guitar tab or a playable accompaniment. Listen to the same passage as a strum, a picking pattern or the notes detected in the performance.

[Try the player](https://matt1919.github.io/guitar-transcription-poc/) · [中文使用指南](QUICKSTART.zh.md) · [Evaluation](evaluation/V08.md) · [Model and audio credits](THIRD_PARTY.md)

[![DuskTab song selection and practice levels](docs/dusktab.png)](https://matt1919.github.io/guitar-transcription-poc/)

## Play a study

Start with [Red River Valley](https://matt1919.github.io/guitar-transcription-poc/play/#red-river) for a steady strum. Try [送别 · Farewell](https://matt1919.github.io/guitar-transcription-poc/play/#farewell) to alternate bass and melody. Move to [Greensleeves](https://matt1919.github.io/guitar-transcription-poc/play/#greensleeves) for three-beat fingerstyle.

Choose **English** or **中文**. Loop four bars, change the playing style and switch between the input and the arrangement. The browser runs the arranger and plays precomputed transcriptions of three synthesized guitar studies. The [study notes](docs/STUDIES.md) document the recording method, difficulty estimates and the corrected tempo in Greensleeves.

![Red River Valley in the strumming view](docs/player.png)

## Use your own recording

The local studio accepts MP3, WAV, FLAC and microphone input. It runs on your computer with downloaded models. No ChatGPT API key is required. Saved charts embed the source audio and any supplied lyrics.

- **Solo acoustic and Drop D** use a small convolutional network to detect attacks, sustain and likely strings. A fingering search considers fret span, string conflicts and movement between positions.
- **Full mixes, voice with guitar and bands** use a separate accompaniment pipeline. Multiple guitars are combined for one player. Choose the electric preset for a clean electric guitar track.
- **Practice settings** adapt chord shapes, barre use, capo position and time for chord changes. Export an offline page, a performance JSON file or a printable chart.

### Install

Use Python 3.11 in a short path on Windows. The chart workflow uses ONNX Runtime to load the Basic Pitch model. The second pip command below retrieves that model package without installing the separate TensorFlow stack. For a GPU, install matching PyTorch and torchaudio builds first.

```powershell
git clone https://github.com/Matt1919/guitar-transcription-poc.git
cd guitar-transcription-poc
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install ".[chart]"
.\.venv\Scripts\python.exe -m pip install --no-deps basic-pitch==0.4.0
```

Run one chart from a recording you can use to populate the model cache. Replace `song.wav` with the path to your file. Choose a new output directory for every run. For voice and guitar, use `--scene folk`. For a solo only, use `--scene solo`. The first mix run also downloads the separation model.

```powershell
.\.venv\Scripts\guitar-poc.exe chart song.wav --scene mix --models output/sources --out output/first-song
.\.venv\Scripts\dusktab.exe --models output/sources --demo play/index.html
```

The studio starts on a random loopback port. Its analysis worker expects cached models. To enable automatic English lyric alignment, first run the chart command with an English TXT file via `--lyrics`. Timed LRC files work without alignment. See the [local studio](docs/studio.png) and [setup notes](QUICKSTART.zh.md).

## Measured performance

Note F1 requires matching sounding pitch, octave and onset within 50 ms, one to one. Each row pools events across the group. The last row is a subset of the eight external recordings.

| Evaluation set | Recordings | v0.7 | v0.8 |
|---|---:|---:|---:|
| Previous material | 27 | 80.0% | 83.8% |
| Held-out GuitarSet player and tune families | 12 | 81.0% | 88.2% |
| External acoustic performances | 8 | 81.5% | 82.3% |
| Final holdout after decoder changes | 3 | 80.1% | 80.5% |

The twelve GuitarSet clips come from one guitarist. On external recordings the gain was smaller, and bar-line F1 remained at 44.9%. Across the 47 primary examples, repeated false attacks increased from 1,188 to 1,217 even as more real repeated notes were recovered. Treat the output as a draft, especially for flexible tempo, dense overtones or several instruments.

[Per-recording CSV](evaluation/v08-tracks.csv) · [Experiment and limitations](evaluation/V08.md) · [Split manifest](evaluation/v08-split.json) · [Network training](examples/train08.py)

## Development

Run `python -m unittest discover -s tests -v` in the installed environment. Node.js 18+ enables the browser arranger checks. [Rebuild the examples](docs/STUDIES.md) or open `play/index.html` directly offline.

The earlier [stem and MIDI editor](https://matt1919.github.io/guitar-transcription-poc/demo/) remains available with its own [installation and evaluation notes](docs/MIDI.md).

## License

Original source code is distributed under the [MIT license](LICENSE). The repository includes the locally trained guitar network. Other model checkpoints are downloaded separately. See [third-party notices](THIRD_PARTY.md), [study sources](docs/STUDIES.md) and [legacy sample credits](ATTRIBUTION.md).
