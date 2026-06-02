# NetConfigKit 构建说明

## 版本信息
- 版本号：1.0
- 支持平台：MacOS (arm64)、Windows

## 项目结构
```
NetConfigKit/
├── main.py                    # 主程序入口
├── templates/                 # 配置模板目录
├── requirements.txt           # 依赖列表
├── NetConfigKit.spec          # MacOS 打包配置文件
├── NetConfigKit_Windows.spec  # Windows 打包配置文件
└── BUILD.md                   # 构建说明
```

## 依赖安装

### MacOS
```bash
pip3 install -r requirements.txt
pip3 install pyinstaller
```

### Windows
```bash
pip install -r requirements.txt
pip install pyinstaller
```

## 构建步骤

### MacOS 构建

1. **构建可执行文件**
   ```bash
   pyinstaller NetConfigKit.spec
   ```

2. **构建结果**
   - 可执行文件：`dist/NetConfigKit`
   - 应用程序包：`dist/NetConfigKit.app`

3. **使用说明**
   - 双击 `NetConfigKit.app` 即可运行应用程序
   - 或在终端中执行 `./dist/NetConfigKit`

### Windows 构建

1. **构建可执行文件**
   ```bash
   pyinstaller NetConfigKit_Windows.spec
   ```

2. **构建结果**
   - 可执行文件：`dist/NetConfigKit.exe`

3. **使用说明**
   - 双击 `NetConfigKit.exe` 即可运行应用程序

## 注意事项

1. **模板文件**
   - 构建过程中会自动将 `templates` 目录下的所有模板文件打包到应用程序中
   - 确保 `templates` 目录下包含所有必要的模板文件

2. **依赖版本**
   - 建议使用与开发环境相同版本的依赖
   - 主要依赖版本：
     - PyQt6>=6.6.0
     - pyserial>=3.5
     - jinja2>=3.1.2

3. **Windows 构建环境**
   - 需要在 Windows 环境下构建 Windows 版本
   - 建议使用 Windows 10 或以上版本
   - 需要安装 Visual C++ 构建工具

4. **MacOS 构建环境**
   - 需要在 MacOS 环境下构建 MacOS 版本
   - 建议使用 MacOS 12 或以上版本
   - 需要安装 Xcode 命令行工具

## 常见问题

1. **构建失败**
   - 检查依赖是否安装正确
   - 检查模板文件是否存在
   - 查看 `build/NetConfigKit/warn-NetConfigKit.txt` 中的警告信息

2. **运行时错误**
   - 检查应用程序是否有足够的权限
   - 检查模板文件是否正确打包
   - 查看应用程序日志

3. **Windows 下无法运行**
   - 确保安装了 Visual C++ 运行时库
   - 尝试以管理员身份运行

## 发布说明

1. **MacOS 发布**
   - 可以直接分发 `NetConfigKit.app` 文件
   - 或使用 `pkgbuild` 工具创建安装包

2. **Windows 发布**
   - 可以直接分发 `NetConfigKit.exe` 文件
   - 或使用 Inno Setup 等工具创建安装包

## 更新日志

### 版本 1.0
- 初始版本
- 支持交换机、路由器、防火墙配置
- 支持博为、华为、H3C、Cisco 等品牌
- 支持串口终端功能
- 支持常用命令管理
