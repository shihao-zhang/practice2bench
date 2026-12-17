# Codex rollout import and slicing

Use a completed UTF-8 rollout JSONL from the Codex profile's `sessions/YYYY/MM/DD/` directory. The importer takes a single file and works offline. It reads records in file order, assigns one-based sequence numbers, and identifies the input by its byte-level SHA-256. An Episode contains work content and belongs with the expert's private materials.

The public fixture declares Codex CLI 0.171.0, the installed command's reported version. A real local Codex Desktop 0.173.0-alpha.4.1 rollout was imported separately. Each JSONL object has a timestamp, a top-level type and a payload.

| Record | Episode representation |
| --- | --- |
| session_meta | The CLI version goes into source metadata. The workspace root is used to resolve file effects. |
| response_item/message | User and assistant text becomes a message. System and developer setup messages are omitted. |
| response_item/function_call and custom_tool_call | Name, call ID and arguments become a tool call. Standard JSON arguments are parsed where possible. |
| response_item/function_call_output and custom_tool_call_output | The result is linked by call ID. |
| event_msg/user_message and agent_message | Legacy user or assistant messages. Matching response messages take precedence over mirrored copies. |
| turn_context, token usage, reasoning and recognized lifecycle notifications | Runtime bookkeeping is omitted. |
| Unrecognized records, including agent-to-agent response items | The original record structure is retained in a raw event. Both commands report the raw count. |

Known profile and workspace path prefixes in text are replaced. The source metadata excludes the input path. Other private content can remain in message text, arguments, results, and raw records. Recorded user-role messages may include client-generated context.

## 按项目找会话 · Find project sessions

在获准的 Codex 会话里，把 `DIR` 换成对应项目目录。先核对本机返回的范围和数量，再用计划中的摘要替换 `DIGEST`。示例按更新时间查 10 月的记录，纯日期按 UTC 计算，起点含、终点不含。按本地日历筛选时请给两个边界都加上时区偏移。

Run this in an authorized Codex session. Replace `DIR` with the exact project directory. Check the local plan before using its digest in the next command. The filter uses the indexed update time, inclusive at the start and exclusive at the end. Dates alone use UTC. Supply offset-aware timestamps for local calendar boundaries.

~~~sh
p2b work find --project DIR --harness codex --since 2026-10-01 --until 2026-11-01 --plan --json
p2b work find --project DIR --harness codex --since 2026-10-01 --until 2026-11-01 --digest DIGEST --json
p2b work list --project DIR --json
~~~

