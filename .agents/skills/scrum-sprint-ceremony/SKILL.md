---
name: scrum-sprint-ceremony
description: >-
  週次スプリントの締め（レビュー＆レトロスペクティブ）と次スプリント計画を行うスキル。
  SessionStart で NEW_SPRINT_DUE=true が検知された時、またはユーザーから
  「スプリントレビューして」「今週の計画を立てよう」「レトロしよう」と言われた時に使う。
---

# 週次スプリント・セレモニー手順（`scrum-sprint-ceremony`）

週間トークン枠のリセットやスプリント境界を迎えた際に、**①レビュー → ②レトロ＆バーンダウン確認 → ③次スプリント計画 → ④親セッション切り替え案内** をこの順で実施します。

## 1. スプリントレビュー（成果確認）
- 対象期間中に完了した Issue / PR（`gh pr list --state merged` や `git log`）および `docs/SPRINT_BACKLOG.md` の `Done` / `Doing` を確認する。
- [docs/INCEPTION_DECK.md](../../../docs/INCEPTION_DECK.md) の **Product Goal** にどれだけ近づいたか、計画外で持ち越したタスクは何かを簡潔に整理する。

## 2. レトロスペクティブ＆トークン・バーンダウン振り返り
- `agy usage`（および `.agy-scrum/burndown.html` / `.agy-scrum/token_burndown.jsonl`）を確認し、以下を振り返る：
  - 週間枠の最終消化率と理想線との差（使い切り・余り・枯渇の有無）
  - 消費内訳（`in_repo` / `automation` / `external`）とブランチ別消費
  - 親セッションでの `/compact` 発生回数（文脈劣化が起きなかったか）
  - 実績に基づく **TP（`S / M / L`）の見積り精度・モデルティア配分（上位推論 / 実装標準 / 軽量定型）** の改善点（1〜2 点のアクションに絞る）

## 3. 次スプリント計画（Sprint Planning）
- `agy usage` の次回 `gemini_weekly_reset` を確認し、次スプリントの期間（`YYYY-MM-DD 〜 YYYY-MM-DD HH:MM JST`）を設定する。
- Open Issues（`gh issue list --state open`）と Product Goal を照らし合わせ、今週の **Sprint Goal**（1 つ）と **選択 PBI（TP 目安付き）** をユーザーと合意する。
- [docs/SPRINT_BACKLOG.md](../../../docs/SPRINT_BACKLOG.md) を上書き剪定する：
  - 古い完了ログを削り、**全体 100 行以内** を保つ。
  - 直近の意思決定・見送りメモ、最新の `agy usage` 実測値を記録する。
  - `main` 直接コミットを避け、feature ブランチで更新 → テスト確認 → PR 作成 → ユーザー承認後にマージする（軽微更新をまとめて 1 PR にしてよい）。

## 4. 新しい親セッションへの切り替え案内
- バックログ更新のマージが完了したら、多重 `/compact` による文脈劣化を防ぐため、ユーザーへ **新しい親セッション（会話）を開いて「おはよう」等から次スプリントを始める** ことを提案する。
