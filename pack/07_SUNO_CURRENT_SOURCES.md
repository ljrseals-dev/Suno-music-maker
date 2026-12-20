# 製品情報・出典台帳（2026-12-07 JST）

本資料は非公式。以下は今回の公開Web検索で取得した公式公開テキスト、一般音楽理論、利用者報告を区別したもの。ログイン実画面、アカウント別機能、生成音、MCP実行は未確認。検索インデックスと直接取得のキャッシュに日付差があるため、新しい公開本文を優先し、矛盾は未解決として残す。音楽制作時は毎回全部を再調査する必要はないが、料金・権利・提供条件・精密機能を判断する時は再確認する。

## 現行モデルと操作
- 2026-09-09発表のv6ファミリー：v6/v6-wildはPro/Premier、v6-miniは全プラン。公式上の一回の生成上限は8分（目標尺の厳密一致を意味しない）。旧モデルは退役とFAQにあり、旧曲は保持、新しい派生は現行モデル。公式上の性能説明は比較ベンチマークではない。[O01/O02]
- Simpleは複数のテキスト・曲・音声・画像・動画を参照し、編集方法を自然言語から選ぶ機能が案内されている。Customは個別入力を管理する。モデル/モードを混同しない。[O02/O03]
- VarietyはStyle調整を伴う。入力保持の意図なら0を候補にする。Styleの保存文字列の保持と、音声生成の遵守を区別する。[O02]
- 一回の標準生成2曲10 song creditsとの9月FAQ案内。多くの視聴覚素材やMax Mode等では追加費用の可能性。確定値は実UI確認。[O02]
- Maxは長尺・Cover・声やスタイルの一貫性向けと公式説明。費用増。必ず高音質になるという検証なし。[O02]
- ExcludeはCustomのAdvanced Optionsで不要要素を指定する機能。完全除去の保証はない。[O03]
- 音楽語彙集と構成ラベルには公式根拠があるが、独自タグのパーサー仕様・成功率・BPMやコードの厳密実行は公開確認なし。[O04/O05]
- 旧版に記録されたStyle 1000 / Lyrics 5000 / Simple 3000等は第三者のUI観察であり、公式確定上限としては使わない。[C03] 本資料の短文化は独立した編集方針。Style1000・Lyrics5000・Exclude500の自主目安は実UIに従って縮める。

## 2026年10月28日以降の更新
| 日付 | 内容 | 制作への影響 | 根拠 |
|---|---|---|---|
| 10/28 | MCP beta発表 | 会話から曲制作・編集 | O06 |
| 10/29 | Studio編集改善 | クリップ情報/設定、追加音声の自動伸縮、細かなピッチ調整、トラック表示、グリッド | O07 |
| 11/06 | Daily Song Challenge | モバイルの企画・アイデア用途 | O06 |
| 11/13 | How do downloads work? 更新 | 無料プランの付与条件に注意 | O08 |
| 11/17 | Visuals公開 | 画像、動画、歌詞動画、Lip Sync、Sequence。音楽生成とは分離 | O09 |
| 11/17〜19 | Visual Credits/FAQ | Song creditsとVisual creditsは別。生成前に残量/料金確認 | O10 |
| 11/18 | MCP Help/FAQ更新 | 楽曲作成・編集・素材・分析・管理など。全プラン、機能別制限あり | O11 |
| 11/25 | MCP接続ガイド・変更FAQ更新 | クライアント別接続、ダウンロード条件の矛盾に注意 | O12/O13 |
| 12/02 | Holiday Classics Remix / Remix FAQ | 一部の提供曲のRemix。権利は素材と許可条件による | O06/O14 |

## MCPを使う場合
公式接続先 `https://api.suno.com/mcp`。ChatGPTはSunoプラグイン、他対応クライアントは公式接続方法に従い認証。プラグインやMCPの現実のツール一覧と利用可否を確認する。公式Helpに記載の作曲、音源編集、ステム、MIDI、音楽分析、Sounds、Speech、Visuals、Library管理等は機能例であり、すべてが接続先で使えると仮定しない。
プロンプト設計だけならAPIを実行しない。生成依頼時は消費とプラン・モデルを確認。許可された参照だけ送信。歌の作成と共有/公開/ダウンロード/商用利用/設定変更は別。実行前に対象、変更範囲、見込消費を整理し、結果のID・状態・実消費（取得可能な場合）を報告する。ツールの分析値は実音評価の補助であり、聴取していない音源を試聴済み扱いにしない。[O11/O12]