**取材范围。** 本机只读查询已有的 `state_5.sqlite`，不打开会话文件，也不提取标题、预览或正文。清单精确匹配工作目录，排除当前线程、所在树的根线程、归档和子线程。超过 500 条时请缩短时段。SQLite 可能使用或建立自己的 WAL 和共享内存文件。[SQLite WAL](https://sqlite.org/wal.html#read_only_databases)

**同一目录的多个项目。** 在同一目录、同一创建者和账号下，优先使用当前线程或其根线程记录的项目 ID。两者冲突、无法确定该选哪个项目时，请用指定文件。所有匹配记录都没有项目 ID 时，只能按目录区分，请先核实归属。旧记录允许缺少 `session_id`，有此字段时会核对它是否指向根线程。[线程与会话](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/protocol/src/protocol.rs#L3295-L3297) · [旧记录兼容](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/protocol/src/protocol.rs#L3424-L3429)

**账号与兼容。** 仅匹配当前 `CODEX_THREAD_ID` 在目录中记录的创建者用户和账号。切换登录后，请从目标账号的新会话运行。账号校验依赖本机记录，无法证明此刻的登录身份。该方式按 Codex 0.171.0 的本地存储结构验证。缺少身份、目录或兼容字段时，请用 `--file` 指定已获准的导出件。数据库默认位于 `CODEX_HOME`，可用绝对路径 `CODEX_SQLITE_HOME` 指明存放目录。配置文件里的 `sqlite_home` 需要显式提供对应目录。[创建时的身份](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/core/src/session/session.rs#L1085-L1095) · [元数据入库](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/rollout/src/metadata.rs#L42-L49)

**选择后再读。** 一条会话可能包含早于查询起点的消息。选定 `ID` 且允许本机读取整份记录后，运行 `p2b work timeline --project DIR --id ID --json`。打开前会复核文件、线程、时间戳和项目归属指纹。读取后会核对创建者和每条 `turn_context` 的工作目录。分叉、继承历史、跨目录上下文或身份不一致时，请改用独立审核的指定导出件。仅授权部分正文时，请预先提供裁好的材料。[选择摘录与随手记](../discovery.md)

**Scope and identity.** The local query opens the existing `state_5.sqlite` read-only. SQLite can use or create its own WAL and shared-memory files. The query skips rollout files, titles, previews and messages. It matches the exact working directory and excludes the current thread, its root, archived entries and child threads. Narrow the time window if more than 500 entries match.

**Shared directories.** A project ID on the current thread or its root limits the search when the directory, creator and account match. Conflicting or ambiguous project IDs require an explicit file. When all matching entries lack a project ID, confirm that the directory alone identifies your project. Older records can omit `session_id`. When present, this ID must identify the root thread. [Session identity](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/protocol/src/protocol.rs#L3295-L3297) · [Legacy records](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/protocol/src/protocol.rs#L3424-L3429)

The recorded creator user and account must both match those of `CODEX_THREAD_ID`. These labels document creation. The active login can change independently. After an account switch, run from a fresh thread under the intended account. This lookup targets the storage layout verified with Codex 0.171.0. The adapter uses `CODEX_HOME` or an absolute `CODEX_SQLITE_HOME` override for the database. Supply the latter for a custom `sqlite_home`. Use `--file` with an approved export if the catalog, creator metadata or required fields are unavailable. [Session fields](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/rollout/src/recorder.rs#L941-L956) · [Thread index](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/state/src/runtime/threads.rs#L663-L680)

**Selection.** A session may contain messages earlier than the search window. Only after selecting `ID` and authorizing a full local read, run `p2b work timeline --project DIR --id ID --json`. Before opening the file, the adapter and work list check the locator, thread, timestamps and scope fingerprint. The adapter then checks the creator and each `turn_context` working directory. Use a separately reviewed export for forked, inherited, mixed-directory or inconsistent records. Supply a pre-filtered export for partial authorization. [Excerpts and notes](../discovery.md)

指定文件时，将 `FILE` 换成已审核的导出件。核对计划后，用 `--digest DIGEST` 替换 `--plan`。

For an explicit import, replace `FILE` with the reviewed export. After checking the plan, replace `--plan` with `--digest DIGEST`.

~~~sh
p2b work find --project DIR --harness codex --file FILE --plan --json
~~~

## Run the public example

From the repository root, run the following in a fresh output directory.

~~~sh
p2b import examples/travel-expense/trace/session.jsonl --agent codex --out demo/episode.json --json
p2b episode show demo/episode.json --json
p2b slice demo/episode.json --t0 8 --t1 9 --materials examples/travel-expense/materials --final examples/travel-expense/final --test-point full_delivery --out demo/slice --json
p2b slice attest demo/slice --json
~~~

The synthetic example produces 15 events, 9 messages, 4 user-role messages, 2 tool calls, 2 file effects and no raw records. The assistant begins its decision at sequence 8 and delivers the assessed report at sequence 9. A local Episode's events list lets an expert identify the corresponding sequence numbers for another incident.

## How the snapshot is built

The adapter recognizes direct read/write tools, explicit apply-patch operations and simple commands such as `cat 'policy.md'` and `Get-Content -LiteralPath policy.md`. Effects inferred from arguments describe requested operations. Opaque shell commands have an unknown read set. Select the historical material root to preserve relative subdirectories. When passing individual files, their common parent is stripped.

The material manifest records the hashes of the copied bytes. A known read missing from the snapshot, a recorded read hash that disagrees with the snapshot, or an opaque shell read before t0 produces partial fidelity. The CLI cannot reconstruct an earlier version of a file when the rollout lacks its bytes or hash. The expert supplies the historical version. Attesting confirms that the frozen inputs are sufficient to answer the question.

The slice stores conversation messages strictly before t0 and the authoring excerpt strictly before t1. The assessed assistant message is stored in failed_output/output.md, and the expert's candidate files are stored separately in final_candidate/. Choose a text-delivery event for t1. The snapshot is written to a new directory after all files have been copied and checked.
