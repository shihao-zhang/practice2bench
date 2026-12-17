# 用一件获准的工作试试 v0.5.0rc1

[安装与候选版验收](release-v0.5.0rc1.md) · [专家指南](expert.md) · [English](#try-one-piece-of-work)

选一件你熟悉、获准讨论的工作。把这句话发给能使用本机终端的助手，同时开始计时。需要时再选下方一句补充。

> 先运行 `p2b author guide`，从我平时的工作里帮我找第一道题。

- **没选题**　我做研究，还没想好出什么题。请帮我从最近交出去的成果里找。
- **没轨迹**　我没有会话记录。先听我讲，再用一句话复述这份工作，让我纠正。
- **只记得项目**　我记得上个月用 Codex 做过这个项目。先和我核对目录和时段，只列清单，等我选。

助手能看到你输入的内容和工具返回的结果。[查记录](discovery.md)时，先决定哪些文件可在本机整份读取，再决定哪些片段能给哪位助手看。资料不够或未获许可就停下，记下缺口。选定委托后，请独立访谈者先记下你的第一答，再讨论评分规则。

## 五分钟时记一笔

从发出启动词到第一次出现你愿意交给同事的工作，用了多久？五分钟时还没有候选，就记下停在哪一步。有了候选，写下谁需要什么成果、当时能用哪些材料。获准分享后，请同行复述委托，看看理解是否一致。

私下记下授权范围、从授权到找到材料的时间、从选题到首次校验的时间、本人投入、同行复核用时和总耗时。每次启动都记，包括弃题、未授权、定位失败和重复追问。留一条未推荐的中性线索供抽查，注明是否出现新题族。

五分钟只作体验观察。若事先约好四次材料齐备的试用，其中不足三次在五分钟内找到可委托的工作，先复盘卡在哪一步。

## 可选的同伴试用

可请 2–4 位同伴各试一件获准的工作。想比较版本时，每人用不同工作轮换新旧版。请同行独立试答时，只给获准的作答版，收下第一份答卷再给判据。

独立验收由未参与实现的人按[候选版记录](release-v0.5.0rc1.md)复跑。合成演练和真人试用分开记录，参与情况由本人确认。收录和独立复测另按[机构试点](pilot.md)约定。小规模试用有助于发现问题，效果尚未验证时不报告提升。

## 哪一步让你想停下？

可以只记在本机。想公开反馈时，请复制下框，改用虚构情境，删去姓名、机构、项目、路径、原话和截图。工时及授权记录留在私下。在 GitHub 的 `shihao-zhang/practice2bench` 选择 [Issues → New issue](https://github.com/shihao-zhang/practice2bench/issues/new)。助手代发前须取得你的明确许可。

~~~text
v0.5.0rc1 · 我从［没选题 / 没轨迹 / 只记得项目 / 其他］开始
在［哪一步］遇到［初判前先讲了规则 / 重复问已答问题 / 该停时仍继续 / 其他］
我希望助手［做什么］，实际发生了［用虚构例子说明］。
~~~

## Try one piece of work

[Install v0.5.0rc1](release-v0.5.0rc1.md) · [Expert guide](expert.en.md)

Choose familiar work you have permission to discuss. Start a timer as you send this request to an agent with terminal access. Add one of the lines below if useful.

> Run `p2b author guide` and help me find my first evaluation task in my everyday work. Interview me in English.

- **No topic** I do research. Help me find a task in something I recently delivered.
- **No trace** I have no session log. Let me describe the work, then give me one sentence I can correct.
- **One project** I remember using Codex for this project last month. Confirm the folder and dates, list sessions and wait for me to choose.

The agent sees your input and tool results. For [session discovery](discovery.md), approve full local reads and decide separately which excerpts each agent may see. Stop and note missing evidence or permission. Once you choose an assignment, have a fresh interviewer record your first answer before discussing scoring.

### Check in at five minutes

Note when you first see an assignment you would delegate. If none appears within five minutes, record where you got stuck. Otherwise, note who needs what and which inputs were available. When authorized, ask a peer to restate the assignment. If fewer than three of four prearranged trials with complete inputs yield a candidate within five minutes, investigate the delay. This is a usability observation.

Privately log permissions, time from approval to finding materials, time from selection to first validation, your active time, peer review time and total elapsed time. Include abandoned attempts, denied access, failed searches and repeated questions. Keep one unselected neutral clue for a spot check and note any new task family.

### Optional peer trial

Invite 2–4 peers to try authorized work. To compare versions, alternate versions across different assignments for each person. For an independent attempt, share only the approved solver copy and collect the first answer before showing the rubric.

For independent acceptance testing, ask someone outside the implementation team to repeat the [release checks](release-v0.5.0rc1.md). Keep synthetic exercises separate from real trials confirmed by participants. Agree on task acceptance and independent retesting in a separate [institutional pilot](pilot.en.md). Use small trials to find problems. Report gains only after verification.

### Report a problem

Keep feedback private or open [Issues → New issue](https://github.com/shihao-zhang/practice2bench/issues/new) on GitHub in `shihao-zhang/practice2bench`. For a public issue, copy the template and use fictional details. Omit names, organizations, projects, paths, quotes and screenshots. Keep timing and permissions private. An agent needs your explicit permission to post.

~~~text
v0.5.0rc1 · I started with [no topic / no trace / one project / other].
At [step], the agent [gave scoring rules before my answer / repeated a question / continued after it should have stopped / other].
I expected [action]. What happened was [fictional example].
~~~
