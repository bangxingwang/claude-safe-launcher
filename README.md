# Claude 安全启动器

Claude 安全启动器会在启动 Claude 桌面版、Duet 和 Claude Code 之前，先检查当前网络出口（出口 IP、国家、IPv6、DNS、代理一致性、时区等），并用绿灯、黄灯、红灯给出结论。检测通过后，可以分别启动 Claude、Duet 和 Code。启动器窗口保持打开期间，如果出口出现异常，会自动退出 Claude。

## 下载

在 [Releases](../../releases) 页面下载 v1.0.0 的两个安装包：

| 文件 | 适用系统 | 大小 | SHA-256 |
| --- | --- | --- | --- |
| `Claude安全启动器-Mac.dmg` | Apple Silicon（M 系列）Mac，macOS 13 及以上 | 838,864 字节 | `7c0a6b538dffca84aba0442f93a9202825089fab2e93353074844bc3f31206a2` |
| `Claude安全启动器-Windows.zip` | Windows，需要先安装 Python 3 | 16,706 字节 | `079b1e5dcbf43591605a9150dfdc68af355cafa03485e9074d7f17cd8cdb7d1c` |

下载后可以核对校验值：

```bash
# macOS
shasum -a 256 Claude安全启动器-Mac.dmg
```

```powershell
# Windows PowerShell
Get-FileHash .\Claude安全启动器-Windows.zip -Algorithm SHA256
```

## Mac 版安装

1. 打开 `Claude安全启动器-Mac.dmg`。
2. 把「Claude 安全启动器」拖进「应用程序」。
3. 这个应用是临时签名（adhoc），没有经过 Apple 公证。第一次打开如果提示无法验证开发者，请在「应用程序」里**右键点击应用，选择「打开」**，再确认一次「打开」。
4. 打开后会自动检测。检测通过后，可分别点击「启动 Claude」「Duet」「Code」。
5. 使用期间请保持启动器窗口打开。

注意：Mac 版只支持 Apple Silicon，不支持 Intel Mac。

## Windows 版安装

1. 先安装官方 Python 3，安装时勾选 **Add python.exe to PATH**。
2. 解压 `Claude安全启动器-Windows.zip`。
3. 双击「打开启动器.bat」。
4. 打开后会自动检测。检测通过后，可分别点击「启动 Claude」「Duet」「Code」。
5. Windows 没有官方 Duet 客户端时，Duet 会打开网页版。
6. 使用期间请保持启动器窗口打开。

## 作者

小兴兴
