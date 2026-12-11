<a name="readme-top"></a>

# ROS 2 共通ワークフロー

<details>
<summary>目次</summary>

1. [概要](#概要)
2. [セットアップ](#セットアップ)
   - [動作要件と対象外リポジトリ](#動作要件と対象外リポジトリ)
   - [最短導入手順（Jazzy）](#最短導入手順jazzy)
   - [Humble 向け設定例](#humble-向け設定例)
   - [Lint のみ実行したい場合（ビルドなし）](#lint-のみ実行したい場合ビルドなし)
3. [使い方と判定ルール](#使い方と判定ルール)
   - [基本パラメータ](#基本パラメータ)
   - [判定ルール（ビルド／単体テスト／Lint）](#判定ルールビルド単体テストlint)
   - [詳細オプションと利用例](#詳細オプションと利用例)
   - [トラブルシューティング](#トラブルシューティング)
4. [ファイル構成](#ファイル構成)
5. [マイルストーン](#マイルストーン)

</details>

## 概要

TeamSOBITS の Public な ROS 2 リポジトリ向けに提供する共通 CI（Reusable Workflow）の使い方ガイドです．
ビルド＋単体テスト用の `ros2-build-test.yml` と，ビルド不要で高速に動く Lint 専用の `ros2-lint.yml` の 2 ワークフローを提供しており，各リポジトリは短い `.github/workflows/ci.yml` を配置するだけで必要なチェックを組み合わせて自動実行できます．

<p align="right">(<a href="#readme-top">上に戻る</a>)</p>

## セットアップ

### 動作要件と対象外リポジトリ

| 項目 | 内容 |
| --- | --- |
| 対象リポジトリ | Public リポジトリ（Private リポジトリおよび Private 依存リポジトリは対象外） |
| 実行環境 | GitHub-hosted Runner（`ubuntu-24.04` / `ubuntu-22.04`） |
| ROS 2 コンテナ | `ros:jazzy-ros-base` / `ros:humble-ros-base` |

以下のリポジトリや検証項目は共通 CI の対象外です（必要に応じて各リポジトリ側で個別 CI やローカル検証チェックリストを運用してください）．

- ROS 1（Noetic 等）リポジトリ
- 非 ROS リポジトリ（TypeScript，C#，Rust，Web，Scratch，Docker 専用等）
- 大規模な upstream fork（`moveit2`，`rosbag2`，`realsense_ros`，`orbbecsdk_ros2` 等：標準ランナーのビルド時間・ディスク容量の上限に当たりやすいため）
- GPU 推論・学習向けライブラリ実行，実機ハードウェアドライバ検証，シミュレーション（Gazebo 等）テスト（共通 CI で確認できるのは CPU でのビルド・インストール・CPU 単体テスト・Lint まで）
- Private リポジトリを `extra_repos` としてクローンする必要がある構成

### 最短導入手順（Jazzy）

1. 導入先リポジトリのルートディレクトリで `.github/workflows/` を作成します．

```sh
mkdir -p .github/workflows
```

2. [templates/ci.yml](../../templates/ci.yml) の内容を `.github/workflows/ci.yml` として配置します．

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

> [!NOTE]
> `.gitignore` に `.github/` が含まれているリポジトリでは，該当行を削除してからコミットしてください．

### Humble 向け設定例

Humble 対象リポジトリでは `branches` を `[humble-devel]` にし，両ジョブで `ros_distro: 'humble'` を指定します．

```yaml
on:
  push:
    branches: [humble-devel]
    paths-ignore: ['**.md', '**.png', '**.jpg', '**.jpeg', '**.gif', '**.svg', 'imgs/**', 'docs/**', 'LICENSE']
  pull_request:
    branches: [humble-devel]
    paths-ignore: ['**.md', '**.png', '**.jpg', '**.jpeg', '**.gif', '**.svg', 'imgs/**', 'docs/**', 'LICENSE']
  workflow_dispatch:

jobs:
  build-test:
    uses: TeamSOBITS/.github/.github/workflows/ros2-build-test.yml@main
    with:
      ros_distro: 'humble'

  lint:
    uses: TeamSOBITS/.github/.github/workflows/ros2-lint.yml@main
    with:
      ros_distro: 'humble'
```

### Lint のみ実行したい場合（ビルドなし）

GPU 依存や重い外部ライブラリ等の理由で CI ビルドを行いたくないリポジトリでは，`build-test:` を省いて `lint:` のみ配置します．`colcon build` や `rosdep` を実行せず，約 30 秒〜1 分で Lint のみチェックできます．

```yaml
jobs:
  lint:
    uses: TeamSOBITS/.github/.github/workflows/ros2-lint.yml@main
```

<p align="right">(<a href="#readme-top">上に戻る</a>)</p>

## 使い方と判定ルール

### 基本パラメータ

`ros2-build-test.yml` の `with:` で指定できる主な入力パラメータは以下のとおりです．

| パラメータ | 型 | 既定値 | 説明 |
| --- | --- | --- | --- |
| `ros_distro` | string | `'jazzy'` | 使用する ROS 2 ディストロ（`'jazzy'` または `'humble'`） |
| `extra_repos` | string | `''` | 追加クローンする Public 依存リポジトリ一覧（改行区切り．`TeamSOBITS/repo`，`TeamSOBITS/repo@branch`，`https://...[@branch]` に対応．ブランチ省略時は `${ROS_DISTRO}-devel`．独自ブランチ名は `TeamSOBITS/sobit_pro@humble-devel_5dof` のように明示指定） |
| `packages_up_to` | string | `''` | `colcon build --packages-up-to` に渡すスペース区切りのパッケージ名 |
| `apt_packages` | string | `''` | 追加で導入する apt パッケージ（スペースまたは改行区切り） |
| `pip_packages` | string | `''` | 追加で導入する pip パッケージ（スペースまたは改行区切り．指定時のみ `python3-pip` を導入） |
| `rosdep_skip_keys` | string | `''` | `rosdep install --skip-keys` に渡すキー一覧（スペースまたは改行区切り．ML 系などで rosdep 未登録のキーを除外する場合に指定） |
| `colcon_ignore_paths` | string | `''` | `COLCON_IGNORE` を配置するパス一覧（改行区切り，`ws/src/` からの相対パス） |
| `verify_files` | string | `''` | ビルド後に存在を確認するファイル一覧（改行区切り，`ws/` からの相対パス） |

`ros2-lint.yml` の `with:` では `ros_distro`，`colcon_ignore_paths`，`lint_strict`（既定 `true`），`skip_linters`（既定 `''`）を指定できます．

### 判定ルール（ビルド／単体テスト／Lint）

| ワークフロー／ステージ | 既定動作 | 失敗時の扱い |
| --- | --- | --- |
| `ros2-build-test.yml`：ビルド（`colcon build` ＋ `verify_files`） | 常に実行 | **Red（失敗）** |
| `ros2-build-test.yml`：単体テスト（Lint 以外の gtest / pytest） | 呼び出し元リポジトリ内のパッケージを自動実行 | テスト失敗・エラーは **Red（失敗）**．テスト 0 件は通過（`require_tests: true` で失敗化可） |
| `ros2-lint.yml`：CMake / C++ Lint（`ament_lint_cmake` / `ament_xmllint` / `ament_cpplint` / `ament_uncrustify`） | ビルドなしでソースに対して実行（C++ ソースがある場合のみ `cpplint` / `uncrustify` を実行） | 既定では **Red（失敗）**．`skip_linters` で個別除外，`lint_strict: false` で警告のみに変更可 |
| `ros2-lint.yml`：Python Lint（`ament_xmllint` ＋ `pytest` の `flake8` / `pep257` / `copyright`．テスト未配置時は `ament_flake8` / `ament_pep257` を直接実行） | ビルドなしでソースに対して実行 | 既定では **Red（失敗）**．`skip_linters` で個別除外，`lint_strict: false` で警告のみに変更可 |

### 詳細オプションと利用例

<details>
<summary>詳細オプション一覧と利用例を見る</summary>

#### 詳細オプション

| 対象 | パラメータ | 型 | 既定値 | 説明 |
| --- | --- | --- | --- | --- |
| `ros2-build-test.yml` | `pip_no_deps` | boolean | `true` | `pip3 install` に `--no-deps` を付与するか（純 Python 依存解決が必要な場合は `false`） |
| `ros2-build-test.yml` | `rosdep_skip_keys` | string | `''` | `rosdep install` でスキップする依存キー（例：`'ultralytics open3d'`） |
| `ros2-build-test.yml` | `parallel_workers` | string | `''` | `colcon build --parallel-workers` に渡す正の整数（OOM 対策用） |
| `ros2-build-test.yml` | `require_tests` | boolean | `false` | 単体テストが 0 件の場合に CI を失敗させるか |
| `ros2-lint.yml` | `lint_strict` | boolean | `true` | Lint 失敗時に CI を Red にするか（`false` で警告のみ） |
| `ros2-lint.yml` | `skip_linters` | string | `''` | スキップするリンター名（スペース・改行区切り．例：`'uncrustify cpplint'`，`ament_` 接頭辞の有無どちらでも可） |
| 共通 | `target_repo` | string | `''` | チェックアウト対象を外部リポジトリ（`owner/repo`）へ切り替える場合に指定（空時は呼び出し元自身） |
| 共通 | `target_ref` | string | `''` | `target_repo` 指定時のブランチ・タグ・コミット SHA |

#### 依存リポジトリ（ブランチ明示）と成果物確認を使う例

依存パッケージを `extra_repos` で取得し（通常ブランチ以外は `@branch` で明示），成果物の配置確認と Lint を並列実行する例です．

```yaml
jobs:
  build-test:
    uses: TeamSOBITS/.github/.github/workflows/ros2-build-test.yml@main
    with:
      extra_repos: |
        TeamSOBITS/sobits_interfaces
        TeamSOBITS/sobit_pro@humble-devel_5dof
      verify_files: |
        install/my_pkg/share/my_pkg/launch/my.launch.py

  lint:
    uses: TeamSOBITS/.github/.github/workflows/ros2-lint.yml@main
    with:
      skip_linters: 'uncrustify'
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
- **ML 系パッケージ等で `rosdep install` が未知キーで失敗する場合**：`rosdep_skip_keys` に該当キーを指定し，必要なら `pip_packages` で代替導入してください．
- **既存 C++ リポジトリで `uncrustify` のフォーマット指摘が大量に出る場合**：`ros2-lint.yml` に `skip_linters: 'uncrustify'`（または一時的に `lint_strict: false`）を指定してください．
- **失敗時の詳細ログを確認したい場合**：失敗すると `ws/log` やテスト／Lint 結果 XML が GitHub Actions の Artifact として 3 日間保存されます．Workflow 実行画面の Artifacts からダウンロードしてください．
- **独自の前処理や Private 依存が必要な場合**：対象リポジトリ側で個別の `.github/workflows/ci.yml` を管理してください．

</details>

<p align="right">(<a href="#readme-top">上に戻る</a>)</p>

## ファイル構成

| パス | 役割 |
| --- | --- |
| [ros2-build-test.yml](ros2-build-test.yml) | 各リポジトリから呼び出す共通ビルド・単体テストワークフロー |
| [ros2-lint.yml](ros2-lint.yml) | 各リポジトリから呼び出すビルド不要の共通 Lint ワークフロー |
| [self-test.yml](self-test.yml) | 本リポジトリ自身の静的チェック・ダミーパッケージ自己検証ワークフロー |
| [`scripts/`](../../scripts) | 共通ワークフローから呼び出すセットアップ・ビルド・テスト・Lint 実行スクリプト |
| [`tests/fixtures/`](../../tests/fixtures) | `self-test.yml` が利用する最小 C++ / Python ダミー ROS 2 パッケージ |
| [templates/ci.yml](../../templates/ci.yml) | 各リポジトリへコピーして使える標準テンプレート |

<p align="right">(<a href="#readme-top">上に戻る</a>)</p>

## マイルストーン

現在の課題や改善予定については，[Issues](https://github.com/TeamSOBITS/.github/issues) を参照してください．

<p align="right">(<a href="#readme-top">上に戻る</a>)</p>
