# わかばドライブ / Wakaba Drive

ブラウザで動く 3D 自動車教習シミュレーターです。エンジンのかけ方から S字・クランク・坂道発進・縦列駐車・修了検定コースまで、教習所の構内コースで練習できます。

A 3D driving school simulator that runs in the browser: start the engine, drive the S-curve and the crank, explore the school grounds on foot, and switch between five vehicles.

**Play:** https://github30.github.io/fable52-ds/

## 特長 / Features

- 全 10 課題の教習と、採点なしのフリー走行・構内探索（降車して歩けます）
- ハイブリッド乗用車・軽自動車・中型トラック・大型トラック・大型バスの 5 車種
- 車内視点（ミラー付き）、三人称の追従視点、俯瞰視点
- スマホの傾き（ジャイロ）操作、タッチハンドル、キーボード、ゲームパッド
- 日本語・English・中文・한국어・Tiếng Việt、ライト／ダークテーマ
- 全画面・横向きの PWA（オフライン起動可）、Google One Tap ログイン（進捗は端末内に保存）

## しくみ / How it is built

| 部分 | 内容 |
| --- | --- |
| `engine/` | Rust 製のゲームエンジン（依存クレートなし）。コース生成、車両物理、教習の採点、描画リストの生成までを行い、`wasm32-unknown-unknown` にコンパイルします。 |
| `web/src/game/` | WebGPU レンダラー（3D ライブラリ不使用）、入力、サウンド、HUD とメニュー。 |
| `web/src/site/` | ランディングページ（5 言語）、テーマ、ログイン、Service Worker。 |
| `web/build.mjs` | esbuild で `dist/` に静的サイトを出力します。 |

## 開発 / Development

Rust（`wasm32-unknown-unknown` ターゲット）と Node.js 22 が必要です。

```bash
rustup target add wasm32-unknown-unknown
npm ci
npm test        # エンジンのテスト
npm run build   # エンジンとサイトをビルドして dist/ に出力
npm run serve   # http://localhost:8080/fable52-ds/
```

`claude/bold-ritchie-0pn0f8` または `main` への push で GitHub Actions が GitHub Pages にデプロイします。

## 注意 / Notes

学習・娯楽用のシミュレーターであり、実車の教習の代わりにはなりません。交通ルールは日本の左側通行を前提にしています。実在の教習所・自動車メーカーとは関係ありません。
