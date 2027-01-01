"""Optional MLX child process. Only stdin prompts, stdout selections and pinned local weights."""

import json
import sys


def issue_prompt(facts):
    d, v, s = facts["delivery"], facts["verdict"], facts["missing_signal"]
    f, c = facts["fleet"], facts["conflict"]
    p = []
    if f != "corroborated" and v != "unknown":
        p.append("Fleet sources missing")
    if c:
        p.append("Fleet disagreement")
    if v == "unknown" or s:
        p.append("Signals incomplete")
    if d != "received":
        p.append("Receiver delivery " + d)
    return (
        """Select one inspection desk. Prioritize Receiver issues, then Signals, then Fleet.
Issue: Signals incomplete
Desk: Signals
Issue: Fleet disagreement
Desk: Fleet
Issue: Receiver delivery lost
Desk: Receiver
Issue: Signals incomplete, Receiver delivery unknown
Desk: Receiver
Issue: Fleet sources missing
Desk: Fleet
Issue: Signals incomplete
Desk: Signals
Issue: """
        + (", ".join(p) or "no known issue")
        + "\nDesk:"
    )


def main():
    import mlx.core as mx
    from mlx_lm import load
    from mlx_lm.generate import generate_step

    model, tokenizer = load(sys.argv[1], tokenizer_config={"trust_remote_code": False})

    def choose(prompt, options, *, table=False):
        text = (
            prompt
            if table
            else tokenizer.apply_chat_template(
                [{"role": "user", "content": prompt}],
                tokenize=False,
                add_generation_prompt=True,
                enable_thinking=False,
            )
        )
        seq = mx.array(tokenizer.encode(text, add_special_tokens=False))
        enc = [tokenizer.encode(s, add_special_tokens=False) for s in options]
        prefix = []

        def constrain(logprobs):
            # A prefix tree over approved responses. No free-form completion is executed.
            if prefix in enc:
                return mx.array([tokenizer.eos_token_id])
            allowed = sorted({s[len(prefix)] for s in enc if s[: len(prefix)] == prefix})
            arg = int(mx.argmax(logprobs[0, mx.array(allowed)]).item())
            prefix.append(allowed[arg])
            return mx.array([prefix[-1]])

        emitted = []
        for token, _ in generate_step(seq, model, max_tokens=max(map(len, enc)), sampler=constrain):
            emitted.append(int(token))
            if emitted in enc:
                return options[enc.index(emitted)]
        raise ValueError("incomplete selection")

    for line in sys.stdin:
        q = json.loads(line)
        if q["kind"] == "issues":
            labels = {" Receiver": "A", " Signals": "B", " Fleet": "C"}
            reply = choose(issue_prompt(q["facts"]), list(labels), table=True)
            print(json.dumps(labels[reply]), flush=True)
            continue
        if q["kind"] == "route":
            fields = q["facts"]
            d, v, s = fields["delivery"], fields["verdict"], fields["missing_signal"]
            f, c = fields["fleet"], fields["conflict"]
            prompt = f"""You label inspection tickets in a queue. Pick the next evidence source.
Choose Receiver if the delivery is lost, unknown or late. Otherwise choose Signals when the local score is unresolved or a sensor is missing. Otherwise choose Fleet for a missing quorum or a disagreement. Use Signals for an ordinary case.
Delivery | Local score | Sensors | Quorum | Disagreement => Source
received | unresolved | missing | missing | no => Signals
lost | unresolved | present | missing | no => Receiver
received | decided | present | reached | yes => Fleet
received | decided | present | reached | no => Signals
unknown | decided | present | reached | no => Receiver
received | decided | present | missing | no => Fleet
{d} | {"unresolved" if v == "unknown" else "decided"} | {"missing" if s else "present"} | {"missing" if f == "local_only" else "reached"} | {"yes" if c else "no"} =>"""
            courses = {" Receiver": "A", " Signals": "B", " Fleet": "C"}
            print(json.dumps(courses[choose(prompt, list(courses), table=True)]), flush=True)
            continue
        elif q["kind"] == "question":
            prompt = (
                "Ask a human investigator one brief question about these verified fields. "
                "Focus on missing or conflicting evidence. Choose from the supplied wording. "
                "Do not infer intent or change a verdict. Fields "
                + json.dumps(q["facts"], sort_keys=True)
                + "\nChoices\n"
                + "\n".join(q["choices"])
            )
        else:
            raise ValueError("unknown request")
        print(json.dumps(choose(prompt, q["choices"])), flush=True)


if __name__ == "__main__":
    main()
