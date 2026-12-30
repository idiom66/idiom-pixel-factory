# idiom的像素工厂

一个完全在本地运行、不联网的 Windows 桌面像素角色创作工具。

选一个小家伙、一套配色和一颗种子，生成自己的像素角色；然后在画布上涂改、给它做小动画，导出成透明 PNG、GIF、精灵图集或一张角色展示卡。

![idiom的像素工厂 · 角色工坊](docs/screenshots/01-workshop-warm.png)

## 已经能做什么

- **角色工坊**：6 种角色原型（小猫、狐狸、机器人、魔法师、蘑菇精灵、小恐龙）× 8 套配色 × 16 / 32 / 64 像素画布。
- **种子与候选**：一次生成 6 个候选；同一组选项和种子能重现同一批角色，每个角色带有自己的名字、性格标签与配饰。
- **像素编辑器**：铅笔、橡皮、油漆桶填充、取色器、左右对称、网格、缩放、自定义颜色，撤销与重做（最多 80 步）。
- **动画时间线**：新建透明帧、复制当前帧、删除、前后移动、洋葱皮、播放预览、1–24 FPS 帧率调节。
- **动作模板**：用当前帧一键生成“弹跳 / 摇摆 / 呼吸”小动画，可撤销。
- **本地作品库**：角色自动保存在这台电脑的“文档/idiom的像素工厂/projects”里，支持重新打开、继续编辑和删除。
- **四种导出**：
  - 当前帧透明 PNG（保持原生像素尺寸）
  - 循环 GIF 动画（透明背景）
  - 精灵图集 PNG + JSON 动画信息（每帧位置、帧宽高、帧率与时长）
  - 960×640 角色展示卡 PNG

所有角色都是由本地程序化规则逐格画出来的，不调用任何外部 AI 服务，不读取外部图片，运行时不发网络请求。

## 界面预览

| 角色工坊 | 像素工作室 |
| --- | --- |
| ![角色工坊](docs/screenshots/01-workshop.png) | ![像素工作室](docs/screenshots/02-studio.png) |

| 本地作品库 | 角色展示卡示例 |
| --- | --- |
| ![作品库](docs/screenshots/03-gallery.png) | ![角色展示卡](docs/screenshots/character-card-demo.png) |

> 截图里的几个示例角色只保存在临时演示库中，不会写入你的真实作品库。

## 怎么打开

在这个文件夹里双击 **`启动像素工厂.bat`**。

启动脚本使用项目自己的 `.venv` 虚拟环境，不会调用系统 Python 的其他包。当前版本通过启动脚本运行，还没有打包成独立 `.exe`。

如果以后删掉了 `.venv` 或者把项目复制到另一台 Windows 电脑，可以先双击 `安装运行环境.bat` 重新安装依赖（需要联网一次），完成后再双击 `启动像素工厂.bat`。

也可以在项目文件夹打开终端后手动启动：

```powershell
$env:PYTHONPATH = "$PWD\src"
.\.venv\Scripts\python.exe -m idiom_pixel_factory
```

## 数据保存在哪里

| 内容 | 默认位置 |
| --- | --- |
| 作品项目（`.pxf`，UTF-8 JSON） | `文档/idiom的像素工厂/projects` |
| 导出的 PNG / GIF / JSON | 默认建议保存在 `图片/idiom的像素工厂`，可在保存对话框里改位置 |
| 程序与虚拟环境 | 当前项目文件夹 |

- 全部离线、本地保存；没有账号、没有云端同步、没有统计上报。
- 所有修改在停止输入约 1.5 秒后自动保存；切换页面或关闭窗口时也会保存。
- 作品库删除前会确认；已导出的图片不受删除项目影响。
- 导出的角色 GIF 帧延迟以 GIF 格式的 10 毫秒精度为准（如 8 FPS 存为 120 毫秒/帧）。

## 技术栈

