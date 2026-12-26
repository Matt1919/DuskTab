# 三首练习曲

[返回首页](../README.md) · [打开播放器](https://matt1919.github.io/DuskTab/play/)

三首都从生成的编配开始播放。《红河谷》和《绿袖子》默认用民谣钢弦，《送别》用古典尼龙。播放时可以切换第三种音色「电吉他清音」。选「只听原曲」听合成吉他，选「只听编配」听生成结果。点「逐音六线谱」查看模型识别的弦位和品位。曲目菜单可以直接切换。

| 曲目 | 初始练习方式 | 节拍 | 默认难度分 | 统一逐音难度分 |
|---|---|---:|---:|---:|
| [Red River Valley](https://matt1919.github.io/DuskTab/play/#red-river) | 扫弦，细节 35 | 4/4，80 BPM | 30 | 54 |
| [送别](https://matt1919.github.io/DuskTab/play/#farewell) | 分解和弦，细节 65 | 4/4，约 88 BPM | 46 | 57 |
| [Greensleeves](https://matt1919.github.io/DuskTab/play/#greensleeves) | 三拍指弹，细节 100 | 3/4，114 BPM | 62 | 62 |

评分取自实际播放器，使用原速、自动夹位、关闭个人适配。最后一列将三首都切到「原曲律动」、还原度 100。估分结合左手换把、手型和右手节奏负担，分数越高代表预计越难。分数未经真人定级验证。

## 练习建议

1. 《红河谷》先保持四拍下扫，唱稳后再加最后一下上扫。留意第 7 小节换到 D 时节拍是否中断。
2. 《送别》先听每个和弦的低音，再把高音连起来。练习时可以按四小节循环。
3. 《绿袖子》先降到 0.8 倍速，听清第一拍的低音。把短促的旋律和持续的伴奏分开练，再恢复原速。

## 音源与校正

[生成脚本](../examples/showcase.py) 为三个历史曲调重新编写练习片段，用衰减谐波、拨弦噪声和短延迟合成输入，再将音频交给本机版的独奏流程。输入没有人声或歌词。转谱模型只读取音频。三首按已知拍号排版。《绿袖子》自动估计约 57 BPM，展示版使用编配的 114 BPM 节拍网格，对应 32 小节。逐音事件来自模型。

这三段用于展示操作。[基础音符识别](../evaluation/V09.md)与[回放检查](../evaluation/V10.md)另有记录。公开播放器没有打包商业录音、第三方现代吉他谱或私人录音。

- **Red River Valley** 曲调背景见 [Minnesota Heritage Songbook](https://mnheritagesongbook.net/the-songs/addition-song-with-recordings/red-river-valley/)。
- **送别** 采用 John P. Ordway 的历史曲调，中文曲名沿用李叔同的作品。背景见[厦门大学校友总会](https://alumni.xmu.edu.cn/info/1025/23541.htm)。
- **Greensleeves** 是英格兰传统曲调。曲调记录见 [Hymnary](https://www.hymnary.org/tune/greensleeves?extended=true)。

## 重建

在完成[安装](../QUICKSTART.zh.md#install)的仓库根目录运行下列命令。模型文件目录为 `output/sources`，未缓存的模型首次使用时需要联网。使用 CPU 完成独奏推理。

```powershell
.\.venv\Scripts\python.exe examples/showcase.py
```

原始合成 WAV、推理记录和各曲 HTML 写入本机的 `output/showcase/`。将三首练习片段打包到 `play/index.html`。[吉他采样](../src/guitar_poc/sounds/README.md)按需读取，离线打开时需保留项目目录结构。改动播放器模板后可用 `--reuse` 从本机推理记录重新生成。
