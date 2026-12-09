# ChatWithGirl CI/CD 与发布设计 v2.0

## 1. Branch Strategy

小团队/个人项目建议 Trunk-based：

```text
main
  ↑
short-lived feature branches
```

避免为了“企业感”引入复杂 Git Flow。

## 2. Pull Request Gate

PR 必须：

- Ruff。
- Format。
- MyPy。
- Unit/Integration Test。
- Coverage。
- Migration test。
- Secret scan。
- Build smoke test。

## 3. Version

SemVer：

```text
MAJOR.MINOR.PATCH
```

示例：

- `0.1.0` 内部原型。
- `0.9.0` Beta。
- `1.0.0` 首个正式发布。

应用版本、Prompt Release、DB Migration Revision 分开管理。

## 4. Packaging

Windows 推荐：

```text
Python application
  ↓
PyInstaller one-dir
  ↓
Installer builder (Inno Setup / MSIX path)
  ↓
Code signing
  ↓
Release artifact
```

首选 one-dir 而非强求 one-file，原因是 PySide6 和原生依赖场景更容易诊断、启动也通常更稳定。

## 5. Release Artifact

每次 release 输出：

```text
ChatWithGirl-Setup-x.y.z.exe
checksums.txt
CHANGELOG.md
SBOM(optional but recommended)
```

## 6. Update

V1：

- 启动后异步检查最新版本。
- 用户确认后下载。
- 不静默强制升级。

升级前：

- 检查数据库 migration。
- 需要 destructive migration 时自动备份。

## 7. Rollback

代码 rollback 很简单，但数据库 migration 可能不可逆。

原则：

- 重要 migration 采用 expand/migrate/contract 思维。
- 发布前备份。
- downgrade 只在明确安全时支持。

## 8. Environments

```text
development
staging-like local beta
production
```

桌面应用没有传统服务器 staging，但可以通过独立数据目录和配置模拟：

```text
ChatWithGirlData/dev
ChatWithGirlData/test
ChatWithGirlData/prod
```

## 9. Release Checklist

- [ ] Version bump。
- [ ] Changelog。
- [ ] CI green。
- [ ] Golden evaluation green。
- [ ] Fresh install tested。
- [ ] Upgrade from previous stable tested。
- [ ] Uninstall tested。
- [ ] API key migration/retention tested。
- [ ] DB backup/restore tested。
- [ ] Crash log path verified。
- [ ] No secrets in package。
- [ ] Installer checksum generated。
