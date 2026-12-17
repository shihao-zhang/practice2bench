# 工作清单与随手记 · Project lists and notes

[给专家的入口](expert.md) · [English guide](expert.en.md) · [Codex 目录的适用范围](adapters/codex.md)

**你决定两件事。** 哪些资料允许程序在本机读取？其中哪些片段可以交给哪位助手？如果只想口述或已有委托，直接从[专家指南](expert.md)开始。助手能看到你给它的命令、路径、工具结果。敏感路径和原话可由你在私有终端操作，发回必要的编号即可。

**Make two choices.** Decide what the local program may read and what the current agent service may see. Skip discovery for a verbal brief or a ready assignment. An agent sees paths and text you give it as well as tool output. Handle sensitive inputs in a private terminal and return only the necessary identifiers.

## 试着找一次复核 · Try a synthetic review

从源码根目录运行。若未单独安装，将 `p2b` 换成 `uv run --locked p2b`。例子只使用[合成记录](../examples/discovery/session.jsonl)。项目为 `examples/discovery`，每次先核对 `--plan`（也是默认行为），同意后把该参数换成 `--digest DIGEST`，其他参数不变。每个计划有自己的 `digest`。助手不能代你授权。

Run in the checkout. Use `uv run --locked p2b` for a source installation. For each plan, inspect its scope. Only after approval, replace `--plan` with `--digest DIGEST` from that plan. The digest binds the choices across steps. The user grants permission.

~~~sh
p2b work find --project examples/discovery --harness codex --file examples/discovery/session.jsonl --plan --json
p2b work find --project examples/discovery --harness codex --file examples/discovery/session.jsonl --digest DIGEST --json
p2b work list --project examples/discovery --json
~~~

第一步只取文件元数据。`entries` 里的一行是文件的项目内代号、类型、更新时间与状态，不列原路径、标题或首句。代号来自 `id`。**下一步要在本机读这一整份记录。** 如果只准本机读部分内容，请先准备好截取的文件。

The list uses file metadata and project-local aliases. Copy `entries[0].id` as `ID`. **The next step reads the entire chosen session locally.** Use an already trimmed export if local access is partial.

假设专家说“我记得当时说过上会”，并同意本机读取这份完整记录、查找“上会”，让当前助手知道哪些编号含有这个词。先定位编号，再由专家决定能否展示这两段。若只同意看时间线，省略 `--contains 上会`。

Suppose the expert remembers saying “上会” (going to the meeting). They allow a full local read, a search for that phrase and disclosure of the matching event numbers to the current agent. Ask separately before sharing any excerpts. Omit `--contains 上会` if only the timeline is authorized.

~~~sh
p2b work timeline --project examples/discovery --id ID --contains 上会 --json
~~~

这份合成记录返回 `matched_seqs: [1, 7]`。核实这两个编号、展示长度和接收方后再继续。取 `source_sha256` 作为 `SHA`，把 `SERVICE` 换成实际接收方。

The synthetic timeline returns `matched_seqs: [1, 7]`. Review those two positions, the excerpt length and the recipient. Use `source_sha256` as `SHA` and replace `SERVICE` with the intended recipient.

~~~sh
p2b work show --project examples/discovery --id ID --source SHA --seq 1 --seq 7 --recipient SERVICE --plan --json
p2b work show --project examples/discovery --id ID --source SHA --seq 1 --seq 7 --recipient SERVICE --digest DIGEST --json
~~~

- **定位范围。** 时间线每页最多 100 条。用 `--after NEXT` 传回 `next_after` 继续。`--contains` 按字面匹配消息、介入文字和相对文件名，忽略大小写。重复指定时匹配任一词，每个编号只列一次。只给当前页的命中编号，不输出搜索词、正文或路径，不查工具参数、工具结果和原始事件。`suggested_seqs` 仍按位置抽取，`spot_check_seq` 另留一条供抽查，可能为空。
- **搜索也会透露信息。** 只用专家已说过且同意查询的中性词。不要尝试猜测敏感词、答案或判据。p2b 不保存查询词和命中清单，终端历史或助手工具记录可能保留命令。
- `show --plan` 会在本机复核来源、文件内容和版本，只显示编号、截断、字节数与接收方等。确认后才向标准输出写选好的文字或相对文件名。工具结果和命令参数不能选。消息会合并空白，默认每条 80 个字符，`--preview-chars` 可设 1 至 240。编号相同只取一次。
- **这两条记录只能确认两次请求。** 拿到 1 和 7 后可以问“我看到初稿阶段和上会前两次请求，实际交付了几版？”要委托收到初稿时给意见，还得核实初稿原文。要委托上会前交摘要和复算表，还得核实当时可用的台账和交接件。先取得这些材料的使用许可，再写[委托](../examples/diligence/brief.yaml)。线索不足时请专家确认是否再看一段，不能自行扩大范围。

Each page holds up to 100 events. Continue with `--after NEXT` using `next_after`. Repeat `--contains` to match any literal phrase, ignoring case. Only messages, intervention text and relative file names are searched. Tool arguments, tool results and raw events are excluded. The extra field lists matching positions once per event on the current page. The positional suggestions and separate spot check stay unchanged.

