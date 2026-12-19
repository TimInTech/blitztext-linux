# Prompt targets

Basis for the profiles in `app/prompt_targets.py`. All sources were retrieved on
2026-12-19. The points below are paraphrased from automated page reads; re-check
the live page before changing a profile.

**Assumptions that apply to every target**

- None of the guides states a length for a task prompt. All `max_words` values
  are our own budget. The sections for working rules and deepening do not count
  towards it.
- None of the guides covers prompts that were produced from dictation.
- The OPEN mode (no files, libraries or approach unless the user named them) is a
  product decision. Several guides recommend naming files; a profile therefore
  never asks for names the user did not say.
- Where a guide says to omit something (standing rules, what the code shows), the
  profile only forbids **adding** it. What the user dictated is always kept.

## Claude Code (Anthropic) — `claude_code`, 350 words

Source: <https://code.claude.com/docs/en/best-practices> (the later part of the
page was only read as a summary).

- Give a check that returns pass or fail, so the agent can close its own loop.
- Ask for evidence (command and output, screenshot) instead of a success claim.
- Name the symptom and what "fixed" looks like.
- State preferences between reasonable approaches; the code cannot reveal them.

The page's advice to leave out what the agent would find by reading the code is
about `CLAUDE.md` and skills, not about task prompts. For task prompts it
recommends naming the file, the symptom and what "fixed" looks like. "Keep all the
user said" in the profile follows from that and from our own rule above.

Omit: `think step by step` or `be thorough` as if they were switches (use the
effort setting); rules that belong in `CLAUDE.md` or a hook.

The remarks on capitalised emphasis (`IMPORTANT`) that we checked concern
`CLAUDE.md`, so the profile says nothing about it.

## OpenAI Codex — `codex`, 250 words

Sources (the old `developers.openai.com/codex/…` addresses redirect there; both
pages were partly read only as a summary):

- A: <https://learn.chatgpt.com/guides/best-practices>
- B: <https://learn.chatgpt.com/docs/prompting>

Points:

- Default structure: Goal, Context, Constraints, Done when (A). B names Goal,
  Context, Output, Boundaries for larger tasks instead.
- Use only the parts that help; a short prompt is often enough (B).
- Say what must be true before the task counts as complete, including checks (A).
- Repro steps and constraints matter more than a high-level description (B).
- Say what must not change (B).

Omit: durable rules, which belong in `AGENTS.md` or a skill (A); rigid formats
(B); process descriptions unless the process itself matters (B).

## Google Antigravity — `antigravity`, 300 words

Sources: <https://antigravity.google/docs/learn/prompting>,
<https://antigravity.google/docs/cli/best-practices/>.

- State goal, constraints and definition of done up front.
- Four questions: goal, scope and inputs, constraints, verification.
- State negative constraints explicitly (what to leave untouched).
- End with a runnable check.
- For complex changes: explore, plan, then execute (not put into the profile; it
  conflicts with OPEN and depends on the user's way of working).

Omit: project conventions repeated in every prompt (`AGENTS.md`, `GEMINI.md`,
skills).

## Gemini / Google AI Studio — `gemini`, 300 words

Source: <https://aistudio.google.com/docs/prompting-strategies> (`ai.google.dev`
redirects there). General model guidance, not specific to coding agents.

- Be precise and direct.
- Use one delimiter style (XML tags or Markdown headings).
- Explain ambiguous terms; state the output format.
- Put long context first and the question or task at the end. The page also says
  critical constraints go into the system instruction or the beginning of the
  user prompt; a pasted task has no system instruction, so the profile puts
  critical constraints first, then context, and the task last.

Omit: persuasive or padded wording; requests to print the reasoning.

The page also recommends few-shot examples. Assumption: inventing examples from
a dictation would add content the user did not say, so the profile ignores this.

## Hermes Agent (Nous Research) — `hermes`, 250 words

Source: <https://hermesagent.com/docs/guides/tips>. The official domain
`hermes-agent.nousresearch.com` redirected there with HTTP 301, but the page does
not name its publisher, so treat this profile with less confidence.

- Be specific.
- Put paths, error messages and expected behaviour into the first message.
- Describe the goal, not the steps.
- One complete message is better than several rounds of clarification.

Omit: recurring rules (context files), long procedures (skills).

The page has no section on verification; acceptance criteria for Hermes come from
our common base prompt (assumption that this helps).

## Generic — `generic`, 300 words

No guide of its own. It contains what Claude Code, Codex and Antigravity share:
goal and done condition, explicit verification, no standing rules added to the
prompt. Transferring this to other agents is an assumption.

## Deepening — `deepen`, `explain`

Applies to every target. Sources:

- Felix Rieseberg, "How to be more ambitious: A tutorial for humans with models",
  13 October 2026:
  <https://felixrieseberg.com/how-to-be-more-ambitious-a-tutorial-for-humans-with-models/>
- joshp123, the same prompt as an agent skill (`/better`), created 19 October 2026:
  <https://gist.github.com/joshp123/a1443d30fa1b7c577e74882895cea61b>

What they say:

- The aim is a deeper version of the task, not a bigger one.
- Before rewriting, four questions are answered: what a top professional would do
  unasked; which rawest material they would start from; which specific methods and
  tools they would use; what, apart from the user and the model, would show that the
  result is right. The prompt is then rewritten to ask for exactly that.
- The article advises against letting the model judge itself and asks for outside
  validation, ideally a tool the model can run.
- The skill prints the four answers, then the rewritten prompt, and does not carry
  the prompt out.

Our own decisions:

- The additions go into one marked section at the end, so that users can tell them
  from their own words and delete them. The sources have no such marking.
- Answers that would change the goal or add features or deliverables are dropped.
- The answers are shown only with `explain`; a fixed separator line keeps them out of
  the copied prompt.
- With OPEN, methods are worded as what they must achieve, because OPEN leaves the
  approach to the agent.
- The skill's second case, redoing work already in progress, is not used: Blitztext
  only writes the prompt.

## Working rules — `bundle_checks`

Applies to every target. Six fixed lines: finish related changes first; one bundled
check pass at the end; intermediate checks only for a stated reason; after an error
repeat only the affected check; keep context small; safety limits and project rules
stay in force. This is a product decision, not advice from the guides above, and it
takes precedence over profile rules against process descriptions (Codex).
