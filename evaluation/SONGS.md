# Full-song integration checks

## v0.5 · 三首原录音与 v0.4 的对照

三首原始 MP3 都重新跑了分轨、拍点、和弦、扫弦和音符分析。核对了音频 SHA-256、每拍时间、v0.4 原始编配脚本与页面 A 版的事件。三首歌的基础大小三和弦仍沿用原判定，改动集中在拨弦音高、起音、延音、扫弦范围和部分扩展指法。原录音和歌词的来源见本页下方。

### 分解和弦的音高吻合度

统一使用分解和弦、原速、还原度 100、自动夹位、关闭难度适配。只看两版都拨弦的相同节奏格。用独立于 Basic Pitch 输出的频谱计算检查该格所拨音高。

| 歌名 | 相同节奏格 | v0.4 命中 | v0.5 命中 | 建议试听 |
|---|---:|---:|---:|---|
| Ode to February | 867 | 490（56.5%） | 774（89.3%） | 第 3 小节分解，G 与 Gadd9 |
| Little Miss Lovely Eyes | 1,018 | 595（58.4%） | 777（76.3%） | 第 105 小节原曲律动，1 → 7 次 |
| Perfect Recipe | 868 | 304（35.0%） | 467（53.8%） | 第 12 小节原曲律动，1 → 4 次 |

用每个固定格点之后的 160 毫秒吉他分轨做 Hann 窗、8192 点 FFT。若目标音高半个半音以内存在谱峰，且幅度至少为 78–1050 Hz 最强峰的 20%，计一次命中。过静或尾端不足窗口的格子保留在分母中，记为未命中。检查了分轨与本次分析的 50 毫秒响度曲线，三首相关系数均高于 0.999。

这个指标反映所选音高在同一段分轨中的声学支持。模型和检查看的是同一段音频，泛音、串音、分轨误差和延音都可能造成误判。它不能衡量原吉他手实际拨了哪根弦、起音是否准确或整曲和弦正确率。三首都是同一作者，样本不足以推断其他风格。

沿用下方 v0.4 的作者谱对照，《Ode to February》的 10 个已知位置两版均为 **9/10**。第 20 小节作者标 D/F#，本录音的低音证据不足，仍给 D。其他两首缺少逐拍真值。新增扩展候选覆盖 2、8、3 个小节，未逐个获得作者确认。

### 原曲律动

固定还原度 100，不做个人适配。保留原来每个映射到谱面的扫弦和闷音，在空格尝试加入置信度较高且当前指法确实能按出的音。下表另在新增音的实际播放起点做同样的频谱检查。

| 歌名 | 总拨扫次数 v0.4 → v0.5 | 有谱峰支持的新增音 | 零拨扫小节 v0.4 → v0.5 |
|---|---:|---:|---:|
| Ode to February | 851 → 901 | 49 / 50 | 1 → 1 |
| Little Miss Lovely Eyes | 695 → 886 | 182 / 191 | 0 → 0 |
| Perfect Recipe | 253 → 373 | 110 / 120 | 23 → 6 |

《Perfect Recipe》原来标记为扫弦稀疏的 42 小节中，有 21 小节现在至少能奏出两次。保留「稀疏」标记提醒扫弦证据有限。每首曲目的 A-B.wav 由页面同一合成器按示例小节和下一小节渲染，先旧后新，不叠加原唱。

### 个人适配的代价

以下仅为测试档案，选择 C、D、E、G、A、Dm、Em、Am，不能大横按，移动两品需要 0.6 秒。遇到陌生指法保留根音。固定扫弦、还原度 60、自动夹位和原速。分数越低，按规则估计操作越容易。两版关闭适配的难度分相同。

| 歌名 | 原分 → 适配后 | 夹位 | 已会指法覆盖拍数 | 仅根音 | 过快换把 | 为换把减掉的拨扫，0.6 秒 / 0.25 秒 |
|---|---:|---:|---:|---:|---:|---:|
| Ode to February | 44 → 34 | 5 | 288 / 296 | 8 拍 | 0 | 68 / 0 |
| Little Miss Lovely Eyes | 48 → 37 | 0 | 477 / 497 | 20 拍 | 5 | 190 / 35 |
| Perfect Recipe | 55 → 34 | 2 | 352 / 434 | 82 拍 | 1 | 121 / 12 |

