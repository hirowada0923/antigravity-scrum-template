---
name: scrum-init
description: >-
  テンプレートから作成したプロジェクトの初期セットアップを対話形式で完了するスキル。
  「初期セットアップして」「インセプションデッキを作りたい」「このテンプレートを使い始めたい」と言われた時、
  または docs/INCEPTION_DECK.md・docs/WORKING_AGREEMENT.md・AGENTS.md に TODO プレースホルダが残っている時に使う。
---

# スクラム運用 初期セットアップ手順（`scrum-init`）

テンプレート導入直後のリポジトリに対して、ユーザーへ短い対話インタビューを行い、スクラム運用の正本ドキュメント群をプロジェクト固有の内容へ仕上げます。

## 進め方

1. **現状ファイルの確認**
   - [AGENTS.md](../../../AGENTS.md)、[docs/WORKING_AGREEMENT.md](../../../docs/WORKING_AGREEMENT.md)、[docs/INCEPTION_DECK.md](../../../docs/INCEPTION_DECK.md)、[docs/SPRINT_BACKLOG.md](../../../docs/SPRINT_BACKLOG.md) を読み、未記入の `<!-- TODO -->` 箇所を確認する。
   - `git remote -v` や `package.json` / `pyproject.toml` 等が既にあれば、リポジトリ名・テストコマンド候補を事前に拾っておく。

2. **ユーザーへの質問（1 回で 5〜6 問まで・箇条書きで簡潔に）**
   以下の未確定事項をまとめて質問する（リポ名や技術スタックがすでに推測できる場合は「確認のみ」にする）：
   1. **プロダクト名と概要**（誰のどんな課題を解決するか / エレベーターピッチ）
   2. **やらないこと（NOT List）**（スコープ膨張や AI の過剰実装を防ぐ境界線 2〜3 個）
   3. **最初の Product Goal**（直近数スプリントで達成したい単一ゴール）
   4. **DoD の検証コマンド**（例: `pytest`, `npm test`, `npm run lint` など、PR マージ前に必ず通すコマンド）
   5. **絶対に壊せない安全ガードレール**（例: 本番 DB スキーマ変更禁止、秘密情報保護、公開 API 互換維持など）
   6. **定例リズム**（週間トークンリセット時刻は `agy usage` に自動追従するため、定時リリースやレビュー曜日の希望があれば確認）

3. **ドキュメントと Sprint 0 の生成・更新**
   - 回答内容をもとに以下を更新し、`<!-- TODO -->` プレースホルダをすべて解消する：
     - `AGENTS.md`: プロジェクト名・固有の安全ガードレール
     - `docs/WORKING_AGREEMENT.md`: GitHub リポジトリ名（`owner/repo`）・DoD 検証コマンド・固有ガードレール・（必要なら）定例レビュータイミング
     - `docs/INCEPTION_DECK.md`: 作成日・Why・エレベーターピッチ・Product Box・NOT List・トレードオフ・Product Goal・リスク
     - `docs/SPRINT_BACKLOG.md`: `Sprint 0`（または `Sprint 1`）の期間（`agy usage` の次回リセット日時まで）・最初の Sprint Goal・初期タスク・最新 `agy usage` 実測値（全体 100 行以内を維持）

4. **動作確認と完了報告**
   - `python3 -m unittest discover -s tests -v` と `python3 scripts/token_burndown.py --manual` を実行し、`.agy-scrum/burndown.html` が生成されること、`git status` に `.agy-scrum/` が含まれないことを確認する。
   - 更新内容の要約をユーザーへ提示し、作業ブランチで変更した場合は PR 作成またはコミット承認を仰ぐ（`main` 直接コミット・無断マージ禁止）。
