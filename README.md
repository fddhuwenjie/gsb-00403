# 学生成绩管理系统 (Student Grade Management System)

基于 PySide6 (Qt6) 开发的桌面端学生成绩管理系统，支持学生信息、课程信息、成绩信息的全流程管理，具备日志审计与换肤功能。

## 1 How to Run

### 方式一：一键运行脚本（推荐）

**Windows 用户**（双击或 CMD 执行）：
```bash
run.bat
```

**macOS / Linux / Git Bash 用户**：
```bash
bash run.sh
```

> 脚本会自动检测环境、安装 Python 依赖，并提供菜单选择运行模式。

### 方式二：Docker 一键启动

```bash
# 在项目根目录下执行
docker-compose up --build -d

# 通过浏览器访问 noVNC 界面
# 默认地址: http://localhost:8000
```

### 方式三：本地 Python 运行

```bash
cd backend
pip install -r requirements.txt
python main.py
```

### 方式四：PyInstaller 打包为 .exe

```bash
cd backend
pip install -r requirements.txt
pip install pyinstaller
pyinstaller --name="学生成绩管理系统" --windowed --onefile main.py
# 生成的 exe 位于 dist/ 目录下
```

## 2 Services

| 服务 | 地址 | 说明 |
|------|------|------|
| noVNC (Docker模式) | `http://localhost:${NOVNC_PORT:-8000}` | 浏览器访问 Qt 桌面应用 |

## 3 测试账号

无（本系统为本地桌面应用，无登录鉴权）

## 4 项目结构

```
label-02319/
├── README.md                     # 项目说明文档
├── run.sh                        # 跨平台一键运行脚本 (Bash)
├── run.bat                       # Windows 一键运行脚本 (CMD)
├── .svnignore                    # SVN 忽略规则
├── .gitignore                    # Git 忽略规则
├── docker-compose.yml            # Docker 编排配置
├── scripts/                      # 工具脚本
│   └── count_lines.py            # 代码行统计 (替代SourceCounter)
├── docs/                         # 文档目录
│   ├── project_design.md         # 项目设计文档
│   ├── performance_report.md     # 性能测试报告 (自动生成)
│   ├── stability_report.md       # 稳定性测试报告 (自动生成)
│   └── code_statistics.md        # 代码行统计报告 (自动生成)
└── backend/                      # 后端主代码目录
    ├── main.py                   # 应用程序主入口
    ├── requirements.txt          # Python 依赖列表
    ├── Dockerfile                # Docker 构建配置
    ├── start.sh                  # Docker 启动脚本
    ├── database/                 # 数据库层
    │   ├── db_manager.py         # 数据库管理器（连接/事务/查询）
    │   └── seed_data.py          # 种子数据注入
    ├── services/                 # 服务层（业务逻辑）
    │   ├── student_service.py    # 学生管理服务
    │   ├── course_service.py     # 课程管理服务
    │   ├── grade_service.py      # 成绩管理服务
    │   └── log_service.py        # 系统日志服务
    ├── ui/                       # 界面层
    │   ├── main_window.py        # 主窗口（菜单栏/工具栏/状态栏）
    │   ├── student_view.py       # 学生管理标签页
    │   ├── course_view.py        # 课程管理标签页
    │   ├── grade_view.py         # 成绩管理标签页
    │   ├── log_view.py           # 系统日志标签页
    │   ├── dialogs/              # 对话框组件
    │   │   ├── student_dialog.py # 学生表单对话框
    │   │   ├── course_dialog.py  # 课程表单对话框
    │   │   ├── grade_dialog.py   # 成绩表单对话框
    │   │   ├── import_dialog.py  # 批量导入对话框
    │   │   ├── confirm_dialog.py # 确认/信息对话框
    │   │   └── toast.py          # 自定义 Toast 通知
    │   └── themes/               # 主题样式
    │       ├── theme_manager.py  # 主题管理器
    │       ├── dark_cyber.qss    # 深色科技主题
    │       └── light_clean.qss   # 浅色清新主题
    ├── utils/                    # 工具模块
    │   ├── export_utils.py       # 导入/导出工具（Excel/CSV）
    │   ├── validators.py         # 输入校验（邮箱/手机号正则）
    │   └── path_utils.py         # 路径工具函数
    └── tests/                    # 测试模块
        ├── test_performance.py   # 性能基准测试
        └── test_stability.py     # 稳定性与断电恢复测试
```

## 5 数据库设计

使用 SQLite 数据库，包含以下 6 张表：

| 表名 | 说明 | 主要字段 |
|------|------|----------|
| `students` | 学生信息表 | student_id(PK), name, gender, class_name, birth_date, phone, email |
| `courses` | 课程信息表 | course_id(PK), course_name, credits, teacher, semester |
| `student_courses` | 选课关联表(多对多) | student_id(FK), course_id(FK), UNIQUE约束 |
| `grades` | 成绩表 | student_id(FK), course_id(FK), score, exam_type, is_valid |
| `grade_logs` | 成绩修改日志表 | grade_id(FK), old_score, new_score, operation, detail |
| `system_logs` | 系统操作日志表 | module, operation, detail, created_at |

- 采用 WAL 模式提高并发读写性能
- 启用外键约束保证数据完整性
- 使用事务机制保证断电/异常时数据一致性

## 6 版本管理

本项目采用 SVN 进行代码版本管理。

### SVN 使用说明

