<a name="readme-top"></a>

[![Contributors][contributors-shield]][contributors-url]
[![Forks][forks-shield]][forks-url]
[![Stargazers][stars-shield]][stars-url]
[![Issues][issues-shield]][issues-url]
[![License][license-shield]][license-url]

# .github

<details>
<summary>目次</summary>

1. [概要](#概要)
2. [セットアップ](#セットアップ)
   - [動作要件](#動作要件)
   - [最短導入手順](#最短導入手順)
   - [Lint のみ実行したい場合（ビルドなし）](#lint-のみ実行したい場合ビルドなし)
3. [使い方と判定ルール](#使い方と判定ルール)
   - [基本パラメータ](#基本パラメータ)
   - [判定ルール（ビルド／単体テスト／Lint）](#判定ルールビルド単体テストlint)
   - [詳細オプションと利用例](#詳細オプションと利用例)
   - [トラブルシューティング](#トラブルシューティング)
4. [リポジトリ構成](#リポジトリ構成)
5. [マイルストーン](#マイルストーン)

</details>

## 概要

TeamSOBITS の Organization プロフィールと，Public な ROS 2 リポジトリ向けの共通 CI（Reusable Workflow）を管理するリポジトリです．
ビルド＋単体テスト用の `ros2-build-test.yml` と，ビルド不要で高速に動く Lint 専用の `ros2-lint.yml` の 2 ワークフローを提供しており，各リポジトリは短い `.github/workflows/ci.yml` を配置するだけで必要なチェックを組み合わせて自動実行できます．

<p align="right">(<a href="#readme-top">上に戻る</a>)</p>

## セットアップ

### 動作要件

| 項目 | 内容 |
| --- | --- |
| 対象リポジトリ | Public リポジトリ（Private リポジトリは対象外） |
| 実行環境 | GitHub-hosted Runner（`ubuntu-24.04` / `ubuntu-22.04`） |
| ROS 2 コンテナ | `ros:jazzy-ros-base` / `ros:humble-ros-base` |

> [!NOTE]
> GPU 推論や学習向けライブラリ（`torch` や `ultralytics` 等）の実行は共通 CI の対象外です．CPU で実行可能な範囲（`colcon build`，ファイル配置確認，CPU 単体テスト），またはビルド不要の `ros2-lint.yml` のみを利用してください．

### 最短導入手順

1. 導入先リポジトリのルートディレクトリで `.github/workflows/` を作成します．

```sh
mkdir -p .github/workflows
```

2. [templates/ci.yml](templates/ci.yml) の内容を `.github/workflows/ci.yml` として配置します．

```yaml
name: CI

on:
  push:
    branches: [jazzy-devel]
    paths-ignore: ['**.md', '**.png', '**.jpg', '**.jpeg', '**.gif', '**.svg', 'imgs/**', 'docs/**', 'LICENSE']
  pull_request:
    branches: [jazzy-devel]
    paths-ignore: ['**.md', '**.png', '**.jpg', '**.jpeg', '**.gif', '**.svg', 'imgs/**', 'docs/**', 'LICENSE']
  workflow_dispatch:

concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true

jobs:
  build-test:
    uses: TeamSOBITS/.github/.github/workflows/ros2-build-test.yml@main

  lint:
    uses: TeamSOBITS/.github/.github/workflows/ros2-lint.yml@main
```

3. 変更をコミットして Pull Request を作成すると，GitHub Actions 上で `build-test` と `lint` が並列に自動実行されます．

### Lint のみ実行したい場合（ビルドなし）

GPU 依存や重い外部ライブラリ等の理由で CI ビルドを行いたくないリポジトリでは，`build-test:` を省いて `lint:` のみ配置します．`colcon build` や `rosdep` を実行せず，約 30 秒〜1 分で Lint のみチェックできます．

```yaml
jobs:
  lint:
    uses: TeamSOBITS/.github/.github/workflows/ros2-lint.yml@main
```

> [!NOTE]
> `TeamSOBITS/.github` 自体を変更する場合は，`main` へ直接 push せず作業ブランチから Pull Request を作成し，[.github/workflows/self-test.yml](.github/workflows/self-test.yml) の通過を確認してからマージしてください．

<p align="right">(<a href="#readme-top">上に戻る</a>)</p>

## 使い方と判定ルール

### 基本パラメータ

`ros2-build-test.yml` の `with:` で指定できる主な入力パラメータは以下のとおりです．

| パラメータ | 型 | 既定値 | 説明 |
| --- | --- | --- | --- |
| `ros_distro` | string | `'jazzy'` | 使用する ROS 2 ディストロ（`'jazzy'` または `'humble'`） |
| `extra_repos` | string | `''` | 追加クローンする依存リポジトリ一覧（改行区切り．`TeamSOBITS/repo`，`TeamSOBITS/repo@branch`，`https://...[@branch]` に対応．ブランチ省略時は `${ROS_DISTRO}-devel`） |
| `packages_up_to` | string | `''` | `colcon build --packages-up-to` に渡すスペース区切りのパッケージ名 |
| `apt_packages` | string | `''` | 追加で導入する apt パッケージ（スペースまたは改行区切り） |
| `pip_packages` | string | `''` | 追加で導入する pip パッケージ（スペースまたは改行区切り．指定時のみ `python3-pip` を導入） |
| `colcon_ignore_paths` | string | `''` | `COLCON_IGNORE` を配置するパス一覧（改行区切り，`ws/src/` からの相対パス） |
| `verify_files` | string | `''` | ビルド後に存在を確認するファイル一覧（改行区切り，`ws/` からの相対パス） |

`ros2-lint.yml` の `with:` では `ros_distro`，`colcon_ignore_paths`，`lint_strict`（既定 `true`）を指定できます．

### 判定ルール（ビルド／単体テスト／Lint）

| ワークフロー／ステージ | 既定動作 | 失敗時の扱い |
| --- | --- | --- |
| `ros2-build-test.yml`：ビルド（`colcon build` ＋ `verify_files`） | 常に実行 | **Red（失敗）** |
| `ros2-build-test.yml`：単体テスト（Lint 以外の gtest / pytest） | 呼び出し元リポジトリ内のパッケージを自動実行 | テスト失敗・エラーは **Red（失敗）**．テスト 0 件は通過（`require_tests: true` で失敗化可） |
| `ros2-lint.yml`：Lint（Python：`flake8` / `pep257` / `copyright`，CMake：`ament_lint_cmake` / `xmllint`） | ビルドなしでソースに対して実行 | 既定では **Red（失敗）**．`lint_strict: false` で警告のみに変更可 |

### 詳細オプションと利用例

<details>
<summary>詳細オプション一覧と利用例を見る</summary>

#### 詳細オプション

| 対象 | パラメータ | 型 | 既定値 | 説明 |
| --- | --- | --- | --- | --- |
| `ros2-build-test.yml` | `pip_no_deps` | boolean | `true` | `pip3 install` に `--no-deps` を付与するか（純 Python 依存解決が必要な場合は `false`） |
| `ros2-build-test.yml` | `parallel_workers` | string | `''` | `colcon build --parallel-workers` に渡す正の整数（OOM 対策用） |
| `ros2-build-test.yml` | `require_tests` | boolean | `false` | 単体テストが 0 件の場合に CI を失敗させるか |
| `ros2-lint.yml` | `lint_strict` | boolean | `true` | Lint 失敗時に CI を Red にするか（`false` で警告のみ） |
| 共通 | `target_repo` | string | `''` | チェックアウト対象を外部リポジトリ（`owner/repo`）へ切り替える場合に指定（空時は呼び出し元自身） |
| 共通 | `target_ref` | string | `''` | `target_repo` 指定時のブランチ・タグ・コミット SHA |

#### 依存リポジトリと成果物確認を使う例

依存パッケージを `extra_repos` で取得し，launch ファイルと実行ファイルの配置を確認しつつ，Lint を並列実行する例です．

```yaml
jobs:
  build-test:
    uses: TeamSOBITS/.github/.github/workflows/ros2-build-test.yml@main
    with:
      extra_repos: |
        TeamSOBITS/sobits_interfaces
        TeamSOBITS/image_to_position
      verify_files: |
        install/sam3_ros/share/sam3_ros/launch/sam3.launch.py
        install/sam3_ros/lib/sam3_ros/sam3_node

  lint:
    uses: TeamSOBITS/.github/.github/workflows/ros2-lint.yml@main
```

#### 一部サブパッケージのみビルド・Lint する例

不要なサブパッケージを `colcon_ignore_paths` で除外し，指定パッケージのみを検証する例です．

```yaml
jobs:
  build-test:
    uses: TeamSOBITS/.github/.github/workflows/ros2-build-test.yml@main
    with:
      ros_distro: 'humble'
      colcon_ignore_paths: |
        my_repo/heavy_gpu_pkg
      packages_up_to: 'my_msgs my_core'

  lint:
    uses: TeamSOBITS/.github/.github/workflows/ros2-lint.yml@main
    with:
      ros_distro: 'humble'
      colcon_ignore_paths: |
        my_repo/heavy_gpu_pkg
```

</details>

### トラブルシューティング

<details>
<summary>よくあるエラーと対処法を見る</summary>

- **C++ ビルド中にメモリ不足（OOM / `Killed`）が発生する場合**：`parallel_workers: '2'` や `'1'` を指定して並列数を抑えてください．
- **失敗時の詳細ログを確認したい場合**：失敗すると `ws/log` やテスト／Lint 結果 XML が GitHub Actions の Artifact として 3 日間保存されます．Workflow 実行画面の Artifacts からダウンロードしてください．
- **既存リポジトリで Lint を一時的に警告扱いへ緩めたい場合**：`ros2-lint.yml` に `lint_strict: false` を指定してください．
- **独自の前処理や重い依存が必要な場合**：共通 CI に任意シェル実行は用意していないため，対象リポジトリ側で個別の `.github/workflows/ci.yml` を管理してください．

</details>

<p align="right">(<a href="#readme-top">上に戻る</a>)</p>

## リポジトリ構成

| パス | 役割 |
| --- | --- |
| [.github/workflows/ros2-build-test.yml](.github/workflows/ros2-build-test.yml) | 各リポジトリから呼び出す共通ビルド・単体テストワークフロー |
| [.github/workflows/ros2-lint.yml](.github/workflows/ros2-lint.yml) | 各リポジトリから呼び出すビルド不要の共通 Lint ワークフロー |
| [.github/workflows/self-test.yml](.github/workflows/self-test.yml) | PR 時に実在リポジトリで共通ワークフローを検証するセルフテスト |
| `scripts/` | 共通ワークフローから呼び出すセットアップ・ビルド・テスト・Lint 実行スクリプト |
| [templates/ci.yml](templates/ci.yml) | 各リポジトリへコピーして使える標準テンプレート |
| `profile/README.md` | TeamSOBITS Organization プロフィール（[GitHub で表示](https://github.com/TeamSOBITS/.github/blob/main/profile/README.md)） |

```text
.github/
├── .github/
│   └── workflows/
│       ├── ros2-build-test.yml
│       ├── ros2-lint.yml
│       └── self-test.yml
├── imgs/
│   └── sobits_profile.png
├── profile/
│   └── README.md
├── scripts/
│   ├── build_workspace.sh
│   ├── run_linters.py
│   ├── run_unit_tests.py
│   └── setup_workspace.sh
├── templates/
│   └── ci.yml
└── README.md
```

<p align="right">(<a href="#readme-top">上に戻る</a>)</p>

## マイルストーン

現在の課題や改善予定については，[Issues](https://github.com/TeamSOBITS/.github/issues) を参照してください．

<p align="right">(<a href="#readme-top">上に戻る</a>)</p>

[contributors-shield]: https://img.shields.io/github/contributors/TeamSOBITS/.github.svg?style=for-the-badge
[contributors-url]: https://github.com/TeamSOBITS/.github/graphs/contributors
[forks-shield]: https://img.shields.io/github/forks/TeamSOBITS/.github.svg?style=for-the-badge
[forks-url]: https://github.com/TeamSOBITS/.github/network/members
[stars-shield]: https://img.shields.io/github/stars/TeamSOBITS/.github.svg?style=for-the-badge
[stars-url]: https://github.com/TeamSOBITS/.github/stargazers
[issues-shield]: https://img.shields.io/github/issues/TeamSOBITS/.github.svg?style=for-the-badge
[issues-url]: https://github.com/TeamSOBITS/.github/issues
[license-shield]: https://img.shields.io/github/license/TeamSOBITS/.github.svg?style=for-the-badge
[license-url]: https://github.com/TeamSOBITS/.github/blob/main/LICENSE
