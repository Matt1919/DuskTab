# Stem review and MIDI editing

[Back to DuskTab](../README.md) · [Sample credits](../ATTRIBUTION.md)

![Stem and note editor](demo-screenshot.png)

Open the [live demo](https://matt1919.github.io/guitar-transcription-poc/demo/). Choose a sample, compare the mixture / extracted guitar / residual audio, edit note events, and export JSON or MIDI. The site uses **precomputed model outputs**; browser interactions are live. It does not upload audio or run the AI models in your browser.

For an offline presentation, download this repository and open `demo/index.html` directly. Everything needed for sample playback and editing is included; no CDN, API key or server is required. External documentation links need internet access.

Three 10-second examples are included:

| Example | What to try |
| --- | --- |
| Guitar + vocals | Compare stems; review 51 raw note candidates; edit and export. |
| Weak guitar | A deliberate failure example: the gate removes all 73 raw candidates. Use **Restore all** to recover them. |
| No guitar | The gate removes 14 false note candidates. Raw events remain available. |

## What works now

```text
Audio → Demucs htdemucs_6s guitar stem → CLAP + energy gate
      → Basic Pitch ONNX → editable note events → MIDI
```

- Guitar instrument-class extraction, including mixtures with vocals.
- A frozen, 10-second-window gate with a recoverable raw-note track.
- Manual pitch, timing, velocity and keep/remove editing.
- Local WAV inference and browser MIDI / JSON export.

This note path does not identify a specific guitarist among multiple guitars. Separation can retain other instruments, note estimates can be wrong, and the gate can remove a real weak guitar. Its quantitative evaluation uses controlled mixtures.

## Install and run local note inference

Validated configuration: Windows, **Python 3.11**, NVIDIA RTX 5070 (12 GB), CUDA-enabled PyTorch 2.11.0. This release's `analyze` command requires CUDA. macOS, CPU-only inference and other GPUs have not been validated. Allow several GB for dependencies and pretrained model caches; first use needs internet access. **On Windows, keep the clone / virtual-environment path short** (for example `C:\dev\guitar-poc`); TensorFlow's bundled headers can exceed Windows' legacy path limit in deeply nested folders.

```powershell
git clone https://github.com/Matt1919/guitar-transcription-poc.git
cd guitar-transcription-poc
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install torch==2.11.0 torchvision==0.26.0 torchaudio==2.11.0 --index-url https://download.pytorch.org/whl/cu128
.venv\Scripts\python -m pip install -r requirements-inference.txt
.venv\Scripts\python -m pip install .
.venv\Scripts\python -m pip check
.venv\Scripts\guitar-poc analyze demo/samples/tes01_vocal/mixture.wav --out output/my-review
```

Open `output/my-review/review.html`. The output directory must be new or empty, so previous edits are not overwritten. Use `--mode review` to initially keep every note; the default `filter` mode applies the frozen gate but preserves `raw.json` and `raw.mid`.

After editing in either browser interface, export JSON and convert it through the installed package:

```powershell
.venv\Scripts\guitar-poc apply path/to/corrected-notes.json --out output/corrected
```

The CLI validates numeric ranges and writes `corrected.mid`. For only this conversion command, `pip install .` is sufficient; the heavy inference requirements are optional.

Models download from their upstream hosts. The program downloads CLAP’s 2.35 GB checkpoint separately and checks its SHA256 digest before loading. The default cache is `~/.cache/guitar-poc`. Optional environment variables:

| Variable | Purpose |
| --- | --- |
| `GUITAR_POC_CACHE` | Root for model and Numba caches. |
| `GUITAR_POC_CLAP_CHECKPOINT` | Reuse an existing official CLAP checkpoint; checksum is still verified. |
| `HF_HOME`, `TORCH_HOME` | Reuse existing upstream model caches. |
| `HF_HUB_OFFLINE=1` | Use already downloaded Hugging Face resources only. |

Basic Pitch 0.4.0 declares TensorFlow as a dependency on Python 3.11. This installation keeps that dependency satisfied, but inference explicitly selects **ONNX Runtime**. The environment therefore includes TensorFlow even though transcription does not use it.

## Evidence and reproducibility

A threshold was selected on 56 calibration clips and frozen before evaluating 56 held-out clips. Guitarists, vocal singers and background tracks are disjoint between calibration and test. Multiple conditions share source recordings, so these are **correlated clips**, not 56 independent songs.

| Held-out metric | Result |
| --- | --- |
| Guitar-present clips retained | 39 / 40 |
| No-guitar clips rejected | 16 / 16 |
| False note count on those no-guitar clips | 618 → 0 |
| Mean positive onset F1, before → after gate | 0.526 → 0.520 |

The old regression set still contains a no-guitar failure with **231 false notes retained**. These results do not establish general accuracy or the ability to produce playable arrangements. See [evaluation details](../evaluation/README.md), including source manifests and per-clip scores. [Release validation](../VALIDATION.md) describes installation and interaction checks separately from model evaluation.