Even the presence of a phrase can be sensitive. Use only neutral phrases the expert has already supplied and explicitly approved for this search. Never probe for secrets, answers or rubric details. p2b does not store searches or hits. Shell history and agent tools may log the command.

Previewing rechecks the file locally. Only the approved operation prints the selected message excerpts or relative file names. Messages normalize whitespace. Set `--preview-chars` to 1–240 characters per event, default 80. Events 1 and 7 establish two requests. Ask how many versions were actually delivered. For an early decision, verify the original draft. For a meeting-ready memo, confirm which ledger and handoff records were available. Obtain permission before using those materials or looking at more excerpts.

## 换成本人的项目 · Choose one project

以下命令中 `DIR` 为一个明确的本地目录。`NAME` 取 `codex`、`claude-code`、`opencode` 或 `antigravity`。指定文件可重复 `--file`，项目外文件要单独点名。两种 `find` 任选其一。只在取得目录和时段授权后查 Codex 索引，按**更新时间**左闭右开。纯日期按 UTC，示例使用东八区。窗口约束命中哪些会话，选中会话的内容可能跨越窗口。

Use the exact local folder and one named harness. Pick either explicit, repeatable `--file` arguments with any of the four importers or the authorized Codex metadata window. Indexed **update time** includes the start and excludes the end. Dates without a time mean UTC. A matching session can contain earlier or later events.

~~~sh
p2b work find --project DIR --harness NAME --file PATH --plan --json
p2b work find --project DIR --harness codex --since 2026-10-01T00:00:00+08:00 --until 2026-11-01T00:00:00+08:00 --plan --json
~~~

原生目录排除正在用的线程及其根线程，按本机记录核验创建者和账号。可重复 `--exclude-id ID` 排除本次命中的会话。不同项目共用目录时须确认归属。目录缺失、身份不明、来源混杂或超出 500 条时，缩短窗口、点名文件或回到口述。清单是累加的，排除和缩小窗口都不会撤回之前保存的条目。

The native index excludes the current thread and its root. Check ownership in shared directories and [compatibility](adapters/codex.md). Repeat `--exclude-id ID` to omit hits. Narrow windows above 500 results. Use a selected export or a verbal brief if the index is unavailable. New searches add to the list. Use `forget` for earlier entries.

## 记下、续做或撤回 · Save, resume or withdraw

~~~sh
p2b work note --project DIR --text - --json
p2b work describe --project DIR --id ID --source SHA --text - --json
p2b work show --project DIR --id NOTE_ID --recipient SERVICE --plan --json
p2b work show --project DIR --id ID --source SHA --summary --recipient SERVICE --plan --json
p2b work materialize --project DIR --id ID --source SHA --out EPISODE --plan --json
p2b work forget --project DIR --id ID --plan --json
p2b work schema --json
~~~

- `note` 保存专家原话，可加 `--harness codex` 尝试关联当前线程。`linked` 表示有线程标识，清单里精确匹配的 `session_entry` 才是对应条目。缺标识就留空。`describe` 保存助手基于指定版本整理的描述。两者直接存至本机。`--text -` 从 UTF-8 标准输入读取至结束，上限 4000 字符。直接传文字可能留在命令历史中。
- 重新取得许可，再用 `list` 和 `timeline` 查 `summary_current`。文件、范围或接收者变动时重新预览。`materialize` 会在新的私有文件中保存**完整 Episode**，包括工具结果与原始事件，供 `author prepare --episode` 或 `slice` 使用。单独确认这份副本及后续访谈的内容。
- 默认在 `~/.p2b/work/`（或 `P2B_HOME/work/`）明文保存私有清单，包括定位信息、笔记和展示回执。当前助手可见的输出取决于工具环境。回执记录声明接收方、来源指纹、选段和返回时间，不能证明模型读过。路径、摘要、摘录都可能敏感。请保存在只有本人可访问的位置。
- `forget` 删除所列条目及其笔记、摘要、回执。同一文件经索引和指定导入各登记一次时，`remaining_same_file_ids` 列出仍有效的同路径条目。需要一并撤回时，逐条确认。仅在确认清除整个项目时用 `--all` 替代 `--id ID`。保留空清单的版本号，使旧确认失效。原件、其他条目、另存的 Episode、题包和已发给服务的内容仍需单独处理。

`note` saves the expert's own words. Add `--harness codex` to attempt an exact thread link. A missing ID stays unlinked. `describe` stores an agent description for one source version. Both save directly. Use UTF-8 stdin through EOF for up to 4,000 characters to avoid shell history. Reconfirm scope, check `summary_current` and review a fresh plan before reuse. `materialize` saves a **complete private Episode**, including tool results and raw events. Approve that copy separately.

Keep the plaintext list under `~/.p2b/work/` or `P2B_HOME/work/` private. Receipts record the declared recipient and the prepared output, with no proof of model consumption. `forget` removes entries and their receipts. Check `remaining_same_file_ids` for other grants on the same path and revoke each as needed. Replace `--id ID` with `--all` only to clear that project. An empty generation remains to invalidate old plans. Originals, other entries, exported copies, packs and previous disclosures are separate.
