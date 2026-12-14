# Electron Bundle Localizer

一个用于预览并生成 JavaScript bundle 文本替换结果的小型开源命令行工具。它使用用户自行编写的 JSON 规则，按顺序、区分大小写地替换用户提供的 `main.js` 和 `renderer.js`，适用于可合法修改的文本 bundle。

项目采用全新实现，只依赖 Python 标准库。仓库不包含任何第三方应用的源码、翻译词典、二进制文件或构建产物，也不与 Electron、GitHub Desktop 或其他应用发行方关联。

## 要求

- Python 3.10 或更新版本
- UTF-8 编码的文本 bundle（可带 UTF-8 BOM）
- 你有权修改的 `main.js` 和/或 `renderer.js`
- 你自行编写的 JSON 字典

工具不会解析或重新编译 JavaScript。规则是简单的字面字符串替换，精确区分大小写，并严格按字典顺序执行；前一条规则生成的文本也可能被后续规则匹配。每条规则的命中次数都会出现在报告中。空替换值会被拒绝，以免意外删除代码。

## 快速开始

仓库附带的 `examples/` 使用合成的演示文本，不含任何外部应用内容：

```powershell
python -m bundle_localizer `
  --input examples/input `
  --dictionary examples/dictionary.json
```

默认只预览，不写 bundle 文件。JSON 报告会输出到终端，可用 `--report report.json` 另存一份。确认报告后，使用新的输出目录显式生成文件：

```powershell
python -m bundle_localizer `
  --input examples/input `
  --dictionary examples/dictionary.json `
  --output build/preview `
  --write
```

已有输出文件会受到保护；检查完目标目录后，如确实要替换已有的普通文件，可加 `--force`。输出目录必须在输入目录之外；若输出目录本身或目标文件本身是符号链接，工具会拒绝写入。工具不定位或修改应用安装目录，也不自动部署结果。

## 字典格式

字典是 UTF-8 JSON 文件，`rules` 数组的顺序就是处理顺序。`file` 只能是 `main.js` 或 `renderer.js`；`group` 是可选说明字段。

```json
{
  "schema_version": 1,
  "rules": [
    {
      "source": "Example source string",
      "replacement": "Example replacement",
      "file": "renderer.js",
      "group": "settings panel"
    }
  ]
}
```

每条规则都必须有非空 `source` 和 `replacement`。工具不会去重或重排规则；报告会列出重复来源和互相包含的来源，供人工检查。报告包括输入与输出 SHA-256、每条规则的命中次数、零命中记录，以及规则重叠检查结果。报告会包含字典中的来源和替换文本，请勿把含敏感内容的报告公开。

## 检查和测试

```powershell
python -m unittest discover -s tests -v
```

GitHub Actions 会在 Windows、macOS 和 Linux 上运行标准库测试。项目没有运行时或测试依赖。

## 范围与限制

- 只处理明确指定目录中的两个 JavaScript 文件，不会扫描磁盘或查找应用安装目录。
- 只支持 UTF-8 文本。无法解码时会报错；UTF-8 BOM 会保留。
- 这是字面替换，不理解 JavaScript 语法。压缩格式、转义形式或应用版本改变后，规则可能不再命中。运行前应审阅命中报告，并在部署前备份目标应用文件。
- 工具只生成单独目录中的文件。如何验证并部署输出由用户自行负责。
- 新版本、不同平台或不同构建的 bundle 需要各自验证；示例和自动测试不代表与任何具体应用兼容。

## 参与贡献

欢迎通过 GitHub Issues 讨论缺陷和改进，也欢迎提交 Pull Request。请只提交你有权公开的代码、测试数据和翻译，不要上传应用 bundle、私有字典、访问令牌或个人数据。详见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 许可

项目代码以 MIT License 发布，见 [LICENSE](LICENSE)。
