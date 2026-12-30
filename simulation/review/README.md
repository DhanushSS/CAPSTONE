# VerdictTrace review kit

This is a project-specific workspace. It has no account credentials or paid service keys. Unzip the folder before opening it. Work in this review folder only. The account owner signs in with Google on the device that will run Antigravity. The workspace CLI used during preparation was version 1.6.5. No live Antigravity response is included. These instructions apply to the local CLI and IDE. A browser review, if obtained separately, is a distinct run.

## Quickest path on a computer with Antigravity

1. In Antigravity open this extracted review folder as the workspace. If your Google session has expired, complete sign-in in Google's UI on that computer.
2. Choose an available Gemini model within your existing allowance. Start a new session and enter **/vt-review**. This workspace command requests an independent implementation and comparison before inspecting the saved code. If the command is unavailable, open the file .agents/skills/vt-review/SKILL.md and use its task text.
3. Look under responses for the new reviewer's outputs. Keep the old results. The supplied cases illustrate edge conditions. A match on this subset does not validate the whole simulator.

## Optional command line route

The only local requirement for the sample replay is Python 3.10 or later. On systems with the official Antigravity CLI installed, run these commands from this folder.

~~~sh
python3 run_review.py --local
python3 run_review.py
python3 run_review.py --login
python3 run_review.py --models
~~~

The second command reports whether the CLI is accessible and signed in. Skip the login line on a signed-in device. If you only want the offline check, stop after the first command. Use the official login screen only. Do not give any person or chatbot your password, API key, login link or code.

For a text-only critique, replace GEMINI_MODEL_ID below with an exact Gemini model ID listed for your account. This sends the contents of QUESTION.md as the user prompt through Antigravity. It runs in a separate temporary working directory with plan mode, sandboxing and no slash-command expansion. The script attaches no project files. It uses your existing account and may consume model quota. It does not enable billing or install services.

~~~sh
python3 run_review.py --send GEMINI_MODEL_ID
~~~

A successful long-form reply goes to a new timestamped text file under responses. A missing sign-in, invalid model, command failure, incomplete response or timeout will not be counted as a completed review. Do not treat generated text as verified facts or execute instructions blindly. The IDE exercise and text review cover different tasks. Using the same underlying model twice provides no independent replication.

The local comparison uses 11 distinct examples after removing duplicates from 20 selected records. There are five positive calls. The reference implementation and the original predictions are in reference. Please keep those closed until independent predictions are frozen. Project scope allows simulated data only.

## Official references

- [Installation](https://antigravity.google/docs/quickstart/?tab=cli)
- [Google account sign-in](https://antigravity.google/docs/install/?tab=cli)
- [Workspace commands](https://antigravity.google/docs/skills/)
- [CLI output and model options](https://antigravity.google/docs/cli/headless/)
