#!/usr/bin/env python3
"""
AI智能减脂监控系统 - 备用安装脚本
文件位置: setup.py

注意事项:
- 这是pyproject.toml的备用方案
- 优先使用pyproject.toml进行项目配置
- 此文件保证与旧版pip和setuptools的兼容性
- 仅包含最基本的安装配置

安装方式:
    pip install .
    pip install -e .  # 开发模式
"""

import sys
import os
import re
from pathlib import Path
from setuptools import setup, find_packages

# 检查Python版本
if sys.version_info < (3, 10):
    print("错误: AI智能减脂监控系统需要Python 3.10或更高版本")
    print(f"当前Python版本: {sys.version}")
    sys.exit(1)

# 获取项目根目录
HERE = Path(__file__).parent.absolute()
SRC_DIR = HERE / "src"


# 读取README文件
def read_readme():
    """读取README文件内容"""
    readme_path = HERE / "README.md"
    if readme_path.exists():
        with open(readme_path, "r", encoding="utf-8") as f:
            return f.read()
    return "AI智能减脂监控系统 - 基于机器学习的个性化健身追踪应用"


# 读取版本信息
def get_version():
    """从__init__.py或pyproject.toml中获取版本号"""
    # 首先尝试从pyproject.toml读取
    pyproject_path = HERE / "pyproject.toml"
    if pyproject_path.exists():
        try:
            import tomli
            with open(pyproject_path, "rb") as f:
                pyproject = tomli.load(f)
                return pyproject["project"]["version"]
        except (ImportError, KeyError):
            pass

    # 从__init__.py读取版本
    init_path = SRC_DIR / "fitness_tracker" / "__init__.py"
    if init_path.exists():
        with open(init_path, "r", encoding="utf-8") as f:
            content = f.read()
            version_match = re.search(r'^__version__\s*=\s*[\'"]([^\'"]*)[\'"]', content, re.MULTILINE)
            if version_match:
                return version_match.group(1)

    # 从core模块读取版本
    core_init_path = SRC_DIR / "fitness_tracker" / "core" / "__init__.py"
    if core_init_path.exists():
        with open(core_init_path, "r", encoding="utf-8") as f:
            content = f.read()
            version_match = re.search(r'^__version__\s*=\s*[\'"]([^\'"]*)[\'"]', content, re.MULTILINE)
            if version_match:
                return version_match.group(1)

    # 默认版本
    return "1.0.0"