横按估计按指法最低按品在连续琴弦上覆盖的跨度计算，四弦起视为大横按。候选夹位的成本优先惩罚不会的指法，其次考虑过快的换把、被删拨扫、扩展和弦简化、左手难度和夹位高度。换把所需时间按个人两品时间乘以 `0.4 + 0.25 × 品差 + 0.05 × 变化弦数 + 0.2 × 目标有大横按` 估计。尽量保留每次换和弦的第一下。仍然偏快时显示位置和可用的慢练速度。分数和速度模型尚未用真人演奏数据校准。

### 复核

从项目根目录运行 `python examples/compare_audio.py output/qa-v05/old.cjs`。需要两版保存的曲谱、与分析对齐的 `output/sources/*.guitar.wav` 以及从 v0.4 源码包提取的 `arranger.js`。本次用原脚本校验过三种比较设置下旧版与页面基线的拨弦事件。省略参数会用当前编配器重放 v0.4 数据，无法独立校验旧版编配器。结果写入 `output/qa-v05/compare.json`。

本机 Chrome 测试覆盖导入整首《Perfect Recipe》、短音频带 LRC、模拟麦克风、个人档案保存和恢复、A/B 切换、从对照返回、手动夹位与离线谱。整首导入的 109 个小节与批处理结果逐项一致。测试未使用物理麦克风，窄屏检查只验证浏览器排版。

## v0.4 · Multi-track review and playability

The same three MP3s were run through the full CUDA pipeline again. The check compared the saved v0.3 grids and v0.4 at original speed, strum, 60 detail and automatic capo. The audio digests, bar starts and detected stroke patterns matched. Run `node examples/compare_versions.cjs` with both output folders present to reproduce the differences.

| Song | Guitar votes agreeing with mix | New inversion bars | Changed triad beats | Sparse bars | Difficulty before / after easy mode |
|---|---:|---:|---:|---:|---:|
| Ode to February | 91.6% of 762 | 4 | 1 | 0 | 44 / 27 |
| Little Miss Lovely Eyes | 77.3% of 516 | 8 | 0 | 2 | 48 / 33 |
| Perfect Recipe | 23.5% of 68 | 0 | 0 | 42 | 55 / 33 |

The percentages measure agreement between the two model outputs on filtered votes. They cannot establish accuracy. The new decoder uses the existing weights. It checks GST guitar votes against BTC predictions, restricts changes to plausible alternatives on weak beats and considers a separate bass stem. With fewer than six strong votes or agreement below 62%, the decoder keeps the original progression. Guitar low notes must persist across at least two beats of a chord with supporting votes. A clear conflicting bass line vetoes an inversion. Only supported chord shapes are played as inversions. Rules and thresholds are heuristic.

