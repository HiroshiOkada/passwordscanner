# サンプルスキャンの記録

公開リポジトリを `git clone --depth 1` でこのディレクトリに置いてスキャンした。クローンは `.gitignore` してあり、このメモだけを残す。スキャン本体は通信しない。

## クローン

| ディレクトリ | リポジトリ | 目的 |
| --- | --- | --- |
| `pypa__sampleproject` | pypa/sampleproject | 小さな Python プロジェクト |
| `DaveGamble__cJSON` | DaveGamble/cJSON | C のソース、`#include`、ポインタ |
| `sindresorhus__is-plain-obj` | sindresorhus/is-plain-obj | 小さな TypeScript |
| `nyu-dl__dl4mt-tutorial` | nyu-dl/dl4mt-tutorial | LaTeX（`\overrightarrow` の `\newcommand`）と Perl |
| `stanfordnlp__cs224n-winter17-notes` | stanfordnlp/cs224n-winter17-notes | 講義ノートの数式 |
| `dalcde__cam-notes` | dalcde/cam-notes | 数学ノート。`\overrightarrow{AB}` など |
| `sb2nov__resume` | sb2nov/resume | 履歴書の LaTeX |

## 最初に多かった誤検出

ヒューリスティックを「英単語らしいもの以外」と「記号が語の中にあるもの」だけにすると、次が大半だった。

- cJSON: 最初 10133 件。関数呼び出し（`(` がトークンにくっつく）、`cJSON_Parse` や `UNITY_UINT32` のような `_` 付きの名前、`#include`（390 件以上）、`/*----*/` の罫線。
- cs224n ノート: 4860 件。そのうちバックスラッシュのコマンドが 3441 件。`\overrightarrow{king}` や `\overrightarrow{h}_t` が 16 件。
- cam-notes: 許可リストの前で約 15.9 万件。コマンドだけで約 14.5 万件。`\overrightarrow{AB}` `{AC}` `{BC}` などが 36 件。
- dl4mt: `\newcommand{\ora}{\overrightarrow}` が `docs/cgru.tex` にある。Perl の `$reference` や `#special` も出た。

これに対して、許可リストとは別に次を変えた。

- `= ( ) [ ] , ;` でトークンを切る。`PASSWORD=hunter22` や `foo(acde$efg)` の値が残る。
- `_` を含む識別子（`UNITY_UINT32` を含む）は出さない。`password1` には `_` が無いので出る。
- 英字も数字も無い長い記号列は出さない。

## 許可リストに入れた形

件数は、入れる前のスキャンでその形がトークンに含まれていた数。

| 形 | 例（秘密ではない） | 出どころ |
| --- | --- | --- |
| LaTeX コマンド | `\usepackage{sectsty}`、`\overrightarrow{AB}`、`\overrightarrow{h}_t`、C の `\uXXXX` | cam-notes 約 145566、cs224n 3682、dl4mt 288、resume 122、cJSON 234 |
| `$...$` で中にコマンドか `_` か `^` | `$\alpha$`、`$x_{t-1}$`、`$\overrightarrow{CD}$` と同じ形 | cam-notes 約 12351、cs224n 145、dl4mt 78 |
| 英単語と `{}` だけ | `{equation}`、`definition}`、`Technology}{Atlanta` | cam-notes、cs224n 283、resume |
| `%` の直後が英単語 | `%Suppose`、`%Therefore`、`%Similarly` | cam-notes 100、cs224n 5 |
| 指数表記 | `6.181637495665343e-11` | cam-notes 5182（ほぼ全部別の数値） |
| 先頭が `#` の識別子 | `#include`、Makefile の `#library`、Perl の `#special` | cJSON 478、dl4mt 51、sampleproject 11、cam-notes 30 |
| トークン全体が `${VAR}` | CMake / Travis / シェル | cJSON 78、dl4mt 40 |
| トークン全体が `$VAR` | Perl の `$reference` | dl4mt の `$識別子` 118、cJSON 16。cs224n の 42 件には数式の `$x` も混ざるので、全体が `$VAR` のときだけ外す |
| `@` の無い URL | ドキュメントの `https://...` | cJSON 176、cs224n 50、cam-notes 20、sampleproject 20、dl4mt 17、resume 3 |
| メールアドレス | `ksm@pobox.com`、`author@example.com`、`sourabh@sourabhbajaj.com`、`coolwanglu@gmail.com` | cJSON 6、sampleproject 2、resume 1、cam-notes 1 |
| 先頭が `*` の名前 | `*pointer`、`*filename`（161 件、58 種類） | cJSON だけだが同じ形が繰り返された |
| 先頭が `@` の識別子 | `@options` が 76 件、変更履歴の `@YanhaoMo` など合計 123 件 | cJSON |
| GitHub Actions | `actions/checkout@v3`、`pypa/gh-action-pypi-publish@release/v1`、`.../build_fuzzers@master` | sampleproject 5、cJSON、is-plain-obj、resume |

`acde$efg` は `$` の前に英字があり、`$` が 1 つなので、上のどれにも当てはまらない。テストで固定している。

`$\overrightarrow{CD}$` はインライン数式のパターンとコマンドのパターンの両方に当たる。ノートにあった `\overrightarrow{AB}` や `\times\overrightarrow{OB}` も、許可リストのあと 0 件になった。

Makefile の `$(CC)` は `(` `)` で切れるので、許可リストには入れていない。切ったあとの名前は普通の識別子になる。

## 許可リストのあとの件数

| リポジトリ | 件数 | 内訳 |
| --- | --- | --- |
| pypa/sampleproject | 0 | |
| sb2nov/resume | 5 | mixed-shape 4、embedded-symbol 1 |
| sindresorhus/is-plain-obj | 10 | embedded-symbol 10（`Foo<Bar` のような型） |
| nyu-dl/dl4mt-tutorial | 299 | mixed-shape 225、embedded-symbol 62、long-string 12 |
| stanfordnlp/cs224n-winter17-notes | 756 | mixed-shape 406、embedded-symbol 298、long-string 52 |
| DaveGamble/cJSON | 1300 | mixed-shape 997、embedded-symbol 211、long-string 92 |
| dalcde/cam-notes | 5053 | embedded-symbol 2649、mixed-shape 2400、long-string 4 |

cam-notes はコマンドを外したあとも、数式の破片（`$0$-dimensional` のようなトークン）が残る。cJSON の残りは、数字の付いた名前と CHANGELOG の 16 進が多い。どちらも `password1` や長い 16 進トークンと同じ形なので、意図して残している。

## 伏せ字の例

cJSON をスキャンしたときの既定出力（値そのものは出していない）:

```text
.travis.yml:16:9: [mixed-shape] l***0 (len 8)
.travis.yml:19:11: [mixed-shape] l***1 (len 8)
CHANGELOG.md:248:62: [mixed-shape] 3b***9d (len 40)
CHANGELOG.md:325:73: [mixed-shape] 2f***cb (len 40)
```

`l***0` は数字の付いた短い名前、`3b***9d` は 40 文字の 16 進（コミット SHA に見える）。