```bash
# 1. 检出项目
svn checkout <仓库地址> label-02319

# 2. 提交代码
svn add --force .
svn commit -m "提交说明"

# 3. 设置 svn:ignore 属性
svn propset svn:ignore -F .svnignore .
svn commit -m "添加 SVN 忽略规则"

# 4. 查看提交日志
svn log --limit 20
```

### 交付截图

- **SVN 提交日志截图**：执行 `svn log` 命令获取提交记录，截图保存
- **代码行统计截图**：使用 SourceCounter 工具或 `python scripts/count_lines.py` 对 `backend/` 目录进行统计，截图保存

## 7 性能测试

### 运行性能基准测试

```bash
cd backend
pip install psutil  # 可选，用于内存/CPU监控
python tests/test_performance.py
```

测试内容：
- 单条 CRUD 操作响应时间（要求 ≤500ms）
- 批量导入 100 条记录耗时
- 内存占用（要求 ≤500MB）
- 空闲 CPU 使用率（要求 ≤5%）

测试报告自动生成到 `docs/performance_report.md`。

### 运行稳定性测试

```bash
cd backend
python tests/test_stability.py          # 默认60秒快速测试
python tests/test_stability.py 300      # 5分钟完整测试
```

测试内容：
- 连续高频 CRUD 压力测试
- 断电恢复（事务一致性验证）
- WAL 日志模式验证
- 内存泄漏检测

测试报告自动生成到 `docs/stability_report.md`。

## 8 代码行统计

```bash
python scripts/count_lines.py
```

统计内容：
- 每个源文件的总行数、代码行、注释行、空行
- 项目整体注释率（要求 ≥20%）

报告自动生成到 `docs/code_statistics.md`。

## 9 输入校验说明

系统对关键输入字段实现了**前端+后端双重验证**：

| 字段 | 校验规则 | 前端校验 | 后端校验 |
|------|----------|----------|----------|
| 学号 | 必填，唯一性 | ✅ | ✅ |
| 姓名 | 必填 | ✅ | ✅ |
| 手机号 | 正则：`1[3-9]\d{9}` (1开头11位) | ✅ 红色提示 | ✅ ValueError |
| 邮箱 | 正则：`RFC 5322 简化版` | ✅ 红色提示 | ✅ ValueError |

- 前端校验：输入框下方显示红色错误提示文本，输入框边框变红
- 后端校验：Service 层抛出 `ValueError`，防止绕过 UI 直接写入非法数据
- 空值跳过：手机号和邮箱为非必填字段，留空时不校验

## 10 功能清单

| 模块 | 功能 | 状态 |
|------|------|------|
| 学生管理 | CRUD + 批量导入/导出 + 学号自动生成 | ✅ |
| 课程管理 | CRUD + 批量导入/导出 + 选课关联 | ✅ |
| 成绩管理 | 录入/修改/作废/恢复 + 修改日志 + 统计 | ✅ |
| 系统日志 | 全操作审计 + 模块筛选 + 关键词搜索 | ✅ |
| 换肤功能 | 深色科技 / 浅色清新 两套 QSS 主题 | ✅ |
| 主窗口 | 菜单栏 + 工具栏 + 标签页 + 状态栏 | ✅ |
| 数据一致性 | SQLite WAL + 事务回滚 | ✅ |
| 输入校验 | 邮箱/手机号正则 + 前端/后端双重验证 | ✅ |
| 性能测试 | CRUD响应时间/内存/CPU 自动化基准测试 | ✅ |
| 稳定性测试 | 压力测试 + 断电恢复 + WAL验证 | ✅ |
| 代码统计 | 代码行/注释行/空行/注释率 自动统计 | ✅ |

## 11 题目内容

一、 题目要求：开发Qt主窗口应用程序，实现如下学生成绩管理系统。 
（一）功能要求 
1、学生信息管理，包括： 
n 支持学生基本信息（学号、姓名、性别、班级、出生日期、联系方式等）的录入、查询、修改、删除（CRUD操作），并提供批量导入/导出（如Excel、CSV格式） 
n 学号作为唯一标识，支持自动生成或手动输入，避免重复 
2、课程信息管理，包括： 
n 支持课程信息（课程号、课程名、学分、授课教师、学期等）的CRUD操作，课程号唯一 
n 可关联学生选课信息（多对多关系，通过中间表实现） 
3、成绩信息管理，包括： 
n 支持录入学生某课程的成绩（分数、考试类型如期中/期末/总评），关联学生和课程，确保"一人一课一成绩"的唯一性 
n 支持成绩修改（需记录修改日志）、批量录入（如按班级/课程导入），以及成绩作废/恢复功能 
4、系统重要操作需形成日志记录，并且具有日志记录查看功能 
5、采用样式表实现换肤功能，至少包含2组皮肤 
（二）性能要求 
1、单条数据CRUD操作响应时间≤500ms 
2、数据库文件（如SQLite）占用空间合理，避免冗余数据 
3、连续运行24小时无崩溃，操作过程中意外断电/断网后，重启程序可恢复数据一致性（通过事务机制保证） 
4、程序运行时内存占用≤500MB，CPU使用率在idle状态≤5%，批量操作时≤30%（普通PC配置） 
（三）开发约束 
1、采用数据库进行数据管理，数据库选型不作限制 
2、界面采用主窗口进行设计，包含菜单栏、工具栏、中间部件和状态栏 
3、采用SVN进行代码版本管理 
4、数据库设计应尽量减少冗余 
5、代码结构清晰，注释率达到20%以上  
（1）SVN提交日志截图（包含提交次数及日志信息） 
（2）代码行统计截图（采用SourceCounter进行代码行统计）