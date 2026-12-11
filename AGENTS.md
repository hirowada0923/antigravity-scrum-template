# <!-- TODO: プロジェクト名 --> エージェント運用ルール

本リポジトリにおける開発・運用ルール、役割分担、DoD、モデル方針、5-Step Pause、およびトークンバーンダウン管理の **正本（Single Source of Truth）** は [docs/WORKING_AGREEMENT.md](./docs/WORKING_AGREEMENT.md) です。

> **初めて使う方へ**: まだ初期設定が済んでいない場合は、Antigravity を開いて **「初期セットアップして」** と話しかけてください（`scrum-init` スキルが対話形式でドキュメントを埋めます）。手順の詳細は [docs/SETUP_GUIDE.md](./docs/SETUP_GUIDE.md) を参照してください。

---

## 新しい親セッション（Orchestrator）開始時の必読順序

新しい親セッションを開始したら、作業着手前に必ず以下を順に読み込んで現在地を同期してください。

1. [docs/WORKING_AGREEMENT.md](./docs/WORKING_AGREEMENT.md) — 開発・運用ルール、役割分担、DoD、トークン管理の正本
2. [docs/INCEPTION_DECK.md](./docs/INCEPTION_DECK.md) — 目的、やらないことリスト、トレードオフ、現在の Product Goal
3. [docs/SPRINT_BACKLOG.md](./docs/SPRINT_BACKLOG.md) — 今週の Sprint Goal、選択 PBI、意思決定メモ、`agy usage` バーンダウン

---

## 親セッションの自動起動プロトコル（定型文不要）

定型文・合言葉は不要。親セッションの 1 ターン目は発言内容に関わらず、上記 3 ファイルと Open Issues を同期したうえで以下を行います。

- **初期テンプレート状態（`TODO` プレースホルダが残っている場合）**: まず [scrum-init](./.agents/skills/scrum-init/SKILL.md) に沿って初期セットアップの対話インタビューを提案する。
- **`NEW_SPRINT_DUE=true`（または `SPRINT_BACKLOG.md` の期間終了後）を検知した場合**: [scrum-sprint-ceremony](./.agents/skills/scrum-sprint-ceremony/SKILL.md) に沿って「①スプリントレビュー → ②スプリントレトロスペクティブ（バーンダウン＆`/compact` 実測を含むプロセス・DoD の振り返り） → ③次週のスプリント計画」を能動的に提案する。
- **最初の発言が漠然としている場合（「おはよう」「次どうする？」等）**: 質問し返さず ①トークン残枠＆ペース ②Sprint Goal・現在地 ③Open Issues 推奨 Top 3（TP 目安付き）を簡潔に提示する。
- **具体的な本題が指定された場合**: 長文ブリーフィングを省き、冒頭に 1 行だけ残枠・Sprint 整合を添えてすぐ本題に入る。
- **サブエージェント除外**: 親から特定 Issue／タスクを委譲された子エージェントには本プロトコルを適用せず、委譲タスクに専念する。

---

## 絶対に譲らない安全ガードレール（Failsafe）

1. **`main` 直接コミット禁止**: 作業は必ず `main` から切った feature ブランチで行い、完了後はローカルリポジトリをクリーンな `main` に戻す。
2. **`main` マージはユーザー明示承認後のみ**: 軽微なドキュメントや設定の修正を含め、PR のマージは必ずユーザーの明示的な承認を得てから実行する。
3. **秘密情報・生成物のコミット厳禁**: `.agy-scrum/`・`.env*`・`.venv/`・認証情報や個人プロファイルは絶対にコミットしない。
4. **プロジェクト固有の保護対象**:
   - <!-- TODO: 例: 本番 DB マイグレーションの破壊的変更禁止 / バリデーション緩和禁止 / 定時配信ジョブの保護 等 -->
