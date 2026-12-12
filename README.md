# Antigravity Scrum Template

**Antigravity で AI エージェントと週次スクラムを安定して回すためのテンプレートリポジトリ** です。

「親エージェント（判断・レビュー）× 子エージェント（実装・テスト・PR 作成）」の役割分離、3 点スクラムドキュメント、3 つの運用スキル、そして `agy usage` ベースのトークンバーンダウン自動可視化を、Python 標準ライブラリのみで即導入できる形でまとめました。

---

## なぜこの運用テンプレートが必要か

| AI 開発で起きがちな課題 | 本テンプレートでの解決策 |
|---|---|
| **親セッションが長くなると判断が劣化する** | 実装・調査・テスト修正をすべて子エージェントへ委譲し、親のコンテキストを軽く保つ。さらに現在地を [docs/SPRINT_BACKLOG.md](./docs/SPRINT_BACKLOG.md) へ外出しして週 1 回リフレッシュする。 |
| **週間トークン枠のペース配分が読めない** | `.agents/hooks.json`（`SessionStart` / `Stop`）で `agy usage` を自動計測し、`.agy-scrum/burndown.html` に 7 日バーンダウン（理想線・前週比較・ブランチ別内訳・過去アーカイブ）を描画する。 |
| **エージェントが勝手に仕様拡大・`main` 直コミットする** | [AGENTS.md](./AGENTS.md) の安全ガードレール（`main` 直接コミット禁止／マージはユーザー承認必須）と [docs/INCEPTION_DECK.md](./docs/INCEPTION_DECK.md) の **NOT List** で境界線を固定する。 |

---

## 全体ワークフロー

```mermaid
flowchart LR
  User["ユーザー"] -->|"会話開始（おはよう / #Nに着手）"| Orch["親エージェント（Orchestrator）"]
  Orch -->|"必読同期"| Docs["WORKING_AGREEMENT / INCEPTION_DECK / SPRINT_BACKLOG"]
  Orch -->|"Issue仕様・DoD合意後に委譲"| Worker["子エージェント（Worker）"]
  Worker -->|"featureブランチ→実装→テスト→PR作成"| GH["GitHub PR（未マージ）"]
  Orch -->|"差分・テストレビュー & 5-Step Pause"| User
  User -->|"明示承認後にマージ"| Main["クリーンな main"]
  Hooks[".agents/hooks.json（SessionStart / Stop）"] -->|"agy usage 自動計測"| Chart[".agy-scrum/burndown.html"]
```

---

## 対応プラン（Google AI Pro / Ultra 推奨）

本テンプレートは **Google AI Pro 以上** での運用を前提に設計していますが、バーンダウン計測（`.agy-scrum/burndown.html`）や `scrum-init` は Free / Plus の出力にも自動対応しています。

| プラン | 想定用途・位置づけ | 特徴・運用のポイント |
| :--- | :--- | :--- |
| **Google AI Pro / Ultra（推奨）** | **本格的な週次スクラムの継続運用** | 上位モデル（Neon / Carbon / Claude 5.5）・Orchestrator・5h 回復枠・Claude バッファを活かし、設計と実装を分離して安定稼働できます。 |
| **Google AI Plus** | **軽量〜中規模プロジェクトの継続運用** | 週間枠の目安は Free の約 2 倍・Pro の約半分。`Gemini 4 Hydrogen` の思考レベル調整（`Low / Medium` 基調）と小タスク直接編集を併用することである程度実用できます。 |
| **Free（Starter Quota）** | **テンプレートの動作確認・お試し用途** | Hooks・Skills・サブエージェント・バーンダウン基盤自体はすべて動作します。ただし **週間枠の消費速度が非常に速く**（初期セットアップ＋極小タスク数本で数十%消費）、継続的な実用運用は難しいため、本格運用には Plus 以上（推奨は Pro 以上）への切り替えをおすすめします。 |

> **補足**: 本ドキュメント内の「親エージェント（Orchestrator）」は **役割名（設計・進行・レビュー担当）** を指しており、Antigravity の Pro 以上限定モデル機能 `Orchestrator` を必須とするものではありません。また、5h 枠や Claude/GPT 枠が存在しない Free / Plus 環境では、`.agy-scrum/burndown.html` の該当 KPI カードは自動的に非表示になります。

---

## 5 分クイックスタート

1. GitHub で **「Use this template」** から新規リポジトリを作成し、ローカルへクローンします。
2. 動作確認を行います：
   ```bash
   python3 -m unittest discover -s tests -v
   python3 scripts/token_burndown.py --manual
   ```
