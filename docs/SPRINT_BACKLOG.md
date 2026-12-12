# スプリントバックログ（Sprint Backlog）

> **運用ルール**: 毎週スプリント境界に上書き・剪定する軽量ファイル（100 行以内目安）。親エージェントがフレッシュな状態で現在地を即座に把握するためのプロダクト脳。  
> **関連ドキュメント**: [INCEPTION_DECK.md](./INCEPTION_DECK.md) / [WORKING_AGREEMENT.md](./WORKING_AGREEMENT.md) / [AGENTS.md](../AGENTS.md)

---

## 1. 現在のスプリント: Sprint 1（最初のスプリント）

- **期間**: `YYYY-MM-DD 〜 YYYY-MM-DD HH:MM JST`
- **Sprint Goal**: プロジェクトの目的・安全ガードレール・検証手順を確定し、Issue 駆動＋トークンバーンダウン付きの週次スクラム運用を開始できる状態にする。

---

## 2. 選択 PBI / 今週の進捗

### Done
- テンプレート導入・環境確認

### Doing
- **初期セットアップ**: [INCEPTION_DECK.md](./INCEPTION_DECK.md) / [WORKING_AGREEMENT.md](./WORKING_AGREEMENT.md) / [AGENTS.md](../AGENTS.md) のプロジェクト固有項目記入

### 次スプリント候補メモ
- `<!-- TODO: 次スプリントで着手したい Issue / テーマ -->`

---

## 3. 直近の重要な意思決定・見送りメモ

- （初期セットアップ後に意思決定・見送り理由をここへ 1 行ずつ記録する）

---

## 4. トークン・バーンダウン & ベロシティ（`agy usage` 実測）

- **週間リセット**: `agy usage` の `gemini_weekly_reset` に自動追従
- **ローカルリアルタイム可視化**: `.agy-scrum/burndown.html`（最新）および `.agy-scrum/burndown/<cycle_id>.html`（スプリント別アーカイブ）に自動出力
- **実測スナップショット（未計測）**:
  - **Gemini Models**: Weekly Limit Remaining `--%`（Pro/Ultra のみ `5h --%`）
  - **Claude and GPT models**（Pro/Ultra のみ・Free/Plus は削除）: Weekly `--%` / 5h `--%`（バッファ温存）
- **親セッション `/compact` 回数**: `0回`
- **TP（トークンポイント）仮基準**:
  - **`S = 1 TP`**（週間枠消費目安 `3〜5%`）
  - **`M = 3 TP`**（週間枠消費目安 `10〜15%`）
  - **`L = 5〜8 TP`**（週間枠消費目安 `20〜30%`）
  - ※ 今後 2〜3 スプリントのレトロスペクティブで実効週間ベロシティをキャリブレーションする。