## ダウンロード・権利（変動事項、公開/納品前に確認）
- 11/13更新の公式ダウンロードHelpにはPro月20、Premier月60、Studioの作業は枠外、Freeは付与0・購入可能とある。[O08] ただし11/25更新の変更FAQおよび9月の別HelpはFreeの最大7試用ダウンロードを記載している。[O13/O15] 記載が一致しないため、Freeの実際の権利・購入可否・残数を画面/サポートで確認。7回を一律保証しない。
- 同じ曲の再ダウンロード、複数形式・ステムのダウンロードは原則同一曲の枠。月次未使用枠の繰越なしという案内。[O15]
- 有料契約中の許可されたダウンロードに商用利用権が付与されるとのHelp。著作権の成立や配信サービス受理、第三者権利の問題がないことは保証しない。[O16/O17]
- 12/02 Remix FAQ：自分の曲のRemix（元がFreeでも条件を満たす場合）とSunoが提供するパブリックドメイン曲のRemixは有料ダウンロードで商用利用対象となり得る。他人の曲のRemixは商用不可。Termsではサービス上の他者とのRemixに非商用制限がある。UI上の同名操作をすべて同じ法的分類とみなさず、個別条件を確認。[O14/O17]
- 正規のダウンロード経路を利用する。出所を偽る目的の指紋/透かし/メタデータ改変・回避を行わない。契約条件と各国の著作権法、素材の権利、配信先条件は別。[O17]
- ステム抽出は公式案内に複数方式がある。分離の精度・価格・利用可否は操作画面で確認。生成Styleに「stem-friendly」と書くだけで分離精度は確定しない。[O18]

