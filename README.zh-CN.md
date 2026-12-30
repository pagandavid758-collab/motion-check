# Motion Check · 三维动作检查器

修改动画后，受力的脸颊还能被拉起来吗？没碰到的那一边，还会跟着笑吗？

这个小工具对比两次回放中相同的三维点。它在本地读取 JSON，输出各点位移、峰值帧、最大单帧跳动和结束时的偏移。只需要 Python 3.9 或以上版本，无需安装其他包。

[English](README.md) · [下载最新版](https://github.com/pagandavid758-collab/motion-check/releases/latest) · [MIT 许可](LICENSE)

## 一分钟试用

解压后，在含有 `motion_check.py` 的目录打开终端。Windows 可将下列命令中的 `python3` 换为 `py -3`。

```sh
python3 motion_check.py examples/a.json examples/b.json 0 4 near far --strict --table
```

两份样例是手工构造的五帧按压和松手动作。A 是基线，B 是待测版本。

| 采样点 | A 最大位移 | B 最大位移 | 变化 | 最大单帧移动 A / B |
| --- | ---: | ---: | ---: | ---: |
| near 受力点 | 2 毫米 | 2 毫米 | 0 毫米 | 1 / 1 毫米 |
| far 远处点 | 1 毫米 | 0.2 毫米 | −0.8 毫米 | 0.5 / 0.1 毫米 |

这个例子里，远处点少动了 80%，受力点依然能移动 2 毫米。两个点最后都回到各自的起始位置。位移变小是否更好，取决于动作意图。

## 换成自己的记录

1. 使用相同的输入脚本、采样频率与随机种子，运行两个版本。约定哪些顶点或区域中心代表同一处位置。
2. 把坐标变换到同一局部空间。例如测脸颊时先去掉整颗头的平移和转动。每帧保留帧号、事件名和三维点。不能把屏幕像素直接当成模型毫米。
3. 按 [A](examples/a.json) 和 [B](examples/b.json) 的格式保存两个文件。下面是最小的两帧示例。

```json
{
  "fps": 30,
  "space": "head-local",
  "unit": "mm",
  "input_id": "press-01",
  "frames": [
    {"n": 45, "name": "press", "pos": {"cheek": [4, 0, 1]}},
    {"n": 46, "name": "press", "pos": {"cheek": [4, 0, 2]}}
  ]
}
```

如果两份记录都覆盖 45 和 46 帧，并且点名为 cheek，可这样运行。

```sh
python3 motion_check.py baseline.json candidate.json 45 46 cheek --strict
```

起止帧都计入，至少两帧。范围内帧号必须是连续、有序的整数，每帧事件名一致，每个选中点都要包含三个有限数值。严格模式核对帧率、坐标系、单位和输入编号。默认模式允许两边同时缺少同一项，缺项列在 `metadata_unchecked` 中。只缺一边或两边冲突都会报错。程序按声明核对，不能证明两次实际受力完全相同。

## 读懂结果

省略 `--table` 会得到 JSON。两段动作分别以所选区间的首帧为原点。

| 字段 | 含义 |
| --- | --- |
| peak | 离起点最远的三维直线距离 |
| frame | 第一次达到峰值的帧号 |
| max_step | 相邻两帧之间最大的三维距离 |
| end_offset | 末帧与起点的距离 |
| peak_change | B 的峰值减去 A 的峰值 |

当动作要停在新位置时，末帧偏移可以很大。只看距离还会漏掉方向和节奏差异，建议对照原始回放。工具不从视频提取点位，不推测作用力，也不给真实感打分。

## 用作自动化测试

```sh
python3 motion_check.py examples/a.json examples/b.json 0 4 far --max-growth 0.1
python3 -m unittest
```

上限和输入使用同一单位，只限制峰值的增加量，同时启用严格检查。退出码 0 表示检查通过，1 表示至少有一个点的增量超过上限，2 表示文件、参数或记录有问题。不同部位可以分别设置上限，浮点计算建议留少量容差。

## 来源与参与

这个问题来自对 Ediz Ege Mercan 的 [Nobody](https://github.com/EddizEge/nobody) 项目的研究。工具独立编写，未打包引擎源码、人物模型、权重或真实动作数据。欢迎提交最小合成样例、预期结果和 Python 版本。请避免把私人录像和人物轨迹放进公开讨论。采用 [MIT 许可](LICENSE)。
