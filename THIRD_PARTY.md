# Third-party components

## DuskTab v1.0 distribution

The three [practice studies](docs/STUDIES.md) include newly synthesized guitar audio and computed charts. [Sample credits](ATTRIBUTION.md) cover the separate stem editor.

The private bar study uses [GuitarSet](https://zenodo.org/records/3371780) performances and annotations and the [GAPS dataset](https://huggingface.co/datasets/xavriley/GAPS) aligned scores and recordings. Credits and source links for the three Chinese tab excerpts are recorded in [evaluation/V06.md](evaluation/V06.md). The separate offline evaluation uses TinySoundFont 0.3.7 and the TimGM6mb soundfont supplied with pretty_midi. The application does not require TinySoundFont. Local charts and review pages contain sound. The distributable source archive omits these dataset assets, recordings and derived rehearsal files.

The current local studio is for personal evaluation. The upstream code repositories for [Beat This!](https://github.com/CPJKU/beat_this), [BTC](https://github.com/jayg996/BTC-ISMIR19) and [Demucs](https://github.com/facebookresearch/demucs) display MIT licenses. [Klangio GST](https://github.com/Klangio/guitar-strumming-transcription) displays Apache 2.0. Keep the applicable notices with copies. Commercial redistribution of every pretrained checkpoint, the complete runtime and third-party recordings has not been cleared. Review each separately before release. The source archive excludes downloaded checkpoints and private songbooks.

The three local integration recordings and lyrics are credited to Josh Woodward. The source URLs and derivative changes are listed in [evaluation/SONGS.md](evaluation/SONGS.md). The [CC BY 4.0 deed](https://creativecommons.org/licenses/by/4.0/) describes attribution, license links and indicating modifications. The studio does not infer rights to new user inputs. Each saved HTML sheet contains the input recording and supplied lyrics. Check permissions before sharing.

## Song analysis

- The chart workflow uses the [Basic Pitch](https://github.com/spotify/basic-pitch) 0.4.0 ICASSP 2022 ONNX model from the separately installed package. `pitch.py` verifies the SHA-256 digest before loading and implements windowing, onset detection and duration estimates locally. The Basic Pitch checkpoint is installed separately.

- [Beat This!](https://github.com/CPJKU/beat_this) 1.1.0, checkpoint final0, beat and downbeat estimates from the mix.
- [BTC](https://github.com/jayg996/BTC-ISMIR19/tree/2682317be668032e6e4b269ded36adaa2ad57df0) major/minor checkpoint. The two inference modules in `vendor/` use local imports, omit the training entry point and update the NumPy float type. See `LICENSE.BTC` for the MIT notice.
- [Klangio GST](https://github.com/Klangio/guitar-strumming-transcription/tree/929e403f3256b055c1eea27064ae39f36905359e) with-chords checkpoint. `vendor/strumming.py` retains its inference network and omits the unused class. See `LICENSE.GST` (Apache 2.0). The peak selection, timing grid and fallback strokes are project code.
- [PyTorch wav2vec 2.0 ASR base 960h](https://docs.pytorch.org/audio/stable/generated/torchaudio.pipelines.WAV2VEC2_ASR_BASE_960H.html) provides English acoustic emissions for optional lyric alignment.

The chart models are loaded separately. `song_models.py` lists their URLs and pinned SHA256 digests, validated before deserialization. The Demucs loader retains its upstream model cache. Only the locally trained v0.8 guitar network is included. The optional song inputs and their CC BY 4.0 credits are documented in [evaluation/SONGS.md](evaluation/SONGS.md).

## Original note workflow

| Component | Use | Code license / source |
| --- | --- | --- |
| [Demucs](https://github.com/facebookresearch/demucs), 4.1.0 | Six-source guitar extraction (`htdemucs_6s`) | MIT; installed separately |
| [Basic Pitch](https://github.com/spotify/basic-pitch), 0.4.0 | Polyphonic note transcription via ONNX | Apache 2.0; installed separately with its model |
| [AudioSep](https://github.com/Audio-AGI/AudioSep) CLAP encoder | Guitar-vs-other text/audio similarity | MIT; encoder subset vendored from commit `944583f18b84589dc965de3ad77525c945334252` |
| [LAION CLAP](https://github.com/LAION-AI/CLAP) | Underlying audio/text architecture and checkpoint | Upstream repository uses CC0 1.0; included through AudioSep |
| [OpenCLIP](https://github.com/mlfoundations/open_clip) / [OpenAI CLIP](https://github.com/openai/CLIP) | Upstream model utilities and tokenizer lineage | MIT notices retained in `src/guitar_poc/vendor/` |

## Vendored source changes

`src/guitar_poc/vendor/` contains AudioSep's CLAP encoder, `open_clip` directory and two audio-feature routines extracted from `models/CLAP/training/data.py`. Training/data-loader imports were omitted. Import paths are package-relative. The pretrained factory permits `weights_only=False` only for the official CLAP checkpoint that our loader verifies first; it removes the legacy, nonpersistent `text_branch.embeddings.position_ids` buffer before strict state loading. Numba's Unix `/tmp/` setting was replaced with `setdefault` and a portable temporary directory. Upstream license notices are preserved alongside this code.

## Checkpoints and scope

The player and exported sheets use [three compact sample banks](src/guitar_poc/sounds/README.md). The steel-string bank retains GPL v3 or later and the [FreePats exception](src/guitar_poc/sounds/STEEL.txt). The Spanish classical and clean electric banks are CC0 1.0. Their license texts and production notes accompany the data files and exported charts. The application license places no restrictions on these separate banks.

The v0.8 acoustic guitar network in `src/guitar_poc/guitar08.onnx` was trained locally on 172 microphone recordings and string annotations from [GuitarSet](https://zenodo.org/records/3371780) by Qingyang Xi and collaborators. Another 42 recordings were used for validation. See `evaluation/v08-split.json` and `examples/train08.py`. GAPS recordings and Chinese sheet excerpts were excluded. Only the locally trained network and decoder settings are bundled. Dataset recordings, original scores and private listening reports stay outside the archive.

The v0.9 default uses the same v0.8 weights with a separate post-processing step. Experiment C additionally uses 20 training performances from [GAPS](https://huggingface.co/datasets/xavriley/GAPS). Experiment D uses only the original training set. See [the experiment design](evaluation/v09-design.json) for the additional training and test IDs. The C and D checkpoints, GAPS audio, MIDI, score files and embedded listening tests remain local.

The previous v0.7 verifier was fitted on twelve GuitarSet recordings. See `evaluation/v07-split.json` and `examples/calibrate07.py`.

No downloaded Demucs or CLAP weights are redistributed in this repository. Demucs obtains weights from [adefossez/HTDemucs-6s](https://huggingface.co/adefossez/HTDemucs-6s). CLAP uses the [official AudioSep-hosted checkpoint](https://huggingface.co/spaces/Audio-AGI/AudioSep/blob/main/checkpoint/music_speech_audioset_epoch_15_esc_89.98.pt), verified with SHA256 `51c68f12f9d7ea25fdaaccf741ec7f81e93ee594455410f3bca4f47f88d8e006`. RoBERTa resources are obtained through Transformers.

Upstream code, model weights, training data and input recordings are distinct rights categories. The HTDemucs-6s model card did not expose an explicit license field when checked for this release; this project does not infer a blanket commercial checkpoint license from the Demucs code license. Consult checkpoint providers before commercial deployment. Banquet weights, full datasets and commercial recordings are excluded.

The [license notice](NOTICE.md) distinguishes new PolyForm Noncommercial code from the previous MIT release. Sample-specific credits are in [ATTRIBUTION.md](ATTRIBUTION.md).