## 公式出典（今回、公開テキストを検索取得した範囲）
| ID | ページ | 公開/表示更新日 | 確認範囲 |
|---|---|---|---|
| O01 | [What's new in v6?](https://help.suno.com/en/articles/13924801) | 2026-09-09 | モデル、提供プラン、尺 |
| O02 | [v6 FAQ](https://help.suno.com/en/articles/13924481) | 2026-09-09 | Simple、Variety、Max、旧モデル、通常生成費用 |
| O03 | [Exclude](https://help.suno.com/en/articles/3161921) | 2025-12-19 | Customの不要要素欄 |
| O04 | [Music Glossary](https://help.suno.com/en/articles/9010177) | 2025-11-17 | 音楽語彙。再現率ではない |
| O05 | [Release Notes — Lyrics improvements on Web](https://suno.com/release-notes/lyrics-improvements-on-web) | 2026-07-09 | Release Notes公開本文内の構成ラベル |
| O06 | [Release Notes](https://suno.com/release-notes) | 2026-12-02まで確認 | 新機能の発表履歴。直接openのキャッシュは8月で古い |
| O07 | [Studio updates](https://suno.com/release-notes/more-studio-updates-oct26) | 2026-10-29 | クリップ編集 |
| O08 | [How do downloads work?](https://help.suno.com/en/articles/13876865) | 2026-11-13 | 月次枠・Free付与0 |
| O09 | [Introduction to Suno Visuals](https://help.suno.com/en/articles/14661121) | 2026-11-17 | 画像/動画編集 |
| O10 | [Visual Credits](https://help.suno.com/en/articles/14661185) / [Visuals FAQ](https://help.suno.com/en/articles/14661249) | 2026-11-17/19 | クレジット区分 |
| O11 | [What is Suno MCP?](https://help.suno.com/en/articles/14551361) / [MCP FAQ](https://help.suno.com/en/articles/14486145) | 2026-11-18 | 機能、プラン |
| O12 | [Connect MCP](https://help.suno.com/en/articles/14551425) | 2026-11-25 | 接続方法・URL |
| O13 | [Upcoming Changes FAQ](https://help.suno.com/en/articles/13614785) | 検索本文2026-11-25、直接取得2026-08-10 | Free試用枠等の不一致 |
| O14 | [Remix FAQs](https://help.suno.com/en/articles/5663873) | 2026-12-02 | 素材別商用条件 |
| O15 | [Download allowance](https://help.suno.com/en/articles/13926209) | 2026-09-09 | 同一曲の計数・試用枠 |
| O16 | [Paid subscription rights](https://help.suno.com/en/articles/9601665-what-rights-do-i-have-with-a-paid-subscription) | 2026-09-03 | 商用と著作権の違い |
| O17 | [Terms of Service](https://suno.com/terms) | 2026-09-03発効の版として取得 | 許可されたダウンロード、Remix、出所表示等 |
| O18 | [How do I get stems?](https://help.suno.com/en/articles/13925185) | 2026-09-09 | ステム分離と費用 |
| O19 | [Creative Sliders](https://help.suno.com/en/articles/6141377) | 2025-06-03 | 旧世代を含む設定概念。現行最適値ではない |
| O20 | [Introducing v6](https://suno.com/release-notes/introducing-v6) | 2026-09-09 | 発表、自然言語編集 |

## 一般音楽理論・由来
- T01: [Open Music Theory](https://openmusictheory.github.io/contents) — 音楽理論・声部進行・形式を学ぶ参照。今回目次を確認。全辞書項目を外部検証したわけではない。
- T02: [Ishkur's Guide to Electronic Music](https://music.ishkur.com/) / [構造化データの由来](https://github.com/igorbrigadir/ishkurs-guide-dataset/) — 旧版のジャンル選択に影響した参照先。今回GitHubのREADMEとファイル一覧を確認。原データ、説明文、曲名リスト、年代、系譜、元の分類・配列を収録しない。一般ジャンル名と旧版独自の音響描写を選び直し、一般音楽語彙で新規の候補を追加。第三者データの再配布ライセンスは確認できなかったため、原資料に対する許諾を付与しない。
- P01: 前版v4.3.1の編集済み辞書（音声未検証）。作風に関する個人の指示、非公開の原ログ、アカウント情報は本配布版に含めない。一般的な用語は用語として継承し、出典の実音成功を主張しない。
- P02: 本版の新規制作案・一般音楽知識による補足。個々の文化・歴史・奏法の厳密な定義は専門資料に照らして確認する。全例は試作候補であり、公式タグ一覧ではない。

## コミュニティ情報（限定的な個別観察）
| ID | 出典 | 日付/確認 | 採用範囲 |
|---|---|---|---|
| C01 | [Unofficial v6 Prompting Guide](https://www.reddit.com/r/SunoAI/comments/1wcyryw/unofficial_suno_v6_prompting_guide_what_has_been/) | 2026-09-10、今回検索取得 | 音質/伴奏の不安定さや新規融合の個人報告 |
| C02 | [v6 prompt guide compilation](https://www.reddit.com/r/SunoAI/comments/1wehqi9/suno_v6_prompting_guide_compiled_from_your_reddit/) | 9月、今回検索取得 | 演奏の関係を言語化する考え方。実証ではない |
| C03 | [GitHub issue #562](https://github.com/bitwize-music-studio/claude-ai-music-skills/issues/562) | 9/10、前版の記録（今回未再取得） | 入力欄の上限に関するUI報告 |
| C04 | [短いStyleの報告](https://www.reddit.com/r/SunoAI/comments/1wv7eqv/does_v6_actually_work_better_with_shorter_style/) | 10/01、前版の記録（今回未再取得） | 短文化で改善した個人報告 |
| C05 | [詳細Styleの提案](https://www.reddit.com/r/SunoAI/comments/1xfnmdy/suno_v6_prompts_complete_guide_with_copyandpaste/) | 10/26、前版の記録（今回未再取得） | 詳述も有用とする提案、C04と異なる |
| C06 | [Variety比較](https://hookgenius.app/learn/suno-v6-guide/) | 10/22、前版の記録（今回未再取得） | 54テイク中52の保存Style文字列一致との販売主体の報告。独立追試なし |
| C07 | [Suno v6 creative techniques](https://www.reddit.com/r/SunoAI/comments/1ydhgk3/stop_the_sameness_creative_techniques_for_suno_v6/) | 12/05、今回検索取得 | wild→v6 Coverによる別案探索。80%等の固定値、Max倍数、品質優位は採用しない |
| C08 | [ジャンル別ガイド](https://vokals.co/blog/ja/suno-ai-prompt) | 11/12更新、今回検索取得 | 具体的な少数要素という制作提案。特定数・順序の効果保証は不採用 |

短い指示の効果、モデル間の質、最適スライダー、言語優位、内部処理に関する対照実験は未実施。Reddit・X・日本語圏全体の統計的調査はしていない。最新検索で見つけた個別報告を総意と扱わない。
