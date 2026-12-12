---
name: scrum-init
description: >-
  テンプレートから作成したプロジェクトの初期セットアップを対話形式で完了するスキル。
  「初期セットアップして」「インセプションデッキを作りたい」「このテンプレートを使い始めたい」と言われた時、
  既存の構想メモ・要件案・他 AI との議論 Markdown を添付／メンションされた時、
  または docs/INCEPTION_DECK.md・docs/WORKING_AGREEMENT.md・AGENTS.md に TODO プレースホルダが残っている時に使う。
---

# スクラム運用 初期セットアップ手順（`scrum-init`）

テンプレート導入直後のリポジトリに対して、ユーザーへ短い対話インタビューを行い、スクラム運用の正本ドキュメント群をプロジェクト固有の内容へ仕上げます。

## 進め方

1. **現状ファイル・持ち込み資料・トークンリセット日時の確認**
   - ユーザーが添付・`@` メンション・貼り付けした既存資料（構想メモ、企画案、他 AI との議論 Markdown 等）があれば **最優先で全文読み込み**、すでに合意・記述されている内容（目的・対象ユーザー・やりたいこと・技術スタック・制約など）を抽出する。
   - [AGENTS.md](../../../AGENTS.md)、[docs/WORKING_AGREEMENT.md](../../../docs/WORKING_AGREEMENT.md)、[docs/INCEPTION_DECK.md](../../../docs/INCEPTION_DECK.md)、[docs/SPRINT_BACKLOG.md](../../../docs/SPRINT_BACKLOG.md) を読み、未記入の `<!-- TODO -->` 箇所を確認する。
   - `agy usage`（または `python3 scripts/token_burndown.py --manual`）および可能なら `agy models` を実行し、利用者固有の次回リセット日時（`gemini_weekly_reset`）・残り日数・週間残枠（%）とプラン種別（`Five Hour` / `Claude and GPT models` の有無・利用可能モデル）を判定する。
   - `git remote -v` や `package.json` / `pyproject.toml` 等が既にあれば、リポジトリ名・テストコマンド候補を事前に拾っておく。

2. **差分インタビュー（重複質問の禁止）**
   - **持ち込み資料がある場合**:
     1. まず「資料から読み取った整理案（Why / 対象・提供価値 / Product Goal 候補など）」を簡潔なドラフト要約として提示する。
     2. **資料から読み取れなかった不足項目だけ** をピンポイントで質問する（特に議論メモで抜けやすい `やらないこと（NOT List）`・`DoD 検証コマンド`・`絶対に壊せない安全ガードレール`・`単一の Product Goal への絞り込み` を優先確認）。すでに資料に書かれている内容を聞き直さない。
     3. 資料だけで大半が埋まる場合は 1〜2 問の確認（またはドラフト承認のみ）でステップ 3 へ進む。
   - **資料がないゼロスタートの場合**（1 回で 5〜6 問まで・箇条書きで簡潔に）:
     1. **プロダクト名と概要**（誰のどんな課題を解決するか / エレベーターピッチ）
     2. **やらないこと（NOT List）**（スコープ膨張や AI の過剰実装を防ぐ境界線 2〜3 個）
     3. **最初の Product Goal**（直近数スプリントで達成したい単一ゴール）
     4. **DoD の検証コマンド**（例: `pytest`, `npm test`, `npm run lint` など、PR マージ前に必ず通すコマンド）
     5. **絶対に壊せない安全ガードレール**（例: 本番 DB スキーマ変更禁止、秘密情報保護、公開 API 互換維持など）
     6. **定例リズム**（週間トークンリセット時刻は `agy usage` に自動追従するため、定時リリースやレビュー曜日の希望があれば確認）

3. **ドキュメントと最初のスプリントの生成・更新**
   - 回答内容をもとに以下を更新し、`<!-- TODO -->` プレースホルダをすべて解消する：
     - `AGENTS.md`: プロジェクト名・固有の安全ガードレール
     - `docs/WORKING_AGREEMENT.md`: GitHub リポジトリ名（`owner/repo`）・DoD 検証コマンド・固有ガードレール・（必要なら）定例レビュータイミング。判定したプランに合わせて運用方針も調整する:
       - **Free / Plus（Weekly のみ・`Gemini 4 Hydrogen` 中心）の場合**: モデル方針を「`Gemini 4 Hydrogen` の思考レベル調整（`Low / Medium` 基調、重要設計や難問のみ `High / XHigh`）」へ調整し、週間枠節約のため小タスクは子エージェントを立ち上げず単一セッションで直接実装してよい旨を追記する（Free は動作確認・お試し向け、Plus は軽〜中規模向けであることも添える）。
     - `docs/INCEPTION_DECK.md`: 作成日・Why・エレベーターピッチ・Product Box・NOT List・トレードオフ・Product Goal・リスク
     - `docs/SPRINT_BACKLOG.md`: 最初のスプリント（`Sprint 1`）の期間・最初の Sprint Goal・初期タスク・最新 `agy usage` 実測値（全体 100 行以内を維持。Free / Plus の場合は `5h` / `Claude and GPT models` 行を削除し `Gemini Models` のみにする）。期間は以下の基準で提案・確定する:
       - 次回リセットまで **残り 2 日以上**: 次回 `gemini_weekly_reset` を終了日とする **短縮版 `Sprint 1`**（残枠に見合う軽めの目標を設定し、`Sprint 2` から 7 日フルサイクルに合流）
       - 次回リセットまで **残り 24 時間未満**: セットアップのみ完了させ、次々回のリセット日（+7 日後）を終了日に設定
       - ユーザーが希望する固定曜日がある場合はその曜日を優先（バーンダウンは個人の週間リセット周期のまま参照）

4. **動作確認と完了報告**
   - `python3 -m unittest discover -s tests -v` と `python3 scripts/token_burndown.py --manual` を実行し、`.agy-scrum/burndown.html` が生成されること、`git status` に `.agy-scrum/` が含まれないことを確認する。
   - 更新内容の要約をユーザーへ提示し、作業ブランチで変更した場合は PR 作成またはコミット承認を仰ぐ（`main` 直接コミット・無断マージ禁止）。
