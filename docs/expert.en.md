# Find your first task in a piece of work you know

[中文](expert.md) · [Offline exercises](practice.md) · [Commands and file formats](authoring.md)

Give an agent with terminal access this request.

> Run `p2b author guide` and help me find my first evaluation task in my everyday work. Interview me in English.

From a source checkout, use `uv run --locked p2b author guide`. The Skill and exercises are in Chinese. Your agent can interview you in your language. It handles files, drafts the task and checks sample answers. You confirm the work, exercise professional judgment and decide what may be shared.

## Start with whatever you have

| You might say | How the assistant should respond |
| --- | --- |
| “I do empirical research. I have no topic yet.” | Help you pick a familiar deliverable, such as a revised paper for a coauthor. A name is enough to start. |
| “I remember the month, but I can’t recall the project.” | Narrow it down by recipient or deliverable. A verbal account can be enough to start. |
| “There were eight layout changes and one review before delivery.” | Trace which deliverable the review affected and propose the work with real consequences. |
| “An institution sent this diligence assignment and these materials.” | Read the brief and explain who will use the result for which decision. Skip settled questions. No past sessions are required. |
| “I remember editing a sentence here.” | Reconstruct what a colleague could see just before you stepped in. |
| “Pick up where we left off.” | Check the current permissions and saved progress, then address the remaining gap. |

**Set the scope first.** You can work from a verbal account, selected documents or an exported session. Say which files may be processed locally and which parts the agent may see. Your agent service sees what you type and what its tools return. Check the recipient and contents before handing anything to another agent or grading service.

## Find a task in a project

> I use Codex for research. List last month's sessions for this project so I can choose. Show only approved excerpts.

Give the assistant the project directory and a time window. It can find Codex sessions by last update time or use exports you select from Codex, Claude Code, OpenCode or Antigravity. If several projects share the directory, check each match. If local processing is limited to part of a file, provide a filtered copy.

Check the scope first. Once you select an entry and permit local processing of the full file, the tool builds a timeline. Check the record numbers and recipient before revealing any text. You can come back to the local list or withdraw an entry.

While working with an agent that has read the guide, say “Make a note of today's revision for my coauthor.” The assistant saves the note and continues your work. If it lacks a reliable session ID, the note stays unlinked. [Project lists and notes](discovery.md)

## What the opening conversation can look like

Here is a synthetic diligence example.

> **Expert**  I sent a renewal analysis to an investment manager.
>
> **Assistant**  My guess is that you assembled the ledger, checked the figures and wrote a summary. What would you change about that sequence?
>
> **Expert**  There were two summaries. I sent an update just before the meeting.
>
> **Assistant**  A colleague could recommend what to do when the first draft arrived, or deliver a meeting-ready summary with a worksheet. Which assignment would you give them?

For the first task, keep later evidence private. For the second, check which versions were available before the meeting. You may see up to three candidate tasks. You can combine them, choose a different direction or stop with a list of missing material.

The same approach works in research. A paper draft and two tables might support a review for the editor or a plan for the next experiment. Start with the work you would delegate to a peer.

## Decisions that need your judgment

1. **Could a peer take this on?** Compare the private brief with the exact assignment, inputs and deliverables the solver will see. Add any necessary internal rules. Confirm the work before creating the task pack.
2. **What would you do with the evidence available then?** A fresh interviewer receives only the approved bundle. Candidate solutions and trial answers stay sealed. The interviewer records your first answer verbatim, then asks about earlier hints or answers. Say if you’re unsure or if the conversations couldn’t be kept separate.
3. **What would change your mind?** After your first answer, discuss what a model might miss. Which rationale would you reject even if the conclusion were right? What other approach would you accept? Change one fact and identify what should change and what should stay the same.
4. **Would you use this submission?** Read the numbered, anonymous answers. For each, explain why you would accept it, return it or ask for more evidence. You can accept or return all of them, or leave a disagreement open. Then compare the expected results with the grades. Check for sound alternatives that failed and flawed answers that passed. Spot-check an agreement too. Personal preferences can remain feedback.

**What gets recorded?** With your permission, the assistant keeps a private record outside the task pack. It separates standards you volunteered from text the assistant showed you and drafts that stayed private. It tracks each criterion’s earliest source and later changes, marking uncertain origins as unknown. Matching words warrant a closer look. Reviewers get only a summary of this record. Solvers receive none of it.

**What might cost extra?** Reviewing existing submissions uses no grading model. Before seeking a second opinion or grading online again, check what would be shared, how many requests are planned and the budget. You decide whether to proceed. After a revision, check which old answers changed grades, then try a fresh answer held out from revision. If only earlier answers were regraded, the assistant will say so. [Six fresh submissions](review-cases.md)

Peers first receive only `solver/`. Once they have tried the assignment independently, share `reviewer/` separately. The private review page includes answers and author notes. Formal handoff requires human approval. The institution controls difficulty, intake and payment. Testing whether a task separates target models takes fresh attempts that played no role in revision. [Review and handoff](submission.md) · [Institutional pilot](pilot.en.md)

## Try a synthetic exercise

After installation, run `p2b author demo` for diligence or `p2b author demo --case research` for a hydrology review. Open the resulting `review.html`. Read the materials, make your own decision and compare anonymous submissions. These offline exercises use recorded judgments and require no model account. [Exercises and single-change variants](practice.md) · [Authoring Skill](../skills/p2b-author/SKILL.md)