- Python 3.12
- **PySide6-Essentials 6.8.3**（Qt Widgets / QPainter）—— 固定版本，因为 6.12 在这台 Windows 上存在 ICU DLL 兼容问题
- Pillow（PNG / GIF / 展示卡渲染）
- JSON 项目文件、`QTimer` 动画播放与自动保存
- pytest（核心与界面自动测试）
- 已安装 PyInstaller，后续可以打包 exe；本次未执行打包

### 项目结构

```text
idiom-pixel-factory/
├─ src/idiom_pixel_factory/
│  ├─ app.py                应用入口与全局样式
│  ├─ core/                 不依赖界面、可单独测试的核心
│  │  ├─ models.py          像素帧、文档、撤销重做、JSON 格式
│  │  ├─ palettes.py        8 套配色方案
│  │  ├─ generator.py       6 类角色的程序化绘制
│  │  ├─ animations.py      弹跳 / 摇摆 / 呼吸
│  │  ├─ exporters.py       PNG / GIF / 图集 / 展示卡
│  │  ├─ projects.py        本地作品库读写
│  │  └─ imaging.py         RGBA 图像转换
│  └─ ui/
│     ├─ theme.py           深色像素工坊主题
│     ├─ components.py      像素画布、预览、卡片、提示条
│     ├─ generator_page.py  角色工坊
│     ├─ studio_page.py     像素工作室
│     ├─ gallery_page.py    作品库
│     └─ main_window.py     导航、自动保存、窗口
├─ tests/                   核心与真实 Qt 控件测试
├─ scripts/                 图标生成、界面截图脚本
├─ docs/screenshots/        README 截图
├─ requirements.txt        运行依赖
├─ 启动像素工厂.bat
└─ 安装运行环境.bat
```

## 自动测试

在项目目录运行：

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

最近一次结果：**51 项测试全部通过**（41 项核心 + 10 项 Qt 界面交互）。覆盖：

- 像素修改、镜像、填充、帧操作与撤销/重做
- 六类角色、八套色盘、三种尺寸、种子复现与候选多样性
- 三种动作模板与撤销
- PNG、透明 GIF、精灵图集及 JSON、角色展示卡的导出
- 本地项目保存、读取、排序、损坏文件容错与删除
- 真实 Qt 控件：鼠标点击候选、点击/拖动画布、铅笔/橡皮/填充/取色、对称、缩放、洋葱皮、播放预览、导出、命名、自动保存、关闭保存、作品库打开与删除确认

界面测试使用 Qt 的 `offscreen` 平台，不会弹窗。`scripts/capture_screenshots.py` 使用原生 Windows Qt 渲染真实中文字体，并设置 `WA_DontShowOnScreen`，只在 `docs/screenshots/` 写出预览图。

## 关于原创与灵感

灵感方向参考了 GitHub 上的 [0x0funky/agent-sprite-forge](https://github.com/0x0funky/agent-sprite-forge)（它让 AI 编程代理生成 2D 游戏素材）。本项目是独立实现的另一件东西：

- 面向普通用户的图形界面桌面创作工具，而不是给 AI 编程代理用的技能包；
- 完全使用本地几何绘制规则，不接入 AI 图像/视频模型；
- 不包含上游项目的源码、素材、Logo 或文案，只借鉴“让想法变成像素角色”的产品方向。

## 已知限制

- 目前只支持方形像素画布 16×16、32×32、64×64，不支持多图层、任意尺寸、透明渐变色或复杂动画曲线。
- 动作模板只做整帧的平移式小动作（受画布边缘留白限制，贴边角色可能只有 2 个不同的位移帧）；更适合作为自制逐帧动画的起点。
- 角色是规则生成，不是 AI 模型生成；不会学习或模仿用户上传的任意图片。
- 只在当前 Windows 11 环境验证过；未做独立 exe 打包和跨平台测试。

## 许可

本项目代码采用 MIT 许可证，见 `LICENSE`。

使用的主要第三方依赖：PySide6（Qt for Python，LGPLv3/GPL 商业双许可；本项目仅动态链接使用 Qt Essentials）、Pillow（HPND）、pytest（MIT）。发布或分发打包版本时应按各自许可证保留相应声明。