3. Antigravity でリポジトリを開き、**「初期セットアップして」**（すでに構想メモや他 AI との議論 Markdown がある場合は **`「@idea.md をもとに初期セットアップして」`**）と話しかけます。既存資料を読み取ったうえで不足分だけを対話補完し、インセプションデッキ・DoD・初期スプリントが整います。

詳しい手順とカスタマイズ方法は **[docs/SETUP_GUIDE.md](./docs/SETUP_GUIDE.md)** をご覧ください。

---

## 会話の始め方（シーン別）

特別なスラッシュコマンドを覚える必要はありません。以下のように普通に話しかけてください。

- **初回セットアップ**: `初期セットアップして` / `@idea.md をもとに初期セットアップして`
- **普段の朝・何から始めるか迷った時**: `おはよう` / `次は何ができそう？`
  - 親エージェントがトークン残枠・スプリント現在地・Open Issues 推奨 Top 3（TP 目安付き）を自動で整理して提案します。
- **特定の Issue に取り組む時**: `#12 に着手して`
- **まず原因調査・方針比較だけしたい時**: `〇〇の原因を調べて。方針案だけ出して`
- **週次スプリントを締めて次週へ進む時**: `スプリントレビューと来週の計画を立てよう`
- **PR のレビュー報告を受け取った後**: `マージして`

---

## リポジトリ構成と最低限の同梱スキル

```text
.
├── AGENTS.md                           # 薄い入口（必読順・自動起動プロトコル・安全ガードレール）
├── docs/
│   ├── WORKING_AGREEMENT.md            # 役割分担・DoD・5-Step Pause・モデル方針・TP管理の正本
│   ├── INCEPTION_DECK.md               # Why・NOT List・トレードオフ・現在の Product Goal
│   ├── SPRINT_BACKLOG.md               # 100行以内の軽量「プロダクト脳」＆バーンダウン記録
│   └── SETUP_GUIDE.md                  # 導入手順・会話の始め方・トラブルシュート
├── .agents/
│   ├── hooks.json                      # SessionStart / Stop 自動計測フック
│   └── skills/
│       ├── scrum-init/SKILL.md         # 初期セットアップ対話スキル
│       ├── scrum-issue-delivery/SKILL.md  # Issue設計→子委譲→PRレビュー標準スキル
│       └── scrum-sprint-ceremony/SKILL.md # 週次レビュー・レトロ・次週計画スキル
├── .github/
│   ├── ISSUE_TEMPLATE/pbi.md           # 背景・TP目安・DoD付き PBI テンプレート
│   └── PULL_REQUEST_TEMPLATE.md        # 実測テスト結果・マージ承認チェック付き PR テンプレート
├── scripts/
│   └── token_burndown.py               # agy usage 自動計測・SVGダッシュボード・アーカイブ生成
├── tests/
│   └── test_token_burndown.py          # バーンダウン基盤の回帰テスト一式
└── LICENSE                             # MIT License
```

### 同梱 3 スキル（`.agents/skills/`）
1. **`scrum-init`**: テンプレート導入直後の対話インタビュー（既存 Markdown メモからの差分補完にも対応）でドキュメント群と最初のスプリントを一括セットアップします。
2. **`scrum-issue-delivery`**: Issue 起票・DoD 合意 → 子エージェントへの実装/テスト/PR 委譲 → 5-Step Pause レビュー → 承認後マージの標準フローを実行します。
3. **`scrum-sprint-ceremony`**: 週次サイクル境界で「スプリントレビュー → スプリントレトロスペクティブ（バーンダウン等の実測を材料に協働・プロセス・DoD を振り返り） → 次週計画＆`SPRINT_BACKLOG.md` 剪定 → 新セッション案内」をガイドします。

---

## ローカル・トークンバーンダウン（`.agy-scrum/burndown.html`）

- Python 標準ライブラリのみで動作し、外部依存やネットワークアクセスなし（ローカル `agy usage` 呼び出しのみ）で動きます。
- `SessionStart` / `Stop` フック（30 分デバウンス付き・非同期・Fail-Open）で `.agy-scrum/token_burndown.jsonl` へ追記し、以下を自動生成します：
  - `.agy-scrum/burndown.html`（最新スプリント）
  - `.agy-scrum/burndown/<cycle_id>.html`（スプリント別アーカイブ）
- ヘッダの **「← 前週 / 年月グループ付きドロップダウン / 次週 → / 最新へ」** から、過去スプリントの着地・ブランチ別消費・イベント履歴をいつでも振り返れます。

---

## ライセンス

[MIT License](./LICENSE)