The [author's chart for Ode to February](https://archive.org/details/josh-woodward-ode-to-february) gives capo 5 and a verse chord list without exact times. We manually mapped its ten changes to first beats of bars 7, 8, 9, 11, 12, 13, 15, 17, 19 and 20. The old and updated shapes matched 8 and 9 of those ten labels respectively. Bar 12 now displays D/F# and plays the lower bass. Bar 20 remains D. This was a development example inspected during tuning. The check excludes other beats, including the extra change within bar 13. The F to C revision on beat three of bar 33 remains unverified.

For Little Miss Lovely Eyes, G/B was proposed in bars 9, 21, 25, 45, 49, 61, 101 and 102. For Perfect Recipe the low agreement prevented changes. Neither has independent time-aligned chord labels here. No general improvement percentage is claimed. Sparse strokes remain a limitation.

The Windows launcher was exercised in an isolated headless Chrome session. File import, optional LRC, microphone capture using a prerecorded test input, automatic sheet creation, playback and speed/arrangement controls were checked. The physical microphone and noisy environments were not evaluated. A/B mode loops the same bar and forces a common picking style, detail and auto capo to isolate the audible change.

### Scoring assumptions

- Each left-hand grip estimates a hand anchor from the first fretted position. Points include five per estimated finger, four per fret of reach, a barre surcharge of 9 or 22 and a higher-position surcharge capped at 10. Changes add three per altered string, scaled by time. The move component is `round(min(30, 5 × distance) × clamp(0.5 / seconds, 0.7, 1.6))`. At a half-second gap, 3 to 5 costs 10, and 3 to 9 costs 30. The maximum left-hand action represents each bar.
- Right-hand cost uses eight times attacks per second plus twice the fastest local rate. Offbeats, mutes and skipped strings add weighted counts normalized by attacks. Both hands are capped at 100. Rests are excluded from the song summary. Each hand's summary is 65% mean and 35% 90th percentile. Overall weight is 55% left, 45% right.
- Easy mode compares up to 24 alternatives with a score penalty of 0.09 per lost detail point and 0.22 per capo fret. It respects a manual capo. The score is a reproducible heuristic without individual calibration. A lower result verifies the optimizer's own objective only.

## v0.3 · Live comparison

All three full vocal mixes were reanalyzed, including a fresh guitar energy envelope and alignment of the supplied lyrics. The offline book uses the same inputs and licenses as the v0.2 table below. Automatic capo selection kept the source pitch classes. The counts below refer to right-hand actions in each generated plan. A multi-string stroke counts as one action.

| Track | Auto capo | Strum 0 / 60 / 100 | Pick 0 / 60 / 100 | Mixed bars, pick / strum | Recorded rhythm at 100 |
|---|---:|---:|---:|---:|---:|
| Ode to February | 5 | 296 / 457 / 866 | 296 / 592 / 867 | 36 / 40 | 851 |
| Little Miss Lovely Eyes | 0 | 497 / 766 / 926 | 497 / 994 / 1018 | 64 / 61 | 695 |
| Perfect Recipe | 2 | 434 / 657 / 729 | 434 / 868 / 868 | 53 / 56 | 253 |

The local integration run covered the following checks.

- All four styles and every integer slider value across three recordings yielded 1,212 plans. Checks covered ordering, bounds, playable strings, matching frets, sounding MIDI pitches and agreement between patterns and events. Recorded rhythm at 100 reproduced the grid observations. They can differ from the recorded performance.
- Headless Chrome played and switched styles inside a running loop for each song. Checks covered loop return, mixed transitions, visible picking digits, cues, tempo, capo, audio source, exported events and screen widths from 320 to 1200 px.
- Web Audio rendered 21 four-bar clips using the playback synthesizer. The samples were non-silent and within full scale. Equal event counts can still produce different timing, strings and velocities. A mixed four-bar phrase may sound identical to a single technique.
- The slider controls arrangement choices. These tests establish consistency and playback, with no independent ratings of musical fidelity. Perfect Recipe still has 42 bars with sparse strum detections.

## v0.2 · Baseline

All three recordings and lyric sources are by Josh Woodward under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The score, timing, simplified voicings and synthetic playback are derived for this project. No weights or recordings are required in Git. Run `python examples/prepare_songs.py output/inputs` from the checkout to download the originals and print the chart commands. That directory must be new.

| Recording and source | Time | BPM | Bars | Lyric cues | Bars with sparse-stroke fallback | Bars with a weak chord |
|---|---:|---:|---:|---:|---:|---:|
| [Ode to February](https://archive.org/details/josh-woodward-ode-to-february) | 3:05 | 100 | 76 | 32 | 0 | 8 |
| [Little Miss Lovely Eyes](https://archive.org/details/josh-woodward-little-miss-lovely-eyes) | 3:57 | 134 | 125 | 39 | 2 | 29 |
| [Perfect Recipe](https://archive.org/details/josh-woodward-perfect-recipe) | 3:37 | 124 | 109 | 21 | 42 | 22 |

- Full vocal MP3 inputs matched the source metadata digests. The command ran locally on Windows, Python 3.11.15, PyTorch 2.11.0+cu128 and RTX 5070. Only lyric text went into the aligner. The music models received audio only. No manual chord or stroke corrections were applied.
- The main meter estimate was 4/4 in all three cases. Partial pickup and ending measures count as bars. A weak chord means a chosen triad or N had local model support below 0.46 on at least one beat. Model scores are uncalibrated. A sparse bar has fewer than two mapped attacks for a normal bar, and uses a suggested downstroke per voiced beat. Additional individual attacks can be supplied on a missing downbeat or chord change. Orange indicates differences from the mapped observations.
- The author supplies capo 5 and verse shapes for Ode to February. Capo 5 was selected for display only. The first verse contains the expected Am, C, G progression at bars 7–9. Bar 12 reduces D/F# to D and the second half of bar 13 has an extra C compared with the text chart. No bass note or exact fingering match is claimed.
- Little Miss Lovely Eyes includes half- and double-time estimates in the raw pulse train. The grid reconciles these with neighboring downbeats. Perfect Recipe has many sparse detections. Treat its orange patterns as a practice arrangement.
- The player was exercised in headless Chrome with OS media integration and hardware audio output disabled. Checks covered seeking, clock advancement, accompaniment scheduling, loop return, capo change, JSON export and viewport widths from 320 to 1000 px. PDF output was inspected on all 11 pages. The note and chart test suite contains 12 tests.
- These are integration examples from one artist. They do not establish population accuracy. The rhythm grid was adjusted after inspecting these recordings. Lyric timing uses the supplied lines in order and cannot recover extra ad-libs. No independent guitarist evaluation was conducted.
