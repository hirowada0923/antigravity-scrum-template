# セットアップガイド（Setup Guide）

このガイドでは、テンプレートから新規リポジトリを作成し、Antigravity でスクラム開発を回し始めるまでの手順を説明します。

---

## 前提環境

- **Antigravity**（デスクトップ / IDE / CLI `agy`）
- **Python 3.9 以上**（`scripts/token_burndown.py` は Python 標準ライブラリのみで動作し、外部パッケージ不要）
- **Git / GitHub CLI (`gh`)**（Issue 起票・PR 作成・マージフローをエージェントと回すため）

---

## Step 1: テンプレートから新規リポジトリを作成

1. GitHub 上でこのリポジトリの **「Use this template」→「Create a new repository」** をクリックし、自分のリポジトリを作成します。
2. ローカルへクローンします：
   ```bash
   git clone https://github.com/<your-account>/<your-project>.git
   cd <your-project>
   ```

---

## Step 2: 動作チェック（ローカル 1 分確認）

テンプレート同梱のユニットテストとバーンダウン計測が動くか確認します。

```bash
# 1. 回帰テストを実行（すべて PASS すること）
python3 -m unittest discover -s tests -v

# 2. トークン残量を 1 回計測してダッシュボードを生成（Fail-Open）
python3 scripts/token_burndown.py --manual
```

`agy usage` が取得できる環境なら、`.agy-scrum/burndown.html` と `.agy-scrum/burndown/<cycle_id>.html` が生成されます。ブラウザで `.agy-scrum/burndown.html` を開いて確認してください（`.gitignore` 対象のため Git 管理外です）。

---

## Step 3: Antigravity を開いて初期セットアップ（対話で完了）

クローンしたフォルダを Antigravity で開き、チャット欄から初期セットアップを行います。**ゼロから対話で決める方法**と、**他 AI との議論メモや構想 Markdown を持ち込む方法**のどちらでも始められます。

### パターン A: ゼロから対話で始める場合
> **「初期セットアップして」**

同梱スキル [`.agents/skills/scrum-init/SKILL.md`](../.agents/skills/scrum-init/SKILL.md) が起動し、エージェントから 5〜6 問の質問が届きます：

1. プロダクト名と解決したい課題（Why / 対象ユーザー）
2. やらないこと（NOT List）
3. 最初の Product Goal
4. DoD のテスト・検証コマンド（例: `pytest`, `npm test`, `npm run build`）
5. 絶対に壊せない安全ガードレール（例: 本番 DB 保護、API 互換維持）
6. 定例リリースやレビューの希望タイミング

### パターン B: 既存の構想メモ・他 AI との議論 Markdown がある場合（おすすめ）
他 AI との壁打ちログや企画メモの Markdown ファイルがある場合は、そのファイルをリポジトリに置くかチャット欄で `@` メンション／添付して次のように伝えます（本文をそのまま貼り付けても構いません）：

> **「`@idea.md` をもとに初期セットアップして」**

エージェントが資料から読み取れる項目を先に整理してドラフト提示し、**資料に書かれていない不足項目だけ**（例: `やらないこと` や `テストコマンド`・`安全ガードレール`）を差分質問します。すべてをゼロから入力し直す必要はありません。

どちらのパターンでも、回答するとエージェントが [AGENTS.md](../AGENTS.md)・[docs/WORKING_AGREEMENT.md](./WORKING_AGREEMENT.md)・[docs/INCEPTION_DECK.md](./INCEPTION_DECK.md)・[docs/SPRINT_BACKLOG.md](./SPRINT_BACKLOG.md) をプロジェクト固有の内容へ書き換えてくれます。

---

## Step 4: シーン別「会話の始め方」チートシート

このテンプレートでは、**親セッション開始時に自動で現在地を読み込む設計**（[AGENTS.md](../AGENTS.md)）になっています。定型コマンドを覚える必要はありません。

| シーン | 会話の始め方（入力例） | 裏で起きること・使われるスキル |
|---|---|---|
| **初回導入時** | `初期セットアップして` / `@idea.md をもとに初期セットアップして` | `scrum-init` が添付資料の読み取りと不足分の差分インタビューを行い、3 文書と最初のスプリントを作成します。 |
| **普段の朝・作業開始時** | `おはよう` / `今日は何ができそう？` | 親が `WORKING_AGREEMENT`・`INCEPTION_DECK`・`SPRINT_BACKLOG`・Open Issues・`agy usage` を同期し、**①残枠＆ペース ②現在地 ③推奨 Issue Top 3** を提示します。 |
| **Issue に着手する時** | `#12 に着手して` / `認証機能を作りたい` | `scrum-issue-delivery` が DoD と TP を合意したうえで子エージェントへ実装・テスト・PR 作成を委譲します。 |
| **まず調査・比較だけしたい時** | `〇〇の原因を調べて。まだ実装はしないで` | 親が軽量ティア調査や読み取り専用サブエージェントで原因を切り分け、方針案だけを返します。 |
| **週次リセット後・スプリント境界** | `スプリントレビューと次週の計画を立てよう`（または `NEW_SPRINT_DUE=true` 検知時に親から提案） | `scrum-sprint-ceremony` がレビュー → スプリントレトロスペクティブ（バーンダウン等の実測＋プロセス・DoD の振り返り） → `SPRINT_BACKLOG.md` 剪定 → 新セッション切替を案内します。 |
| **長くなった会話を切り替えたい時** | `/compact` または **新しい会話を開く** | 週 1 回のスプリント境界で新しい親会話を開くと、コンテキスト劣化を防げます。 |

---

## Step 5: カスタマイズと運用のコツ

### プロジェクト名の表示を変える
`token_burndown.py` はデフォルトで **リポジトリのフォルダ名**（例: `my-awesome-app`）をダッシュボード見出しと `SessionStart` カードに使います。別名にしたい場合は以下が使えます：
- 環境変数: `AGY_SCRUM_PROJECT_NAME="My Product"`
- CLI 引数: `python3 scripts/token_burndown.py --manual --project-name "My Product"`

### 自動化ジョブのトークン消費を切り分ける
定期実行スクリプト（cron / `launchd` / GitHub Actions ローカルランナー等）の末尾に以下を 1 行添えると、`automation` スコープとしてリポ内開発（`in_repo`）と分けて集計されます：

```bash
python3 scripts/token_burndown.py --event automation >/dev/null 2>&1 || true
```

### トラブルシューティング
- **`agy usage could not be fetched or parsed.` が出る**:
  - `agy` CLI にサインインしているか（`agy usage` を単体で実行して確認）、`PATH` に `agy` が含まれているか確認してください。未取得でもフックや本体作業を止めない **Fail-Open** 設計になっています。
- **`.agents/hooks.json` の `python3` が見つからない環境**:
  - お使いの環境で `which python3` の結果に合わせて `.agents/hooks.json` のコマンドパスを調整してください。
- **`main` へマージしたいのに止まる**:
  - 安全ガードレールにより、PR 作成後に **ユーザーの明示承認** を得てからマージする運用です。「マージして」と指示してください。
