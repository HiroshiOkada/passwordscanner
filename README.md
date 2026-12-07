# passwordscanner

指定したディレクトリにパスワードやパスフレーズ等が含まれていないかチェックする。

スキャンは手元のファイルだけを読む。LLM は使わない。スキャンの途中でネットワークにも出ない。

## 使い方

```bash
python3 -m passwordscanner <ディレクトリ>
python3 -m passwordscanner .
python3 -m passwordscanner src --exclude fixtures --unexclude dist
python3 -m passwordscanner . --config .passwordscanner.json
python3 -m passwordscanner . --show-match
python3 -m passwordscanner . --first-per-file
python3 -m passwordscanner . --format json
uvx git+https://github.com/HiroshiOkada/passwordscanner
python3 -m unittest discover -s tests -v
```

`uvx` に Git URL だけを渡すと、プロジェクト名 `passwordscanner` と同じコンソールスクリプトを起動する。URL のあとにコマンド名は要らない。引数は `python3 -m passwordscanner` と同じ。名前が違うコマンドを選ぶときは `uvx --from <URL> <コマンド>` を使う。

終了コードは、検出なしが `0`、検出ありが `1`、パスや設定のエラーが `2`。

既定の出力は `パス:行:列: [ルール] 伏せ字 (len 長さ)`。12 文字未満は両端 1 文字、それ以上は両端 2 文字だけ残し、真ん中は `***` にする。全文は `--show-match` のときだけ出す。`--first-per-file` を付けると、各ファイルで最初に見つかった 1 件だけを出す。付けないときは、そのファイルの検出をすべて出す。標準エラーの件数も、出した行の数になる。

```text
notes.txt:3:7: [embedded-symbol] a***g (len 8)
```

## ヒューリスティック

空白で区切ったあと、`= ( ) [ ] , ;` ではさらに切る。代入や関数呼び出しの値だけを見るためで、`acde$efg` にはこれらの文字が無いので 1 トークンのまま残る。前後の引用符と、端にある `. , ; : ! ?` は外す。

日本語・中国語・韓国語・タイ語など、空白で単語を切らない文字がトークンの半分以上なら、その文字を除いた残りだけを判定する。除いたあともまだ長ければ検出する。

| ルール | 条件 |
| --- | --- |
| `embedded-symbol` | 長さ 8 以上で、英単語に出てこない記号がある。記号の両隣が英数字（`acde$efg`）か、記号を除くと英数字だけが残る（`#include` のような形。ただし許可リストに入るものは除く） |
| `mixed-shape` | 長さ 8 以上で、普通の英単語や `_` 付きの識別子ではなく、英字と数字が混ざる、大文字小文字の切り替わりが激しい（隣り合う英字の 6 割以上）、子音が 6 文字以上続く、または長さ 16 以上でシャノンエントロピーが 3.8 以上 |
| `long-string` | 上の文字を除いた残りが 40 文字以上で、英字か数字を含む。英字だけのとても長いトークンもここ |

普通の英単語（小文字、大文字、先頭だけ大文字、穏やかな CamelCase。母音の割合は 0.12 から 0.85。`y` も母音）は出さない。`password` や `JavaScript` は出ない。`password1` は数字が付いているので出る。

記号として見るもの: `@ # $ % ^ & * + ~ \ | < > { } [ ] ! ?`

見ないもの: `_ - . / :` と引用符。`_` 付きの名前（`cJSON_Parse` や `UNITY_UINT32`）は識別子として落とす。サンプルの C コードがこの形ばかりだった。`password1` には `_` が無いので残る。英字も数字も無い飾り（`/*----*/` など）は出さない。

## 除外ディレクトリ

ディレクトリ名が次のいずれかなら、その中は読まない。

`.git` `.hg` `.svn` `node_modules` `vendor` `dist` `build` `target` `__pycache__` `.venv` `venv` `.tox` `.nox` `.mypy_cache` `.pytest_cache` `.ruff_cache` `coverage` `.next` `.nuxt` `bower_components` `Pods` `.gradle`

`--exclude 名前` で足す。`--unexclude 名前` で外す。同じ名前を両方に書いたときは除外が勝つ。

走査先の `.passwordscanner.json`、または `--config` で渡した JSON でも同じことができる。

```json
{"exclude": ["fixtures"], "unexclude": ["dist"]}
```

NUL バイトを含むファイルと、画像・アーカイブなどの決まった拡張子は読まない。1 MiB を超えるファイルも既定では読まない（`--max-bytes`）。

## 許可リスト

