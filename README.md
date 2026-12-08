<div align="center">

<img src="docs/logo.png?v=4" width="130" alt="iKeExam logo">

# iKeExam 考试中心

**机房考试一体化系统 · 理论答题 → WPS 实操 → 自动评分**

![release](https://img.shields.io/github/v/release/zk26/ikeexam?label=release&color=blue&style=flat-square)
![license](https://img.shields.io/badge/license-MIT-green?style=flat-square)
![python](https://img.shields.io/badge/Python-3.8+-3776AB?style=flat-square)
![platform](https://img.shields.io/badge/%E5%B9%B3%E5%8F%B0-Windows%20%C2%B7%20Linux-1F6FEB?style=flat-square)
![tampermonkey](https://img.shields.io/badge/%E9%83%A8%E7%BD%B2-%E5%B1%80%E5%9F%9F%E7%BD%91%E7%A6%BB%E7%BA%BF%E5%8F%AF%E7%94%A8-EA580C?style=flat-square)

[下载安装包](https://github.com/zk26/ikeexam/releases/latest) · [使用说明](./使用说明.md) · [问题反馈](https://github.com/zk26/ikeexam/issues)

</div>

---

一个给机房用的完整考试系统：**先在线答理论题，再自动拉起 WPS 做实操题，交卷后自动评分出成绩。** 学生机无需装环境，UDP 广播自动发现服务器；老师端有网页控制台和 Windows 桌面软件两种形态。

## 功能特性

| 功能 | 说明 |
|:---|:---|
| 🖥 **桌面老师端** | Windows 完整考务控制台：考试创建编辑、组卷、名单素材、启停切阶段、成绩导出、题库和学生机管理 |
| 📝 **理论题** | 单选 / 多选 / 判断 / 填空 / 程序填空（真跑代码判题）/ 拖拽题 / 打字题 / 画图题（小学模块） |
| 📂 **实操题** | Word / Excel / PPT 三件套，自动下发素材、自动拉起 WPS、一键回收答卷 |
| ✅ **自动评分** | 理论题即时判分；实操题按评分规则解析 docx/xlsx/pptx 自动打分 |
| 🎛 **考试控制** | 开始 / 暂停 / 切换阶段 / 结束，学生端心跳同步、断线自动重连 |
| 🛡 **防作弊** | 定时查杀违禁进程、锁屏加固（可选严格模式） |
| 📊 **成绩导出** | CSV / Excel 明细（脱敏）、按班级打包答卷、单个/多个学生 PDF 作答原卷（含画图与拼豆）、抄袭检测 |
| 📡 **自动发现** | 学生端 UDP 广播自动找到服务器，无需写死 IP |
| 🧾 **可视化配置** | 评分规则、打字练习、画板题和拖拽槽位均通过表单配置，无需编写 JSON |
| 📈 **评讲与图表** | 网页端和桌面端均支持逐题评讲、正确率分析、分数段、排名和实操评分点图表 |

## 下载安装

到 [**Releases**](https://github.com/zk26/ikeexam/releases/latest) 下载对应的安装程序，双击安装即可：

| 安装包 | 用在哪 | 说明 |
|:---|:---|:---|
| `iKeExam考试中心`（ikeexam-setup.exe） | 学生机 | 内置 Python 运行时，装完自动出现「考生登录」 |
| `iKeExam`（ikeexam-teacher-setup.exe） | 老师/服务器电脑 | 含桌面老师端 + 本机服务；也可只跑源码 |

> 学生端和老师端装在同一台电脑也没问题，两者目录、配置互相独立。

## 快速开始（源码运行）

```bash
# 1. 安装依赖
pip install flask openpyxl python-docx python-pptx pyyaml psutil pillow reportlab

# 2. 启动服务端（Linux 部署；老师用浏览器访问网页后台）
python src/ikeexam/server/app.py
# 打开 http://127.0.0.1:9000 进入后台（首次运行会提示设置初始密码）

# 3. 学生端
python src/ikeexam/client/exam_client.py

# 4. 老师端桌面软件（Windows，可选：不装就继续用网页后台）
python src/ikeexam/teacher/teacher_app.py
```

> 三个角色都有现成的安装程序，见 [`installer/README.md`](./installer/README.md)。
> 安装包默认创建桌面快捷方式；卸载入口位于开始菜单，卸载时可选择保留或删除本地全部内容。
> 详细部署与使用见 [`使用说明.md`](./使用说明.md)。

## 运行截图

| 老师端控制台（考试进行中） | 考试配置 · 从题库组卷 |
|:---:|:---:|
| ![老师端控制台](docs/screenshots/07-exam-running.png) | ![考试配置](docs/screenshots/06-exam-config.png) |

| 学生端答题界面（计算机二级风格） | 学生端登录（姓名 + 座位号） |
|:---:|:---:|
| ![学生端答题](docs/screenshots/08-student-exam.png) | ![学生端登录](docs/screenshots/08-student-login.png) |

| 题库管理（527 题内置） | 实操题库（WPS 三件套） |
|:---:|:---:|
| ![题库管理](docs/screenshots/03-questions.png) | ![实操题库](docs/screenshots/04-practice.png) |

| 老师端登录 | 考试大屏（投屏用） |
|:---:|:---:|
| ![老师端登录](docs/screenshots/01-login.png) | ![考试大屏](docs/screenshots/05-screen.png) |

## 架构

```
                    Linux/Windows 服务器（:9000）
                    ┌──────────────────────────────┐
                    │  Flask 后台 + SQLite          │
                    │  · 题库管理 / 组卷            │
                    │  · 考试控制（阶段切换）       │
                    │  · 素材下发 / 答卷回收        │
                    │  · 自动评分 + 成绩导出        │
                    │  · UDP 39100 广播（被发现）   │
                    └───────────┬──────────────────┘
                                │ HTTP + UDP 广播
        ┌───────────────────────┼───────────────────────┐
        │                       │                       │
   老师端（二选一）           学生机 ×N              学生机 ×N
   · Linux：浏览器网页        考试客户端              （同一程序）
   · Windows：桌面软件 exe
```

## 目录结构

```
ikeexam/
├── src/ikeexam/             # Unified Python application package
│   ├── server/              # Flask server, data layer, judge sandbox
│   │   ├── app.py           # Routes, exam control, scores
│   │   ├── db.py            # SQLite data layer
│   │   ├── coderun.py       # Program-fill judge
│   │   ├── sandbox.py       # Judge resource sandbox
│   │   └── templates/       # Teacher web pages
│   ├── client/              # Tkinter student client
│   │   ├── exam_client.py
│   │   └── gui.py
│   ├── teacher/             # Tkinter teacher desktop
│   │   ├── teacher_app.py
│   │   └── api.py           # Admin HTTP client
│   ├── graders/             # Word / Excel / PPT graders
│   ├── shared/              # Shared theme and visual config schema
│   └── tools/               # CLI maintenance tools
├── tests/                   # Server / client / teacher regression tests
├── installer/               # Inno Setup scripts and bundle validation
├── 题库/                    # Built-in question banks
├── materials/               # Practice materials
├── qimg/                    # Question images
└── docs/                    # Documentation and brand assets
```

---

## OJ 判题模块（代码题 / 程序填空）

程序填空（`qtype="code"`）判题分两级（`src/ikeexam/server/db.py` 的 `judge()` + `src/ikeexam/server/coderun.py` + `src/ikeexam/server/sandbox.py`）：

1. **优先「真跑一遍比对输出」**：老师给题目配了 `expected_output` 后，把学生填好的代码真的执行一遍，输出归一化后与期望输出一致即满分。因为正确写法穷举不完（`range(1,11)` vs `range(1, 11)`、`for` vs `while`），不匹配参考答案。
2. **回退「按空给分」**：没配期望输出 / 空没填完 / 环境缺失时，退化为「对几个空得几分」的参考答案匹配。

`judge_code()` 的返回值契约：

| 返回值 | 含义 | db 层动作 |
| --- | --- | --- |
| `True` | 跑了且输出一致 | 满分 |
| `False` | 实际运行但输出不一致 / 运行失败 | 0 分，不再回退 |
| `None` | 没配期望输出 / 空没填完 / 环境缺失 | 按空给分回退 |
| `"error"` | 判题机自身异常（排队超时 / 内部 bug） | 标记待重判 + 按空给分回退 |

### 判题安全

> 沙箱用 `ulimit` 限制资源，但**拦不住系统调用**（`os.system` 之类无法阻止）。
> 唯一可靠的防线是**降权**：让判题进程以低权限用户运行。

1. 建专用低权限用户：`useradd -r -m -s /bin/bash ojrunner`
2. 让整个 Web 服务以 ojrunner 运行（推荐 systemd）
3. 收紧项目文件权限：`chmod -R 750 /opt/ikeexam`
4. root 运行时配置 `SANDBOX_UID` / `SANDBOX_GID`，沙箱用 `setpriv` 降权
5. 能力边界：无系统调用拦截、无网络隔离；Windows 使用 Job Object 限制内存和子进程数，输出落盘并监控大小，但仍以服务账户权限运行

**本沙箱仅适用于局域网可信环境**。若要对公网开放，必须换 Docker + isolate（或等价硬隔离方案）。

### 环境变量

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `SANDBOX_WORK_ROOT` | `/tmp/oj_sandbox` | 沙箱临时目录父目录 |
| `SANDBOX_MAX_CONCURRENCY` | `4` | 判题最大并发（超出排队） |
| `SANDBOX_UID` / `SANDBOX_GID` | 空 | root 下用 setpriv 降权的目标用户/组 |
| `OJ_MEM_LIMIT_KB` | `512000` | 判题内存上限（地址空间） |
| `EXAM_CODE_PREFIX` | `ikeexam` | 考试编号前缀 |
| `EXAM_ALLOW_REMOTE_SETUP` | 空 | 设为 `1` 才允许远程机器进行首次设密；默认仅本机 |

### 本地验证

```bash
python tests/server/test_oj.py      # 判题模块单元测试
python src/ikeexam/server/coderun.py # 单个判题 demo
```

## License

[MIT](./LICENSE) © 小可

<p align="center">
  <img src="docs/sponsor-qr.png" width="220" alt="赞助作者二维码">
  <br>
  <sub>赞助一下作者 · 大茂小可</sub>
</p>

## 许可与赞助声明

本项目按 [MIT 协议](./LICENSE) 开源：**可自由使用、修改、分发和商用，没有付费墙、激活码或功能限制**，全部功能对所有用户开放。

仓库、文档和软件「关于」界面里的赞助二维码，是作者个人的**自愿赞赏渠道**，请注意：

- 扫码赞赏**完全自愿**，不购买任何功能、授权或服务，也不影响软件的任何使用；
- 赞赏**不构成**技术支持、定制开发、售后承诺或商业背书，作者与赞赏者之间不产生任何合同关系；
- 赞助二维码**不属于软件的一部分**，MIT 协议下的权利与义务不因是否赞赏而改变；
- 软件按「现状」提供，作者不承担任何担保与赔偿责任，详见 [LICENSE](./LICENSE)。
