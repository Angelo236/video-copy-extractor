# 视频文案提取

从短视频中批量提取**口播文案**与**画面花字**的本地桌面工具。全程在本机运行，不上传视频、不调用云端大模型 API。

支持 **macOS（Apple Silicon）** 与 **Windows x64**。

## 下载

不想配 Python 环境的话，直接去 [Releases](https://github.com/Angelo236/video-copy-extractor/releases) 下载对应平台的 zip：

| 平台 | 文件 |
|------|------|
| macOS (Apple Silicon) | `video-copy-extractor-mac-*.zip` |
| Windows x64 | `视频文案提取-win-*.zip` |

解压后即可使用。首次运行会按所选口播模型联网下载权重（默认 `medium` 约 1.5GB + OCR 约 20MB），之后可离线。

## 技术方案

| 通道 | 方案 | 说明 |
|------|------|------|
| 口播 | faster-whisper（可选 `small` / `medium` / `large-v3`） | 默认 `medium`，输出统一为简体中文 |
| 花字 | PaddleOCR | 抽帧 OCR，自动去重合并 |
| 媒体处理 | ffmpeg | 发行包内置独立二进制 |

## 功能

- 选择单个视频或整个文件夹批量处理
- 双通道提取：语音转写 + 屏幕文字 OCR，界面分区预览、一键复制
- 可选口播模型大小：越大越准越慢；首次选用会自动下载并缓存
- 导出格式可选（可多选）：Excel / TXT / JSON / CSV
- 批量结果写入汇总文件，不按视频拆分目录
- 启动时环境自检；缺少组件或首次需下载模型时给出提示

## 从源码运行

适合开发者或需要自行修改的用户。

### 环境要求

| 项目 | 说明 |
|------|------|
| Python | 3.11（推荐） |
| macOS GUI | `brew install python-tk@3.11` |
| ffmpeg | 开发环境可用 `imageio-ffmpeg` 或系统 ffmpeg；发行包已内置 |

### 安装

```bash
git clone https://github.com/Angelo236/video-copy-extractor.git
cd video-copy-extractor

python3.11 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

pip install -U pip
pip install -r requirements.txt
pip install paddlepaddle==3.0.0 -i https://www.paddlepaddle.org.cn/packages/stable/cpu/
```

首次识别会自动下载所选 Whisper 模型（默认 `medium` 约 1.5GB）与 OCR（约 20MB），之后可离线使用。换用其他口播模型时会再下载对应体积。

### 图形界面

```bash
python -m extract_copy
```

1. 选择视频文件或文件夹，指定输出目录
2. 勾选导出格式（默认 Excel），并选择口播模型（默认 `medium`）
3. 点击「开始提取」
4. 在列表中查看口播 / 花字，或打开结果目录

### 命令行

```bash
python -m extract_copy <视频或目录> -o <输出根目录> --format xlsx --format txt --model medium
```

| 参数 | 说明 |
|------|------|
| `-o` / `--output` | 输出根目录（其下自动创建带时间戳的批次目录） |
| `--format` | `xlsx` / `txt` / `json` / `csv`，可多次指定 |
| `--model` | Whisper 模型：`small` / `medium` / `large-v3`，默认 `medium` |
| `--gui` | 强制打开图形界面 |

## 导出说明

输出目录示例：

```
文案提取结果/<批次名>/
  全部文案.xlsx
  全部文案.txt
  全部文案.json
  全部文案.csv
```

Excel / CSV 字段：序号、文件名、相对路径、时长秒、口播、花字、状态。  
TXT 为全文合集，按视频分段；JSON 为结构化合集。

## 自行打包

发行包通过 PyInstaller 构建，内含 Python 运行时与独立 ffmpeg，目标机器无需另行安装 Python 或 ffmpeg。

```bash
# macOS
./scripts/package_mac.sh

# Windows（请在 Windows 环境执行）
scripts\package_win.bat
```

产物：

- macOS：`dist/视频文案提取.app`
- Windows：`dist/视频文案提取/`

安装与运行提示：

- macOS 未签名应用若打不开，可在终端执行：`xattr -cr /Applications/视频文案提取.app`
- Windows 可能出现 SmartScreen 提示，选择仍要运行即可
- 首次在目标机器上使用仍需联网下载所选识别模型

## 目录结构

```
extract_copy/     # 应用源码
build/            # PyInstaller 配置（*.spec）
scripts/          # 打包脚本
vendor/ffmpeg/    # 打包用独立 ffmpeg（由打包脚本生成，勿提交二进制）
requirements.txt
run_app.py        # PyInstaller 入口
```

## 常见问题

**口播、花字都是空的，状态列报 VAD 模型错误**  
说明安装包不完整，请更新到最新 Release，或从源码重新打包（需包含 `faster_whisper` 的 VAD 模型文件）。

**首次运行很慢 / 换模型后又在下载**  
正在下载当前所选 Whisper 模型与 OCR。`small` / `medium` / `large-v3` 各自独立缓存；换更大模型会再下一次，下载后可离线使用。

**口播不够准**  
在界面把口播模型调到 `medium`（默认）或 `large-v3`；越大越准，也越慢。

## 贡献

欢迎提交 Issue 和 Pull Request。如有 bug 或使用问题，请附上系统版本、安装方式（Release 或源码）以及报错信息。

## 许可证

MIT License — 见 [LICENSE](LICENSE) 文件。