サンプルをスキャンしてから、繰り返し出た非秘密の形だけを入れた。根拠の件数とリポジトリは `samples/NOTES.md` と `passwordscanner/allowlist.py` にある。パターンに当たった部分だけを除き、残りはもう一度判定する。

`acde$efg` はどのパターンにも当てはまらない。`$` が英字のあいだにあり、`$...$` の数式でも `$VAR` でもない。`$\overrightarrow{CD}$` はインライン数式かつ `\overrightarrow` コマンドなので出ない。`\overrightarrow{AB}` のように `$` が無い形も、ノートに実際にあったので出ない。

| 名前 | 外すもの | 根拠になったリポジトリ |
| --- | --- | --- |
| `latex-command` | `\newcommand` や `\overrightarrow{CD}`、C の `\n` / `\uXXXX`。ノートでは `x\in` や `\times\overrightarrow` のように直前の文字にくっつくので、直前が英字でも外す | cam-notes、cs224n-winter17-notes、dl4mt-tutorial、sb2nov/resume、cJSON |
| `latex-inline-math` | `$...$` のうち、中にコマンドか `_` か `^` があるもの。`$\overrightarrow{CD}$` はここ。`$` が一つの `acde$efg` や、中身がただの語の `$secret$` は残す | cam-notes、cs224n、dl4mt-tutorial |
| `latex-brace-word` | `{equation}` や `definition}` のように英単語と波括弧だけ | cam-notes、cs224n、resume |
| `latex-comment-word` | `%Suppose` のように `%` が英単語の頭にくっついたもの。`acde%efg` は残す | cam-notes、cs224n |
| `scientific-notation` | `6.18...e-11` のような指数表記 | cam-notes（約 5182 件） |
| `hash-identifier` | `#include` や Makefile / Perl の `#コメント語`。`acde#efg` は残す | cJSON、dl4mt-tutorial、sampleproject、cam-notes |
| `shell-braced-var` | トークン全体が `${VAR}` | cJSON、dl4mt-tutorial |
| `shell-var` | トークン全体が `$VAR`。`acde$efg` は残す | dl4mt-tutorial、cJSON、cs224n |
| `url` | トークン全体が `http(s)://...` で `@` を含まない。`https://user:secret@host` は残す | スキャンした各リポジトリ |
| `email` | `name@example.com`。ドットの無い `acde@efg` は残す | cJSON、sampleproject、resume、cam-notes |
| `c-pointer` | `*pointer` のように先頭が `*` の名前。`acde*efg` は残す | cJSON（161 件） |
| `at-identifier` | `@options` や変更履歴の `@名前`。`acde@efg` は残す | cJSON（123 件） |
| `github-action` | `actions/checkout@v3` や `owner/repo@master` | sampleproject、cJSON、is-plain-obj、resume |

`acde\efg` は `\efg` がコマンドと同じ形なので出ない。これは数式の `x\in` を落とすための制限である。

## サンプル

公開リポジトリを `samples/` に浅くクローンしてスキャンした。クローン自体は git に入れない。記録は `samples/NOTES.md`。

コード: [pypa/sampleproject](https://github.com/pypa/sampleproject)、[DaveGamble/cJSON](https://github.com/DaveGamble/cJSON)、[sindresorhus/is-plain-obj](https://github.com/sindresorhus/is-plain-obj)

数式・LaTeX: [nyu-dl/dl4mt-tutorial](https://github.com/nyu-dl/dl4mt-tutorial)、[stanfordnlp/cs224n-winter17-notes](https://github.com/stanfordnlp/cs224n-winter17-notes)、[dalcde/cam-notes](https://github.com/dalcde/cam-notes)、[sb2nov/resume](https://github.com/sb2nov/resume)

許可リストのあと（伏せ字の例）:

```text
.travis.yml:16:9: [mixed-shape] l***0 (len 8)
CHANGELOG.md:248:62: [mixed-shape] 3b***9d (len 40)
```

上は cJSON の、数字の付いた名前と 40 文字の 16 進（コミット SHA に見える）。`password1` や長い 16 進トークンと同じ形なので許可リストには入れていない。`\overrightarrow` の残りは 0 件。sampleproject は 0 件になった。

## 制限

- 英単語を空白なしでつないだ短いパスフレーズ（`correcthorsebatterystaple` は 25 文字）は、数字も記号も無ければ出ない。40 文字以上なら `long-string` になる。
- `pointer1` や `Win32API` のように、識別子に数字だけ付いた名前は `password1` と区別しない。
- TypeScript の `Foo<Bar<Baz` は is-plain-obj に残っている。1 リポジトリだけだったので許可リストにはしていない。
- 辞書は持たない。形だけを見る。
