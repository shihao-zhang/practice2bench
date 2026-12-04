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
