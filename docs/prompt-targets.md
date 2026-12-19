# Prompt targets

Basis for the profiles in `app/prompt_targets.py`. All sources were retrieved on
2026-12-19. The points below are paraphrased from automated page reads; re-check
the live page before changing a profile.

**Assumptions that apply to every target**

- None of the guides states a length for a task prompt. All `max_words` values
  are our own budget.
- None of the guides covers prompts that were produced from dictation.
- The OPEN mode (no files, libraries or approach unless the user named them) is a
  product decision. Several guides recommend naming files; a profile therefore
  never asks for names the user did not say.

## Claude Code (Anthropic) — `claude_code`, 350 words

Source: <https://code.claude.com/docs/en/best-practices> (the later part of the
page was only read as a summary).

- Give a check that returns pass or fail, so the agent can close its own loop.
- Ask for evidence (command and output, screenshot) instead of a success claim.
- Name the symptom and what "fixed" looks like.
- State preferences between reasonable approaches; the code cannot reveal them.
- Leave out what the agent would find by reading the code.

Omit: `think step by step` or `be thorough` as if they were switches (use the
effort setting); rules that belong in `CLAUDE.md` or a hook.

## OpenAI Codex — `codex`, 250 words

Sources: <https://learn.chatgpt.com/guides/best-practices>,
<https://learn.chatgpt.com/docs/prompting> (the old `developers.openai.com/codex/…`
addresses redirect there; the second page was mostly read as a summary).

- Default structure: Goal, Context, Constraints, Done when.
- Use only the parts that help; a short prompt is often enough.
- Say what must be true before the task counts as complete, including checks.
- Repro steps and constraints matter more than a high-level description.
- Say what must not change.

Omit: durable rules (they belong in `AGENTS.md` or a skill), rigid formats,
process descriptions unless the process matters.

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
  user prompt; a pasted task has no system instruction, so "constraints with the
  task" in the profile is our own reading.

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
goal and done condition, explicit verification, standing rules kept out of the
prompt. Transferring this to other agents is an assumption.