# 读取依赖项
def get_requirements():
    """读取requirements.txt中的依赖项"""
    requirements_path = HERE / "requirements.txt"
    if not requirements_path.exists():
        print("警告: requirements.txt文件不存在，使用最小依赖集")
        return get_minimal_requirements()

    requirements = []
    with open(requirements_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            # 跳过注释、空行和-r包含文件的行
            if line and not line.startswith("#") and not line.startswith("-"):
                # 移除行内注释
                if "#" in line:
                    line = line.split("#")[0].strip()
                if line:
                    requirements.append(line)

    return requirements


def get_minimal_requirements():
    """最小依赖集合 - 如果requirements.txt不存在时使用"""
    return [
        "PyQt6>=6.6.0",
        "numpy>=1.26.0",
        "pandas>=2.1.0",
        "scikit-learn>=1.3.0",
        "plotly>=5.17.0",
        "pydantic>=2.5.0",
        "SQLAlchemy>=2.0.20",
        "cryptography>=41.0.0",
        "requests>=2.31.0",
        "python-dateutil>=2.8.0"
    ]


def get_extra_requirements():
    """获取额外依赖项"""
    extras = {}

    # 开发依赖
    dev_requirements_path = HERE / "requirements-dev.txt"
    if dev_requirements_path.exists():
        dev_requirements = []
        with open(dev_requirements_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and not line.startswith("-r"):
                    if "#" in line:
                        line = line.split("#")[0].strip()
                    if line:
                        dev_requirements.append(line)
        extras["dev"] = dev_requirements
    else:
        # 最小开发依赖
        extras["dev"] = [
            "pytest>=7.4.0",
            "pytest-qt>=4.2.0",
            "pytest-cov>=4.1.0",
            "black>=23.12.0",
            "ruff>=0.1.8",
            "mypy>=1.8.0"
        ]

    # 机器学习增强
    extras["ml-extra"] = [
        "xgboost>=2.0.0",
        "lightgbm>=4.1.0",
        "hyperopt>=0.2.7",
        "optuna>=3.5.0",
        "shap>=0.43.0"
    ]

    # 性能分析
    extras["profiling"] = [
        "py-spy>=0.3.14",
        "memory-profiler>=0.61.0",
        "line-profiler>=4.1.0"
    ]

    # Jupyter支持
    extras["jupyter"] = [
        "jupyter>=1.0.0",
        "jupyterlab>=4.0.0",
        "ipython>=8.18.0",
        "ipywidgets>=8.1.0"
    ]

    # 完整开发环境
    all_extras = []
    for extra_deps in extras.values():
        all_extras.extend(extra_deps)
    extras["all"] = list(set(all_extras))  # 去重

    return extras


# 获取包数据
def get_package_data():
    """获取需要包含的非Python文件"""
    package_data = {}

    # fitness_tracker包的数据文件
    package_data["fitness_tracker"] = [
        "*.json",
        "*.yaml",
        "*.yml",
        "*.sql",
        "*.txt"
    ]

    # UI样式文件
    package_data["fitness_tracker.ui.styles"] = [
        "*.qss",
        "*.css"
    ]

    # 资源文件
    package_data["fitness_tracker.resources"] = [
        "*.png",
        "*.jpg",
        "*.svg",
        "*.ico"
    ]

    # AI模型文件
    package_data["fitness_tracker.ai.models"] = [
        "*.pkl",
        "*.joblib",
        "*.json"
    ]

    return package_data


# 获取数据文件
def get_data_files():
    """获取需要安装的数据文件"""
    data_files = []

    # 配置文件
    config_files = [
        "pyproject.toml",
        "requirements.txt"
    ]

    existing_config_files = [f for f in config_files if (HERE / f).exists()]
    if existing_config_files:
        data_files.append(("share/fitness_tracker", existing_config_files))

    # 文档文件
    doc_files = [
        "README.md",
        "LICENSE",
        "CHANGELOG.md"
    ]

    existing_doc_files = [f for f in doc_files if (HERE / f).exists()]
    if existing_doc_files:
        data_files.append(("share/doc/fitness_tracker", existing_doc_files))

    return data_files


# 获取控制台脚本
def get_entry_points():
    """定义命令行入口点"""
    return {
        "console_scripts": [
            "fitness-tracker=fitness_tracker.main:main",
            "fitness-tracker-cli=fitness_tracker.cli:main"
        ],
        "gui_scripts": [
            "fitness-tracker-gui=fitness_tracker.main:main"
        ]
    }


# 获取分类器
def get_classifiers():
    """获取PyPI分类器"""
    return [
        # 开发状态
        "Development Status :: 4 - Beta",

        # 目标受众
        "Intended Audience :: End Users/Desktop",
        "Intended Audience :: Healthcare Industry",
        "Intended Audience :: Science/Research",

        # 许可证
        "License :: OSI Approved :: MIT License",

        # 编程语言
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Programming Language :: Python :: 3 :: Only",

        # 操作系统
        "Operating System :: OS Independent",
        "Operating System :: Microsoft :: Windows :: Windows 10",
        "Operating System :: Microsoft :: Windows :: Windows 11",
        "Operating System :: MacOS :: MacOS X",
        "Operating System :: POSIX :: Linux",

        # 主题
        "Topic :: Scientific/Engineering :: Artificial Intelligence",
        "Topic :: Scientific/Engineering :: Medical Science Apps.",
        "Topic :: Desktop Environment",
        "Topic :: Software Development :: Libraries :: Python Modules",

        # 环境
        "Environment :: X11 Applications :: Qt",
        "Environment :: Win32 (MS Windows)",
        "Environment :: MacOS X",

        # 界面
        "User Interface :: Desktop :: Qt",

        # 语言
        "Natural Language :: Chinese (Simplified)",
        "Natural Language :: English"
    ]


# 检查依赖项可用性
def check_dependencies():
    """检查关键依赖项是否可以安装"""
    critical_deps = ["PyQt6", "numpy", "pandas"]

    print("检查关键依赖项...")
    for dep in critical_deps:
        try:
            __import__(dep.lower().replace("-", "_"))
            print(f"✓ {dep} 已安装")
        except ImportError:
            print(f"⚠ {dep} 未安装，将在安装过程中下载")


# 自定义安装命令
from setuptools.command.install import install


class CustomInstallCommand(install):
    """自定义安装命令"""

    def run(self):
        """执行安装"""
        print("开始安装AI智能减脂监控系统...")

        # 检查系统要求
        self.check_system_requirements()

        # 执行标准安装
        install.run(self)

        # 安装后设置
        self.post_install_setup()

        print("安装完成！")
        print("运行 'fitness-tracker' 启动应用程序")

    def check_system_requirements(self):
        """检查系统要求"""
        import platform

        print(f"Python版本: {sys.version}")
        print(f"操作系统: {platform.system()} {platform.release()}")

        # 检查内存
        try:
            import psutil
            memory_gb = psutil.virtual_memory().total / (1024 ** 3)
            print(f"系统内存: {memory_gb:.1f}GB")

            if memory_gb < 4:
                print("警告: 系统内存少于4GB，可能影响性能")
        except ImportError:
            print("无法检查系统内存")

    def post_install_setup(self):
        """安装后设置"""
        try:
            # 尝试导入主模块验证安装
            import fitness_tracker
            print("✓ 模块导入测试成功")

            # 创建用户数据目录
            from pathlib import Path
            import os

            if sys.platform == "win32":
                data_dir = Path.home() / "AppData" / "Local" / "FitnessTracker"
            elif sys.platform == "darwin":
                data_dir = Path.home() / "Library" / "Application Support" / "FitnessTracker"
            else:
                data_dir = Path.home() / ".local" / "share" / "fitness_tracker"

            data_dir.mkdir(parents=True, exist_ok=True)
            print(f"✓ 用户数据目录创建: {data_dir}")

        except Exception as e:
            print(f"安装后设置警告: {e}")


# 主安装配置
def main():
    """主安装函数"""

    # 检查依赖项（可选）
    if "--check-deps" in sys.argv:
        check_dependencies()
        sys.argv.remove("--check-deps")

    # 获取项目信息
    version = get_version()
    long_description = read_readme()
    requirements = get_requirements()
    extra_requirements = get_extra_requirements()

    print(f"设置AI智能减脂监控系统 v{version}")

    # 执行安装
    setup(
        # 基本信息
        name="ai-fitness-tracker",
        version=version,
        description="AI智能减脂监控系统 - 基于机器学习的个性化健身追踪应用",
        long_description=long_description,
        long_description_content_type="text/markdown",

        # 作者信息
        author="AI Fitness Lab",
        author_email="support@fitness-ai-lab.com",
        maintainer="AI Fitness Lab",
        maintainer_email="support@fitness-ai-lab.com",

        # 项目URL
        url="https://github.com/fitness-ai-lab/ai-fitness-tracker",
        download_url="https://github.com/fitness-ai-lab/ai-fitness-tracker/releases",
        project_urls={
            "Bug Tracker": "https://github.com/fitness-ai-lab/ai-fitness-tracker/issues",
            "Documentation": "https://ai-fitness-tracker.readthedocs.io/",
            "Source Code": "https://github.com/fitness-ai-lab/ai-fitness-tracker",
        },

        # 许可证和分类
        license="MIT",
        classifiers=get_classifiers(),
        keywords=[
            "fitness", "health", "weight-loss", "machine-learning",
            "ai", "nutrition", "exercise", "tracking", "pyqt6", "desktop-app"
        ],

        # Python版本要求
        python_requires=">=3.10",

        # 包配置
        package_dir={"": "src"},
        packages=find_packages(where="src"),
        package_data=get_package_data(),
        data_files=get_data_files(),
        include_package_data=True,
        zip_safe=False,

        # 依赖项
        install_requires=requirements,
        extras_require=extra_requirements,

        # 入口点
        entry_points=get_entry_points(),

        # 自定义命令
        cmdclass={
            "install": CustomInstallCommand,
        },

        # 构建选项
        options={
            "build": {
                "build_base": "build"
            },
            "bdist_wheel": {
                "universal": False
            }
        }
    )


# 运行安装
if __name__ == "__main__":
    main()