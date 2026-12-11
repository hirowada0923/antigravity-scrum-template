---
name: scrum-sprint-ceremony
description: >-
  週次スプリントの締め（レビュー＆レトロスペクティブ）と次スプリント計画を行うスキル。
  SessionStart で NEW_SPRINT_DUE=true が検知された時、またはユーザーから
  「スプリントレビューして」「今週の計画を立てよう」「レトロしよう」と言われた時に使う。
---

# 週次スプリント・セレモニー手順（`scrum-sprint-ceremony`）

週間トークン枠のリセットやスプリント境界を迎えた際に、**①スプリントレビュー → ②スプリントレトロスペクティブ → ③スプリント計画 → ④親セッション切り替え案内** をこの順で実施します。

## 1. スプリントレビュー（成果確認）
- 対象期間中に完了した Issue / PR（`gh pr list --state merged` や `git log`）および `docs/SPRINT_BACKLOG.md` の `Done` / `Doing` を確認する。
- [docs/INCEPTION_DECK.md](../../../docs/INCEPTION_DECK.md) の **Product Goal** にどれだけ近づいたか、計画外で持ち越したタスクは何かを簡潔に整理する。

## 2. スプリントレトロスペクティブ（検査と適応）

バーンダウン等の定量データを振り返りの材料にしつつ、**協働（Human × AI）・プロセス・ツール・Definition of Done（DoD）** を検査し、次のスプリントで試す改善アクション（適応）をユーザーと合意する。

1. **事実データの確認（振り返りの材料）**
   - `agy usage`、`.agy-scrum/burndown.html`、`.agy-scrum/token_burndown.jsonl` から以下を確認する：
     - 週間枠の最終消化率と理想線との差（使い切り・余り・枯渇の有無）
     - 消費内訳（`in_repo` / `automation` / `external`）とブランチ別消費
   - 親セッションでの `/compact` 発生回数や、PR レビューでの差し戻し・手戻りの有無を確認する。
2. **スクラム観点の振り返り（KPT 等でユーザーと対話）**
   - **協働・コミュニケーション（Human × AI）**: 親（設計・レビュー）× 子（実装）の役割分担は機能したか、5-Step Pause や質問の粒度は適切だったか、仕様の認識ズレはなかったか。
   - **プロセス・ツール**: Issue の粒度・TP（`S / M / L`）見積り精度・モデルティア配分（上位推論 / 実装標準 / 軽量定型）・自動化フックは適切だったか。
   - **品質・DoD**: DoD のテストや検証で不具合を防げたか、逆に漏れた観点や過剰・不足していた安全ガードレールはないか。
3. **適応（改善アクションの確定）**
   - 次のスプリントで実際に試す改善アクションを **1〜2 点** に絞って合意する。
   - 運用ルールや完了条件の更新が必要な場合は、合意のうえで [WORKING_AGREEMENT.md](../../../docs/WORKING_AGREEMENT.md)・[AGENTS.md](../../../AGENTS.md)・`.agents/skills/` へ反映する。

## 3. 次スプリント計画（Sprint Planning）
- `agy usage` の次回 `gemini_weekly_reset` を確認し、次スプリントの期間（`YYYY-MM-DD 〜 YYYY-MM-DD HH:MM JST`）を設定する。
- Open Issues（`gh issue list --state open`）と Product Goal を照らし合わせ、今週の **Sprint Goal**（1 つ）と **選択 PBI（TP 目安付き）** をユーザーと合意する。
- [docs/SPRINT_BACKLOG.md](../../../docs/SPRINT_BACKLOG.md) を上書き剪定する：
  - 古い完了ログを削り、**全体 100 行以内** を保つ。
  - 直近の意思決定・見送りメモ、最新の `agy usage` 実測値を記録する。
  - `main` 直接コミットを避け、feature ブランチで更新 → テスト確認 → PR 作成 → ユーザー承認後にマージする（軽微更新をまとめて 1 PR にしてよい）。

## 4. 新しい親セッションへの切り替え案内
- バックログ更新のマージが完了したら、多重 `/compact` による文脈劣化を防ぐため、ユーザーへ **新しい親セッション（会話）を開いて「おはよう」等から次スプリントを始める** ことを提案する。
